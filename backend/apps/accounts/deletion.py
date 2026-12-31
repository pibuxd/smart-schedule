"""Deleting one's own account ("Usuń konto", docs/spec.md "Usuwanie konta").

What says who the person is goes: name, phone number, payout account, notifications, phones for push, their
requests and messages to the assistant, availability and offers. Shifts in saved schedules, hours and their history
stay for the company's records, shown as "Osoba usunięta" (the same hidden profile as `staffing.removal`). A person
with nothing kept is deleted for good. The phone number is free again at once.

An owner of a company where anyone else works hands it to one of its managers first; with no other manager the
account cannot be deleted yet. The Grafikomat team's hidden access (`Membership.hidden`) counts as nobody: it neither
owns a company here nor takes one over.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from django.db import transaction
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts.models import LoginCode, User, no_number
from apps.tenancy.models import Company, Invitation, Membership, Role

DELETED_FIRST_NAME = "Osoba"
DELETED_LAST_NAME = "usunięta"


@dataclass
class Handover:
    """A company only this person owns, and the managers who can take it over."""

    company: Company
    candidates: list[User] = field(default_factory=list)


@dataclass
class DeletionCheck:
    handovers: list[Handover]
    keeps_history: bool


def check(user: User) -> DeletionCheck:
    """What deleting this account needs (a new owner per company) and whether shifts stay in history."""
    from apps.scheduling.models import Assignment

    handovers = []
    memberships = Membership.objects.filter(user=user, hidden=False).select_related("company")  # tenant-ok: own
    for membership in memberships.order_by("company__name"):
        if membership.role != Role.OWNER:
            continue
        # People who have not accepted their invitation yet are nobody to hand it to, or to keep it for.
        company_people = Membership.objects.filter(  # tenant-ok: owner handover
            company_id=membership.company_id, hidden=False, user__invited_phone=""
        ).exclude(user=user)
        if not company_people.exists() or company_people.filter(role=Role.OWNER).exists():
            continue
        managers = company_people.filter(role=Role.MANAGER, user__is_active=True).select_related("user")
        handovers.append(
            Handover(
                company=membership.company,
                candidates=sorted((m.user for m in managers), key=lambda u: (u.full_name.lower(), str(u.pk))),
            )
        )
    keeps_history = Assignment.objects.filter(employee__membership__user=user).exists()  # tenant-ok: own shifts
    return DeletionCheck(handovers=handovers, keeps_history=keeps_history)


def _tell_managers(profile, user: User) -> None:
    """The person's shifts still ahead in published schedules stay under "Osoba usunięta": the managers of each
    location learn that someone else has to take them. No name: the person asked to be forgotten."""
    from apps.notifications.services import location_manager_ids, notify
    from apps.scheduling.models import Assignment, ScheduleVersion

    ahead = (
        Assignment.objects.for_company(profile.company_id)
        .filter(
            employee=profile,
            shift__version__status=ScheduleVersion.Status.PUBLISHED,
            shift__start_at__gt=timezone.now(),
        )
        .select_related("shift__location", "shift__version")
        .order_by("shift__start_at")
    )
    shifts = {}
    for assignment in ahead:
        shifts.setdefault(assignment.shift.version.period_id, []).append(assignment.shift)
    for period_id, mine in shifts.items():
        location = mine[0].location
        payload = {
            "count": len(mine),
            "date": mine[0].date.isoformat(),
            "location_name": location.name,
            "location_id": str(location.pk),
            "period_id": str(period_id),
        }
        notify(profile.company_id, set(location_manager_ids(location)) - {user.pk}, "account_deleted", payload)


@transaction.atomic
def delete_account(user: User, new_owners: dict[str, str]) -> bool:
    """Delete the account; `new_owners` maps company id -> user id of the manager who takes it over.
    Returns True when the account row is gone, False when it stays anonymous for the schedule history."""
    from apps.assistant.models import AssistantCommand, ManagerInstruction
    from apps.availability.models import AvailabilityDay, AvailabilityPattern, AvailabilitySubmission, TextRequest
    from apps.deletions.services import Forgetting
    from apps.notifications.models import Notification, PushDevice
    from apps.notifications.services import notify
    from apps.staffing.models import EmployeeProfile
    from apps.staffing.removal import remove_employee

    # What was deleted in the person's companies and can still be restored (docs/plan.md, section 87) loses their
    # requests and messages too. First, because restoring takes that lock first as well.
    forgetting = Forgetting(user)
    user = User.objects.select_for_update().filter(pk=user.pk, deleted_at__isnull=True).first()
    if user is None:
        return True  # the same person tapped it on another device a moment ago
    if user.is_staff or user.is_superuser:
        raise HttpError(409, "Konto administratora usuwa się w panelu admina.")

    for handover in check(user).handovers:
        chosen = new_owners.get(str(handover.company.pk))
        heir = next((c for c in handover.candidates if str(c.pk) == chosen), None)
        if heir is None:
            if not handover.candidates:
                raise HttpError(
                    409,
                    f"W firmie „{handover.company.name}” nie ma innego kierownika. Zaproś kierownika, a potem przekaż "
                    "mu firmę przy usuwaniu konta.",
                )
            raise HttpError(400, f"Wybierz kierownika, który przejmie firmę „{handover.company.name}”.")
        Membership.objects.filter(company=handover.company, user=heir).update(role=Role.OWNER)  # tenant-ok: handover
        notify(handover.company.pk, [heir.pk], "company_taken_over", {"company_name": handover.company.name})

    def forget(profile: EmployeeProfile) -> None:
        _tell_managers(profile, user)
        # The person's own words and plans; shifts and hours stay.
        for model in (TextRequest, AvailabilityDay, AvailabilityPattern, AvailabilitySubmission):
            model.objects.filter(employee=profile).delete()  # tenant-ok: own profile
        remove_employee(profile)

    for membership in Membership.objects.filter(user=user).select_related("company"):  # tenant-ok: own memberships
        profile = getattr(membership, "employee_profile", None)
        if profile is not None:
            forget(profile)
        if not Membership.objects.filter(pk=membership.pk).exists():  # tenant-ok: removed with the profile
            continue
        if EmployeeProfile.objects.filter(membership=membership).exists():  # tenant-ok: own profile
            # A hidden profile keeps the shifts; it no longer manages anything.
            membership.role = Role.EMPLOYEE
            membership.save(update_fields=["role"])
            membership.locations.clear()
        else:
            membership.delete()

    AssistantCommand.objects.filter(created_by=user).delete()
    ManagerInstruction.objects.filter(created_by=user).update(source_text="")
    Notification.objects.filter(user=user).delete()  # tenant-ok: own notifications
    PushDevice.objects.filter(user=user).delete()
    # The number and the code go; the rows still count towards the SMS limit of the address (the task
    # `delete_old_login_codes` removes them after a day).
    LoginCode.objects.filter(phone_e164=user.phone_e164).update(phone_e164="", code_hash="")
    # Answered ones too: they keep the number and the name the manager typed.
    Invitation.objects.filter(phone_e164=user.phone_e164).delete()  # tenant-ok: own invitations
    # Companies that invited this number and were not answered set the person up already.
    for stand_in in User.objects.filter(invited_phone=user.phone_e164):
        for membership in Membership.objects.filter(user=stand_in):  # tenant-ok: this person, not accepted yet
            profile = getattr(membership, "employee_profile", None)
            if profile is not None:
                forget(profile)
        if Membership.objects.filter(user=stand_in).exists():  # tenant-ok: kept for the schedule history
            _make_anonymous(stand_in)

    if not Membership.objects.filter(user=user).exists():  # tenant-ok: nothing kept
        user.delete()
        forgetting.finish()
        return True
    # Kept only so the shifts in saved schedules have someone; nobody can log in as it (the session hash includes
    # the phone, so every session ends) and the number can open a new account.
    _make_anonymous(user)
    forgetting.finish()
    return False


def _make_anonymous(user: User) -> None:
    user.first_name, user.last_name = DELETED_FIRST_NAME, DELETED_LAST_NAME
    user.bank_account = ""
    user.phone_e164, user.invited_phone = no_number(user), ""
    user.is_active = False
    user.deleted_at = timezone.now()
    user.set_unusable_password()
    user.save()
