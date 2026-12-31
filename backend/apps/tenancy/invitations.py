"""Inviting people to a location by phone number, and what happens when they accept.

No SMS is sent: the invited person sees the invitation after logging in with that number.

An invited employee works in the location from that moment (docs/plan.md, section 69): an ordinary profile on the
people list, in availability and in schedules, so a location can be set up before anyone has logged in. Until they
accept, the profile belongs to a stand-in for their account (`User.invited_phone`): the person sees nothing of the
company, and the company learns nothing about an account that number may already have. Accepting moves the same
profile to the account; declining or cancelling removes the person like "Usuń z lokalu".
"""

from dataclasses import dataclass, field

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts.login import is_shared_demo
from apps.accounts.models import NOT_MOBILE, User, bank_account_ending, normalize_phone, phone_for_text
from apps.notifications.services import location_manager_ids, notify
from apps.staffing.models import EmployeeProfile, Position
from apps.staffing.removal import lock_company, lock_person, remove_employee, remove_from_location, restore_employee
from apps.tenancy.context import removed_from_company
from apps.tenancy.models import Invitation, InvitationStatus, Location, Membership, Role

ALREADY_DECIDED = "To zaproszenie nie jest już aktualne."
ALREADY_PENDING = "Ten numer ma już oczekujące zaproszenie do tego lokalu."
# In the other role: the way out is to wait for the answer, not to give up on the second role.
PENDING_AS = {
    Role.EMPLOYEE: "Ten numer ma już zaproszenie do tego lokalu jako pracownik. Gdy ta osoba je przyjmie, zaproś ją "
    "jeszcze raz w nowej roli.",
    Role.MANAGER: "Ten numer ma już zaproszenie do tego lokalu jako kierownik. Gdy ta osoba je przyjmie, zaproś ją "
    "jeszcze raz w nowej roli.",
}
ALREADY_OWNER = "Ta osoba jest już właścicielem tej firmy."
ALREADY_IN_COMPANY = "Osoba z tym numerem jest już w tej firmie."
NUMBER_IS_LOGIN = "Ta osoba loguje się tym numerem, więc zmienia go tylko administrator Grafikomatu."
CANCELLED_BY = {
    Role.MANAGER: "Zaproszenie kierownika anuluje tylko właściciel firmy.",
    Role.OWNER: "Zaproszenie właściciela anuluje tylko zespół Grafikomatu.",
}
# Not "wyżej na liście": the first one may be invited already and gone from the screen.
REPEATED = "Ten numer powtarza się na liście."
# People invited at once from one list (the screen and the assistant).
MAX_PEOPLE = 300


def invitable_phone(raw: str, region: str = "PL") -> str:
    """The number to invite in E.164, or ValidationError. Without a country code it is from `region` (Poland unless
    the manager says a list is from elsewhere). A foreign number must be a mobile, since the code comes by SMS, unless
    it already has an account: the superadmin may add a real mobile that the number data calls something else."""
    try:
        return normalize_phone(raw, region=region)
    except ValidationError as exc:
        if exc.messages != [NOT_MOBILE]:
            raise
        phone = normalize_phone(raw, region=region, mobile=False)
        if User.objects.filter(phone_e164=phone).exists():
            return phone
        raise


def member_with_number(company_id, phone_e164: str) -> Membership | None:
    """The person with this number in the company: a member, or somebody who has not accepted yet. The Grafikomat
    team's hidden access counts as no membership."""
    people = Membership.objects.for_company(company_id).filter(hidden=False).select_related("user", "employee_profile")
    return (
        people.filter(user__phone_e164=phone_e164).first()
        or people.filter(user__invited_phone=phone_e164).order_by("created_at").first()
    )


def invitation_problem(location: Location, phone_e164: str, role: str) -> str | None:
    """Why this number cannot be invited to this location, or None."""
    pending = Invitation.objects.for_company(location.company_id).filter(
        location=location, phone_e164=phone_e164, status=InvitationStatus.PENDING
    )
    waiting_as = pending.values_list("role", flat=True).first()
    if waiting_as is not None:
        return ALREADY_PENDING if waiting_as == role else PENDING_AS.get(waiting_as, ALREADY_PENDING)
    membership = member_with_number(location.company_id, phone_e164)
    if membership is not None:
        if role == Role.OWNER and membership.role == Role.OWNER:
            return ALREADY_OWNER
        # Someone working in another location of the company can work here too (an extra location); a removed
        # person can be invited back, and so can one whose unanswered invitation was deleted in the admin.
        profile = getattr(membership, "employee_profile", None)
        if (
            role == Role.EMPLOYEE
            and profile is not None
            and profile.removed_at is None
            and not membership.user.invited_phone
            and profile.works_in(location)
        ):
            return "Ta osoba już pracuje w tym lokalu."
        if role == Role.MANAGER and (
            membership.role == Role.OWNER
            or (membership.role == Role.MANAGER and membership.locations.filter(pk=location.pk).exists())
        ):
            return "Ta osoba już zarządza tym lokalem."
    return None


def live_positions(location: Location, position_ids) -> list[Position]:
    """The given positions that belong to this location and are not removed (others are dropped)."""
    if not position_ids:
        return []
    return list(
        Position.objects.for_company(location.company_id).filter(
            location=location, removed_at__isnull=True, pk__in=[str(pk) for pk in position_ids]
        )
    )


def _work_in(membership: Membership, location: Location, positions: list[Position]) -> None:
    """The person works in the location, with these positions there. Nothing changes for someone who already does:
    what the manager has set up since inviting them stays."""
    profile = EmployeeProfile.objects.for_company(membership.company_id).filter(membership=membership).first()
    if profile is None:
        profile = EmployeeProfile.objects.create(membership=membership, home_location=location)
    else:
        profile = lock_person(profile)
        if profile.removed_at is not None:
            restore_employee(profile, location)
        elif profile.works_in(location):
            return
        else:
            # A person who already works in another location of this company keeps their main location and gets
            # this one as an extra location (docs/plan.md, section 27).
            profile.extra_locations.add(location)
    if positions:
        profile.positions.add(*positions)


def _add_invited(invitation: Invitation, positions: list[Position]) -> None:
    """Put the invited employee in the location before they answer."""
    phone, first, last = invitation.phone_e164, invitation.first_name, invitation.last_name
    membership = member_with_number(invitation.company_id, phone)
    if membership is None:
        stand_in = User.objects.create_invited(phone, first, last)
        membership = Membership.objects.create(company_id=invitation.company_id, user=stand_in, role=Role.EMPLOYEE)
    elif removed_from_company(membership):
        # Someone who used to work here: the old profile with its history comes back, but their access, and the bank
        # account number on their account, only when they accept.
        if not membership.user.invited_phone:
            before = membership.user
            membership.user = User.objects.create_invited(phone, first or before.first_name, last or before.last_name)
            membership.save(update_fields=["user"])
        elif first:
            User.objects.filter(pk=membership.user_id).update(first_name=first, last_name=last)
    elif membership.user.invited_phone and first and not membership.user.first_name:
        User.objects.filter(pk=membership.user_id).update(first_name=first, last_name=last)
    _work_in(membership, invitation.location, positions)


@transaction.atomic
def create_invitation(
    location: Location,
    phone_e164: str,
    role: str,
    invited_by,
    first_name: str = "",
    last_name: str = "",
    position_ids=(),
) -> Invitation:
    lock_company(location.company_id)
    problem = invitation_problem(location, phone_e164, role)
    if problem is not None:
        raise HttpError(409, problem)
    try:
        with transaction.atomic():
            invitation = Invitation.objects.create(
                location=location,
                phone_e164=phone_e164,
                role=role,
                invited_by=invited_by,
                first_name=first_name.strip()[:80],
                last_name=last_name.strip()[:120],
            )
    except IntegrityError as exc:
        # The partial unique index: one pending invitation per (location, phone).
        raise HttpError(409, ALREADY_PENDING) from exc
    if role == Role.EMPLOYEE:
        positions = live_positions(location, position_ids)
        invitation.positions.set(positions)
        _add_invited(invitation, positions)
    else:
        from apps.history.services import record

        record(
            f"{role}_invited",
            company_id=location.company_id,
            user=invited_by,
            location=location,
            invitation=invitation,
        )
    return invitation


def may_decide(ctx, role: str) -> bool:
    """Whether this manager of the location sends, cancels and readdresses invitations in this role: a manager's belong
    to the owner, an owner's to the Grafikomat team. `ctx` is their TenantContext."""
    if role == Role.OWNER:
        return ctx.is_support
    return role == Role.EMPLOYEE or ctx.role == Role.OWNER


def number_can_change(profile: EmployeeProfile) -> bool:
    """Nobody logs in to the company with this number yet, so a typo in it can be corrected. Not for somebody who worked
    here before and was invited back: the number is the one of their account, and the profile is their own history (past
    shifts, pay, requests), which only they may open. Their membership is then older than the stand-in that replaced
    their account (`_add_invited`)."""
    user = profile.membership.user
    return bool(user.invited_phone) and user.date_joined <= profile.membership.created_at


def change_invited_phone(ctx, profile: EmployeeProfile, raw: str) -> None:
    """The manager corrects the number of somebody who has not accepted yet (a typo would leave them without a login
    code): their invitations wait for the new number, everything set up for them stays. An invitation this manager could
    not send (`may_decide`) stays with the number it was sent to. `ctx` is the manager's TenantContext. Call inside a
    transaction that holds the company (`lock_company`) and the person."""
    user = profile.membership.user
    try:
        phone = invitable_phone(raw)
    except ValidationError as exc:
        raise HttpError(400, exc.messages[0]) from exc
    if phone == user.shown_phone:
        return
    if not number_can_change(profile):
        raise HttpError(409, NUMBER_IS_LOGIN)
    pending = Invitation.objects.for_company(profile.company_id).filter(status=InvitationStatus.PENDING)
    if member_with_number(profile.company_id, phone) is not None or pending.filter(phone_e164=phone).exists():
        raise HttpError(409, ALREADY_IN_COMPANY)
    roles = [role for role in Role.values if may_decide(ctx, role)]
    pending.filter(phone_e164=user.invited_phone, role__in=roles).update(phone_e164=phone)
    user.invited_phone = phone
    user.save(update_fields=["invited_phone"])


# The reasons in a few words, for a list in a sentence ("Anna Kowalska (już pracuje w tym lokalu)").
SHORT_PROBLEMS = {
    "Ta osoba już pracuje w tym lokalu.": "już pracuje w tym lokalu",
    "Ta osoba już zarządza tym lokalem.": "już zarządza tym lokalem",
    ALREADY_PENDING: "ma już zaproszenie",
    PENDING_AS[Role.EMPLOYEE]: "ma już zaproszenie jako pracownik",
    PENDING_AS[Role.MANAGER]: "ma już zaproszenie jako kierownik",
    "Brak numeru telefonu.": "brak numeru",
    REPEATED: "numer powtarza się na liście",
    "Nie zarządzasz tym lokalem.": "nie zarządzasz tym lokalem",
    "Kierownika zaprasza tylko właściciel firmy.": "kierownika zaprasza tylko właściciel firmy",
}


def short_problem(problem: str) -> str:
    """A wrong number has several messages; all of them are "zły numer" in a list. Already short words (no full stop)
    stay as they are."""
    if not problem.endswith("."):
        return problem
    return SHORT_PROBLEMS.get(problem, "zły numer" if "numer" in problem else problem.rstrip(".").lower())


@dataclass
class Person:
    """One row of a list of people to invite. `location` None = the location the list was sent for."""

    phone: str
    first_name: str = ""
    last_name: str = ""
    position_ids: list = field(default_factory=list)
    location_id: object = None
    role: str = Role.EMPLOYEE
    # Filled by `check_people`.
    location: Location | None = None
    phone_e164: str = ""
    problem: str | None = None


def check_people(ctx, default: Location, people: list[Person], region: str = "PL") -> list[Person]:
    """Find what stands in the way of each invitation (`problem`); nothing is saved. `ctx` is the TenantContext of
    the manager who sends the list: only locations they manage, only the owner invites managers. Numbers without a
    country code are from `region`."""
    managed = {str(loc.pk): loc for loc in ctx.managed_locations()}
    seen: set[tuple] = set()
    for person in people:
        person.location = managed.get(str(person.location_id or default.pk))
        person.problem = None
        person.phone_e164 = ""
        if person.location is None:
            person.problem = "Nie zarządzasz tym lokalem."
            continue
        person.position_ids = [p.pk for p in live_positions(person.location, person.position_ids)]
        if not person.phone.strip():
            person.problem = "Brak numeru telefonu."
            continue
        try:
            person.phone_e164 = invitable_phone(person.phone, region)
        except ValidationError as exc:
            person.problem = exc.messages[0]
            continue
        if person.role == Role.MANAGER and ctx.role != Role.OWNER:
            person.problem = "Kierownika zaprasza tylko właściciel firmy."
            continue
        key = (person.location.pk, person.phone_e164)
        if key in seen:
            person.problem = REPEATED
            continue
        seen.add(key)
        person.problem = invitation_problem(person.location, person.phone_e164, person.role)
    return people


@transaction.atomic
def invite_people(
    ctx, default: Location, people: list[Person], region: str = "PL"
) -> tuple[list[Invitation], list[Person]]:
    """Invite everyone on the list who can be invited; the rest come back with their `problem`."""
    checked = check_people(ctx, default, people, region)
    made: dict[int, Invitation] = {}
    # Everyone invites in the same order: two lists with the same numbers sent at once would otherwise wait for
    # each other in a circle.
    fine = [i for i, person in enumerate(checked) if person.problem is None]
    for i in sorted(fine, key=lambda i: (str(checked[i].location.pk), checked[i].phone_e164)):
        person = checked[i]
        try:
            made[i] = create_invitation(
                person.location,
                person.phone_e164,
                person.role,
                ctx.user,
                person.first_name,
                person.last_name,
                person.position_ids,
            )
        except HttpError as exc:
            person.problem = exc.message
    return [made[i] for i in sorted(made)], [person for i, person in enumerate(checked) if i not in made]


def _decide(invitation_id, status: str, **lookup) -> Invitation:
    """Lock the company and the invitation and move it out of `pending`. Call inside a transaction."""
    company_id = Invitation.objects.filter(pk=invitation_id, **lookup).values_list("company_id", flat=True).first()
    if company_id is None:
        raise HttpError(404, "Nie znaleziono.")
    lock_company(company_id)
    invitation = (
        Invitation.objects.select_for_update(of=("self",))
        .select_related("location", "company")
        .filter(pk=invitation_id, **lookup)
        .first()
    )
    if invitation is None:
        raise HttpError(404, "Nie znaleziono.")
    if invitation.status != InvitationStatus.PENDING:
        raise HttpError(409, ALREADY_DECIDED)
    invitation.status = status
    invitation.decided_at = timezone.now()
    invitation.save(update_fields=["status", "decided_at"])
    return invitation


def _take_over(user: User, stand_in: User, company_id) -> None:
    """What the manager wrote about the person goes to the account where it says nothing yet. The bank account number
    also only when no other company uses the account (the rule of `staffing.api._changed_account`)."""
    changed = []
    for name in ("first_name", "last_name"):
        if not getattr(user, name) and getattr(stand_in, name):
            setattr(user, name, getattr(stand_in, name))
            changed.append(name)
    elsewhere = user.memberships.exclude(company_id=company_id).exists()
    if stand_in.bank_account and not user.bank_account and not elsewhere:
        user.bank_account = stand_in.bank_account
        changed.append("bank_account")
        notify(company_id, [user.pk], "bank_account_set", {"ending": bank_account_ending(user.bank_account)})
    if changed:
        user.save(update_fields=changed)


def _join(invitation: Invitation, user: User) -> Membership:
    """The account's membership in the company, with the profile that has been waiting for it since the invitation
    (whichever invitation of the company is accepted first)."""
    memberships = Membership.objects.for_company(invitation.company_id)
    own = memberships.filter(user=user).first()
    waiting = memberships.filter(user__invited_phone=user.phone_e164).select_related("user").first()
    if waiting is None:
        return own or Membership.objects.create(company_id=invitation.company_id, user=user, role=invitation.role)
    stand_in = waiting.user
    profile = EmployeeProfile.objects.for_company(invitation.company_id).filter(membership=waiting).first()
    if profile is not None:
        profile = lock_person(profile)
    _take_over(user, stand_in, invitation.company_id)
    if own is None:
        waiting.user = user
        waiting.save(update_fields=["user"])
        stand_in.delete()
        return waiting
    if profile is None:
        waiting.delete()
        return own
    if not EmployeeProfile.objects.for_company(invitation.company_id).filter(membership=own).exists():
        profile.membership = own
        profile.save(update_fields=["membership"])
        waiting.delete()
        return own
    # The account got a profile here some other way (the superadmin gave it this number): it takes the locations and
    # positions over, and shifts the other profile already has stay in the history under the name the manager wrote.
    if profile.removed_at is None:
        positions = list(profile.positions.all())
        for location in [profile.home_location, *profile.extra_locations.all()]:
            _work_in(own, location, [p for p in positions if p.location_id == location.pk])
    if not remove_employee(profile):
        stand_in.invited_phone = ""
        stand_in.save(update_fields=["invited_phone"])
    return own


@transaction.atomic
def accept_invitation(invitation_id, user) -> Invitation:
    """Join the company in one transaction: membership, and for an employee the profile that has been in the invited
    location since the invitation. An owner's invitation (only the Grafikomat team sends one) makes the person an
    owner, whatever they were."""
    # Two invitations accepted at once wait for each other, so the second one finds the profile the first one made.
    user = User.objects.select_for_update(no_key=True).get(pk=user.pk)
    invitation = _decide(invitation_id, InvitationStatus.ACCEPTED, phone_e164=user.phone_e164)
    if is_shared_demo(user) and not user.memberships.filter(company_id=invitation.company_id).exists():
        # Whoever knows the public code would see a real company and its people.
        raise HttpError(409, "To konto ma tylko firmę przykładową. Nie może dołączyć do innej.")
    location = invitation.location

    membership = _join(invitation, user)
    if membership.hidden:
        # The team's account joins for real: from now on the company sees it like anyone it invited.
        membership.hidden = False
        membership.role = invitation.role
        membership.save(update_fields=["hidden", "role"])
    if invitation.role == Role.OWNER:
        if membership.role != Role.OWNER:
            membership.role = Role.OWNER
            membership.save(update_fields=["role"])
            membership.locations.clear()  # an owner runs every location
    elif invitation.role == Role.MANAGER:
        if membership.role == Role.EMPLOYEE:
            membership.role = Role.MANAGER
            membership.save(update_fields=["role"])
        if membership.role == Role.MANAGER:
            membership.locations.add(location)
    else:
        # Already so since the invitation, except for one made and accepted at once (`testers.join`) or in the admin.
        _work_in(membership, location, list(invitation.positions.filter(location=location, removed_at__isnull=True)))

    changed = []
    if not user.first_name and invitation.first_name:
        user.first_name = invitation.first_name
        changed.append("first_name")
    if not user.last_name and invitation.last_name:
        user.last_name = invitation.last_name
        changed.append("last_name")
    if changed:
        user.save(update_fields=changed)
    return invitation


def _tell_managers_declined(invitation: Invitation) -> None:
    """The person leaves the location's list with their answer; their shifts still ahead in a published schedule
    become empty and need someone else."""
    from apps.scheduling.models import Assignment, ScheduleVersion

    location = invitation.location
    membership = member_with_number(invitation.company_id, invitation.phone_e164)
    ahead = Assignment.objects.for_company(invitation.company_id).filter(
        employee__membership=membership,
        shift__location=location,
        shift__version__status=ScheduleVersion.Status.PUBLISHED,
        shift__start_at__gt=timezone.now(),
    )
    dates = list(ahead.order_by("shift__start_at").values_list("shift__date", flat=True)) if membership else []
    payload = {
        "name": (membership.user.full_name if membership else "") or phone_for_text(invitation.phone_e164),
        "location_name": location.name,
        "location_id": str(location.pk),
        "count": len(dates),
        "date": dates[0].isoformat() if dates else None,
        "freed": True,
    }
    notify(invitation.company_id, location_manager_ids(location), "invitation_declined", payload)


def _leaving_with(invitation: Invitation) -> EmployeeProfile | None:
    """The person who works in the location only because of this invitation: when it comes to nothing, they leave."""
    membership = member_with_number(invitation.company_id, invitation.phone_e164)
    profile = getattr(membership, "employee_profile", None)
    if (
        invitation.role == Role.EMPLOYEE
        and profile is not None
        and profile.removed_at is None
        and profile.works_in(invitation.location)
    ):
        return profile
    return None


@transaction.atomic
def decline_invitation(invitation_id, user) -> Invitation:
    """The managers hear about it: the person was on their list and maybe already in a schedule."""
    invitation = _decide(invitation_id, InvitationStatus.DECLINED, phone_e164=user.phone_e164)
    if invitation.role == Role.EMPLOYEE:
        _tell_managers_declined(invitation)
    profile = _leaving_with(invitation)
    if profile is not None:
        remove_from_location(profile, invitation.location, waiting=True)
    return invitation


@transaction.atomic
def cancel_invitation(invitation: Invitation, by=None, via: str = "screen") -> Invitation:
    """An invited employee leaves the location's list with the invitation. A manager's cancelling can be restored for
    a day (docs/plan.md, section 96): `invitation.deletion` is then the entry of the list "Usunięte"."""
    from apps.deletions import people

    lock_company(invitation.company_id)
    profile = _leaving_with(invitation)
    # Made while the invitation still waits, so restoring the person makes it wait for an answer again.
    leaving = None
    if profile is not None and by is not None:
        leaving = people.Leaving(profile.membership, invitation.location, by, via)
    invitation = _decide(invitation.pk, InvitationStatus.CANCELLED)
    invitation.deletion = None
    if profile is not None:
        remove_from_location(profile, invitation.location, by, waiting=True, leaving=leaving)
        invitation.deletion = leaving.done(people.PERSON) if leaving is not None else None
    return invitation
