"""A person taken off a location's list ("Usuń z lokalu", a cancelled invitation) or out of its managers, and bringing
them back (docs/plan.md, section 88).

Removing does many things at once: it deletes what the person entered (or hides the profile when saved schedules name
it), empties their shifts ahead in the published schedule and in every draft, ends their offers of those shifts and
the other hours agreed for them, and cancels an unanswered invitation. `Leaving` is made right before all that and
writes it down right after, whichever way the removal went. Restoring puts the person back as they were: with their
positions, availability, requests, leave and rates, and on the shifts that are still empty and have not started.
"""

from __future__ import annotations

import contextlib

from django.db.models import ProtectedError, Q, RestrictedError
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts.models import User, phone_for_text
from apps.deletions import services
from apps.deletions.models import Deletion
from apps.deletions.snapshot import Taking, label, loaded, relink, set_back, unmake
from apps.deletions.words import plural
from apps.staffing.models import EmployeeProfile, Position, PositionExperience
from apps.staffing.removal import lock_company
from apps.tenancy.models import Invitation, InvitationStatus, Location, Membership

PERSON, MANAGER = "person", "manager"

LOCATION_GONE = "Tego lokalu już nie ma albo jest w archiwum, więc ta osoba do niego nie wróci."
ACCOUNT_GONE = "Ta osoba usunęła konto, więc nie wróci. Możesz zaprosić ją od nowa."
BACK_ALREADY = "Ta osoba jest już znowu w tym lokalu albo ma nowe zaproszenie. Nowsze zostaje."
CHANGED = "Od usunięcia zmieniło się, gdzie ta osoba pracuje albo czym zarządza, więc tego nie da się już cofnąć."

ASSIGNMENT_FIELDS = ("employee_id", "manual", "borrowed", "pinned", "forced")


def _ahead(profile: EmployeeProfile):
    """The person's shifts that a removal may empty (`scheduling.freeing.free_shifts`)."""
    from apps.scheduling.models import Assignment, ScheduleVersion

    return (
        Assignment.objects.for_company(profile.company_id)
        .filter(employee=profile, shift__start_at__gt=timezone.now())
        .filter(Q(shift__version__status=ScheduleVersion.Status.PUBLISHED) | Q(shift__version__published_at=None))
    )


class Leaving:
    """One removal of a person from a location or from its managers. Made under the removal's locks, before it
    changes anything; `done` after it writes the entry of "Usunięte"."""

    def __init__(self, membership: Membership, location: Location, by, via: str) -> None:
        from apps.assistant.models import ManagerInstruction
        from apps.leave.models import LeaveRequest
        from apps.marketplace.models import ShiftClaim, ShiftOffer
        from apps.marketplace.services import ACTIVE
        from apps.notifications.models import Notification
        from apps.scheduling.models import AssignmentEvent
        from apps.worktime.models import HoursChange

        company = membership.company_id
        self.membership, self.location, self.by, self.via = membership, location, by, via
        self.user = membership.user
        self.profile = profile = EmployeeProfile.objects.for_company(company).filter(membership=membership).first()
        self.shifts = 0
        # Managers and the owner are taken off a location only by the owner, so only the owner brings them back.
        self.owner_only = membership.is_manager
        self.phone = membership.user.shown_phone
        taking = self.taking = Taking()

        # What may be deleted. More than any one way of leaving takes: `Taking` keeps what is really gone.
        taking.take(
            Notification.objects.for_company(company).filter(user_id=self.user.pk),
            Membership.locations.through.objects.filter(membership=membership),
        )
        if profile is not None:
            taking.take(
                PositionExperience.objects.for_company(company).filter(employee=profile),
                ManagerInstruction.objects.for_company(company).filter(employee=profile),
                LeaveRequest.objects.for_company(company).filter(employee=profile),
                EmployeeProfile.positions.through.objects.filter(employeeprofile=profile),
                EmployeeProfile.extra_locations.through.objects.filter(employeeprofile=profile),
            )
        # Everything the person entered, when no saved schedule holds them (then the collector refuses, like the
        # delete would). The row that stands in for an invited person goes with their membership.
        with contextlib.suppress(ProtectedError, RestrictedError):
            taking.take([self.user] if self.user.invited_phone else [membership])

        # What may change and stay.
        taking.changing([membership], "role")
        pending = Invitation.objects.for_company(company).filter(
            phone_e164__in=[self.user.shown_phone, self.user.phone_e164], status=InvitationStatus.PENDING
        )
        taking.changing(pending, "status", "decided_at")
        self._events: set = set()
        if profile is None:
            return
        taking.changing([profile], "is_active", "removed_at", "home_location_id")
        ahead = list(_ahead(profile).select_related("shift__version"))
        self._ahead = [row.pk for row in ahead]
        taking.changing(ahead, *ASSIGNMENT_FIELDS)
        offers = list(
            ShiftOffer.objects.for_company(company).filter(
                Q(offered_by=profile) | Q(assignment__in=self._ahead), status__in=ACTIVE
            )
        )
        taking.changing(offers, "status", "decided_at")
        claims = ShiftClaim.objects.for_company(company).filter(
            Q(employee=profile) | Q(offer__in=[offer.pk for offer in offers]), status=ShiftClaim.Status.PENDING
        )
        taking.changing(claims, "status", "decided_at")
        taking.changing(HoursChange.objects.for_company(company).filter(employee=profile), "status", "decided_at")
        versions = {row.shift.version_id: row.shift.version for row in ahead}
        taking.changing(versions.values(), "scores", "is_complete")
        events = AssignmentEvent.objects.for_company(company).filter(from_employee=profile)
        self._events = set(events.values_list("pk", flat=True))

    def done(self, kind: str) -> Deletion:
        from apps.scheduling.models import Assignment, AssignmentEvent

        company, profile = self.membership.company_id, self.profile
        left = "role"
        if profile is not None:
            made = AssignmentEvent.objects.for_company(company).filter(from_employee=profile, to_employee=None)
            self.taking.making(made.exclude(pk__in=self._events))
            emptied = Assignment.objects.for_company(company).filter(pk__in=self._ahead, employee__isnull=True)
            self.shifts = emptied.count()
            profile = EmployeeProfile.objects.for_company(company).filter(pk=profile.pk).first()
            if profile is None or profile.removed_at is not None:
                left = "company"
            elif not profile.works_in(self.location):
                left = "location"
        return services.record(
            kind=kind,
            company_id=company,
            location=self.location,
            user=self.by,
            via=self.via,
            facts={"left": left, "shifts": self.shifts, **({"owner_only": True} if self.owner_only else {})},
            payload=self.taking.payload(
                user=self.user.pk,
                phone=self.phone,
                membership=self.membership.pk,
                profile=self.profile.pk if self.profile else None,
                location=self.location.pk,
            ),
            employee=profile,
        )


# ------------------------------------------------------------------------------------------------- the list


def _name(deletion: Deletion) -> str:
    """Today's name of the person, read when the list is shown and never stored in the entry. After 24 hours, when
    the person is gone from the company, the entry no longer says who it was."""
    user = None
    if deletion.employee is not None:
        user = deletion.employee.membership.user
    elif deletion.payload:
        pk = deletion.payload["state"]["user"]
        user = User.objects.filter(pk=pk).first()
        if user is None:
            copies = [row for row in deletion.payload["rows"] if row["model"] == label(User) and str(row["pk"]) == pk]
            user = loaded(copies, deletion.company_id).rows[0] if copies else None
    if user is None:
        return ""
    if user.deleted_at is not None:
        return user.shown_name
    return user.full_name or phone_for_text(user.shown_phone)


def title(deletion: Deletion) -> str:
    name = _name(deletion) or "Osoba"
    if deletion.kind == MANAGER and deletion.facts["left"] == "role":
        return f"{name}: rola kierownika lokalu"
    count = deletion.facts.get("shifts", 0)
    shifts = f" ({count} {plural(count, 'zmiana', 'zmiany', 'zmian')} w grafiku)" if count else ""
    return f"{name}: usunięcie z lokalu{shifts}"


# -------------------------------------------------------------------------------------------------- coming back


def _without_stale(back, company) -> None:
    """Positions hidden by now and locations archived by now are not given back to the person."""
    hidden = set(Position.objects.for_company(company).filter(removed_at__isnull=False).values_list("pk", flat=True))
    closed = set(Location.objects.for_company(company).filter(archived_at__isnull=False).values_list("pk", flat=True))
    links = (EmployeeProfile.positions.through, EmployeeProfile.extra_locations.through, PositionExperience)
    back.rows = [
        row
        for row in back.rows
        if not (
            isinstance(row, links)
            and (getattr(row, "position_id", None) in hidden or getattr(row, "location_id", None) in closed)
        )
    ]


def _busy(assignment, profile_id) -> bool:
    """The person has another shift at that time by now, in a schedule people see or in a draft."""
    from apps.scheduling.models import Assignment, ScheduleVersion

    shift = assignment.shift
    others = (
        Assignment.objects.for_company(assignment.company_id)
        .filter(employee_id=profile_id, shift__start_at__lt=shift.end_at, shift__end_at__gt=shift.start_at)
        .filter(Q(shift__version__status=ScheduleVersion.Status.PUBLISHED) | Q(shift__version__published_at=None))
        .exclude(pk=assignment.pk)
    )
    return others.exists()


def _shifts_back(payload: dict, company, profile_id, now) -> tuple[int, int]:
    """The person gets back the shifts that the removal emptied, where the place is still as the removal left it, the
    shift has not started and they have no other one then. Returns how many came back and how many did not."""
    from apps.marketplace.models import ShiftClaim, ShiftOffer
    from apps.marketplace.services import ACTIVE
    from apps.scheduling import editing
    from apps.scheduling.models import Assignment, AssignmentEvent, ScheduleVersion
    from apps.worktime.models import HoursChange
    from apps.worktime.services import hours_came_back

    changes = payload["changed"]
    back, places, versions = [], set(), {}
    emptied = [c for c in changes if c["model"] == label(Assignment)]
    rows = Assignment.objects.for_company(company).select_related("shift__version__period__location")
    for change in sorted(emptied, key=lambda c: c["pk"]):
        row = rows.select_for_update(of=("self",)).filter(pk=change["pk"]).first()
        if row is None or row.shift.start_at <= now or _busy(row, profile_id) or set_back([change]):
            continue
        back.append(row.pk)
        versions[row.shift.version_id] = row.shift.version
        if row.shift.version.status == ScheduleVersion.Status.PUBLISHED:
            places.add((str(row.shift.version.period_id), row.shift.slot_key))

    # What ended with those shifts: the history row "from the person to nobody", the person's offers of them with
    # their volunteers, and other hours agreed for them.
    unmake(
        [
            row
            for row in payload["made"]
            if row["model"] == label(AssignmentEvent)
            and (str(row["fields"]["period"]), row["fields"]["slot_key"]) in places
        ]
    )
    offers = ShiftOffer.objects.for_company(company)
    open_again = []
    for change in [c for c in changes if c["model"] == label(ShiftOffer)]:
        if offers.filter(pk=change["pk"], assignment__in=back).exists() and not set_back([change]):
            open_again.append(change["pk"])
    for change in [c for c in changes if c["model"] == label(ShiftClaim)]:
        claim = ShiftClaim.objects.for_company(company).select_related("offer").filter(pk=change["pk"]).first()
        if claim is not None and (str(claim.offer_id) in open_again or claim.offer.status in ACTIVE):
            set_back([change])
    hours = []
    for change in [c for c in changes if c["model"] == label(HoursChange)]:
        row = HoursChange.objects.for_company(company).filter(pk=change["pk"]).first()
        if row is not None and (str(row.period_id), row.slot_key) in places and not set_back([change]):
            hours.append(row.pk)
    hours_came_back(company, hours)

    missing = len(emptied) - len(back)
    scores = [c for c in changes if c["model"] == label(ScheduleVersion)]
    if missing or set_back(scores):
        for version in versions.values():
            shown = (
                version.status == ScheduleVersion.Status.PUBLISHED or editing.latest_version(version.period) == version
            )
            if shown:
                editing.save_scores(version, editing.load_version(version).scores)
    return len(back), missing


def restore(deletion: Deletion, by) -> list[str]:
    from apps.notifications.services import location_manager_ids, notify
    from apps.scheduling.freeing import lock_schedules
    from apps.tenancy.invitations import member_with_number

    payload, facts, company = deletion.payload, deletion.facts, deletion.company_id
    state, changes = payload["state"], payload["changed"]
    lock_company(company)
    lock_schedules(company)
    location = Location.objects.for_company(company).filter(pk=deletion.location_id, archived_at__isnull=True).first()
    if location is None:
        raise HttpError(409, LOCATION_GONE)
    back = loaded(payload["rows"], company, payload.get("emptied", ()))
    account = User.objects.filter(pk=state["user"]).first() or next(iter(back.of(User)), None)
    if account is None or account.deleted_at is not None:
        raise HttpError(409, ACCOUNT_GONE)

    membership = Membership.objects.for_company(company).select_for_update(no_key=True).filter(pk=state["membership"])
    membership = membership.first()
    profiles = EmployeeProfile.objects.for_company(company).select_for_update(no_key=True)
    profile = profiles.filter(pk=state["profile"]).first() if state["profile"] else None
    if membership is None:
        # Gone from the company entirely. Not when the number is back some other way: invited again, or accepted.
        again = Invitation.objects.for_company(company).filter(
            phone_e164=account.shown_phone, status=InvitationStatus.PENDING
        )
        if not back.of(Membership) or member_with_number(company, account.shown_phone) or again.exists():
            raise HttpError(409, BACK_ALREADY if back.of(Membership) else CHANGED)
    elif facts["left"] == "location" and (
        profile is None or profile.removed_at is not None or profile.works_in(location)
    ):
        raise HttpError(409, BACK_ALREADY if profile is not None and profile.removed_at is None else CHANGED)
    elif facts["left"] == "company" and state["profile"] and profile is None and not back.of(EmployeeProfile):
        raise HttpError(409, CHANGED)

    # The person as they were: role, main location, in the schedule or not. Changed again since: the newer stays.
    if set_back([c for c in changes if c["model"] in (label(Membership), label(EmployeeProfile))]):
        raise HttpError(409, CHANGED)
    _without_stale(back, company)
    back.insert()
    relink(payload["nulled"])
    set_back([c for c in changes if c["model"] == label(Invitation)])

    notes = []
    returned = missing = 0
    if state["profile"]:
        returned, missing = _shifts_back(payload, company, state["profile"], timezone.now())
        profile = EmployeeProfile.objects.for_company(company).filter(pk=state["profile"]).first()
        deletion.employee = profile
        deletion.save(update_fields=["employee"])
    if missing:
        came = plural(missing, "wróciła", "wróciły", "wróciło")
        notes.append(
            f"{missing} {plural(missing, 'zmiana', 'zmiany', 'zmian')} tej osoby nie {came}. Miejsce ma już kogoś "
            "innego, zmiana się zaczęła albo ta osoba ma wtedy inną zmianę."
        )

    name = account.full_name or phone_for_text(account.shown_phone)
    about = {"location_name": location.name, "location_id": str(location.pk), "shifts": returned}
    if account.pk != by.pk:
        # Somebody who only runs the location again hears what a new manager hears.
        role_only = deletion.kind == MANAGER and facts["left"] == "role"
        notify(company, [account.pk], "made_manager" if role_only else "back_in_location", about)
    if returned:
        others = set(location_manager_ids(location)) - {by.pk, account.pk}
        notify(company, others, "person_back", {**about, "name": name})
    return notes
