"""Other hours of a published shift: they are always written into the published schedule itself (docs/plan.md, 88).

- `report`: an employee reports the hours they really work on one of their published shifts (at most
  `PAST_DAYS` back). It waits for the manager; a newer report of the same shift replaces the waiting one.
- `decide`: the manager approves or rejects a waiting report. Approved hours become the shift's hours.
- `set_hours`: the manager changes the hours alone, at once (over a waiting report too).
- `_write`: the one place that changes the hours of a published shift. Newer drafts follow, open offers of the
  shift end, and the numbers of the schedule are counted again.
- `check_rules`: what the location's rules say about the new hours. The manager may overrule them (`force`).
- `worked_hours`: the hours of published assignments with the approved change they come from, if any.
- `refresh_after_publish` / `person_left_shift`: a person who loses a published shift loses its waiting report, and
  its approved change stops being about them (`expired`). They are told.

What the schedule shows is what counts: the generator, the validator, the scores, the sums and the pay all read the
shift. An approved `HoursChange` only remembers the hours from before, so that the report can tell overtime and
shorter shifts apart from the plan. A manager's change of a shift that has not started yet is a new plan, not
overtime: it is kept as `HoursChange.Status.PLAN`, for the history.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone
from ninja.errors import HttpError

from apps.notifications.services import location_manager_ids, notify
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion, Shift
from apps.staffing.models import EmployeeProfile
from apps.worktime.models import HoursChange

# How far back an employee may report other hours (the manager may correct any published shift).
PAST_DAYS = 14
MAX_LENGTH = timedelta(hours=24)
# How far from the shift's start hours of the evening before or the night after still mean that shift.
NEXT_DAY_REACH = timedelta(hours=4)
REASON_MAX = 300
TIME_PATTERN = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")

NOT_PUBLISHED = "Inne godziny zapisuje się tylko przy zmianie z opublikowanego grafiku."
TOO_OLD = f"Inne godziny zgłosisz najwyżej {PAST_DAYS} dni wstecz. Starszą zmianę popraw razem z kierownikiem."
SAME_HOURS = "To te same godziny, które są w grafiku. Nic się nie zmieniło."
TOO_LONG = "Zmiana może trwać najwyżej 24 godziny. Sprawdź godziny początku i końca."
DECIDED = "To zgłoszenie jest już rozstrzygnięte albo wycofane. Odśwież ekran."
GONE = "Ta osoba nie ma już tej zmiany w opublikowanym grafiku, więc zgłoszenie wygasło."
OTHER_PERSON = "Tę zmianę ma już inna osoba. Odśwież ekran i sprawdź, czyje godziny zmieniasz."
BREAKS_RULES = "Te godziny łamią zasady: "
CHANGED_MEANWHILE = "Godziny tej zmiany zmieniły się od przygotowania propozycji."
NOBODY = "Na tej zmianie nikogo nie ma, więc nie ma czyich godzin zmienić."


def parse_time(value: str) -> time:
    """ "6:00" or "06:00" -> time(6, 0); a Polish 400 for anything else."""
    match = TIME_PATTERN.match((value or "").strip())
    if match is None:
        raise HttpError(400, "Podaj godzinę w postaci GG:MM, np. 14:30.")
    return time(int(match.group(1)), int(match.group(2)))


def local_time(moment: datetime, tz: ZoneInfo) -> str:
    return f"{moment.astimezone(tz):%H:%M}"


def hours_between(start: datetime, end: datetime) -> float:
    return round((end - start).total_seconds() / 3600, 2)


def resolve(shift: Shift, start: time, end: time) -> tuple[datetime, datetime]:
    """Wall-clock hours of the location -> moments. The start is on the shift's day, or on the day before or after
    when that hour is close to the shift's start now (a night shift may start just before midnight or just after it);
    the end is the first such hour after the start, so an end before the start is the next day, as in the location's
    shift settings."""
    if start == end and shift.end_at - shift.start_at < timedelta(hours=23):
        raise HttpError(400, "Początek i koniec są takie same. Popraw jedną z godzin.")
    tz = ZoneInfo(shift.location.timezone)
    now = shift.start_at.astimezone(tz)
    on_day, *beside = (datetime.combine(shift.date + timedelta(days=d), start, tzinfo=tz) for d in (0, -1, 1))
    near = [c for c in beside if abs(c - now) <= min(NEXT_DAY_REACH, abs(on_day - now))]
    start_at = near[0] if near else on_day
    end_at = datetime.combine(start_at.date(), end, tzinfo=tz)
    if end_at <= start_at:
        end_at = datetime.combine(start_at.date() + timedelta(days=1), end, tzinfo=tz)
    # In UTC: subtracting two moments of one zone ignores a change of the clock (25 h on the October night).
    moments = []
    for local in (start_at, end_at):
        # For a repeated hour choose its first occurrence, consistently with the schedule builder.
        instant = local.astimezone(UTC)
        if instant.astimezone(tz).replace(tzinfo=None) != local.replace(tzinfo=None):
            raise HttpError(400, "Ta godzina nie istnieje w dniu zmiany czasu. Sprawdź początek i koniec.")
        moments.append(instant)
    if moments[1] <= moments[0]:
        raise HttpError(400, "Koniec zmiany musi wypadać po jej początku.")
    return moments[0], moments[1]


# ----------------------------------------------------------------------------------------------- counting


@dataclass(frozen=True)
class Worked:
    """The hours of one published assignment, and the approved change they come from (None: as planned)."""

    start_at: datetime
    end_at: datetime
    change: HoursChange | None

    @property
    def hours(self) -> float:
        return hours_between(self.start_at, self.end_at)

    @property
    def seconds(self) -> float:
        """For sums: add seconds and round the total, not each shift (3 × 8 h 20 min is 25 h, not 24,99)."""
        return (self.end_at - self.start_at).total_seconds()

    @property
    def difference_minutes(self) -> int:
        """Minutes more (+) or less (−) than the schedule said before the change."""
        return difference_minutes(self.change) if self.change else 0


def difference_minutes(change: HoursChange) -> int:
    """How much longer (+) or shorter (−) than planned; 0 for a change of the plan made before the shift."""
    if change.status == HoursChange.Status.PLAN:
        return 0
    planned = change.planned_end_at - change.planned_start_at
    return round(((change.end_at - change.start_at) - planned).total_seconds() / 60)


def _key(assignment: Assignment) -> tuple[str, str, str]:
    return (str(assignment.shift.version.period_id), assignment.shift.slot_key, str(assignment.employee_id))


def _changes_for(assignments: list[Assignment], status: str) -> dict[tuple[str, str, str], HoursChange]:
    rows = [a for a in assignments if a.employee_id]
    if not rows:
        return {}
    company_id = rows[0].company_id
    changes = HoursChange.objects.for_company(company_id).filter(
        status=status,
        employee_id__in={a.employee_id for a in rows},
        period_id__in={a.shift.version.period_id for a in rows},
        slot_key__in={a.shift.slot_key for a in rows},
    )
    return {change.key: change for change in changes}


def worked_hours(assignments: Iterable[Assignment]) -> dict:
    """assignment id -> `Worked` for assignments with a person (shift and version loaded). The hours are always the
    shift's own; a change that a draft or a later version has moved on from says nothing about them."""
    rows = [a for a in assignments if a.employee_id]
    approved = _changes_for(rows, HoursChange.Status.APPROVED)
    result = {}
    for assignment in rows:
        change, shift = approved.get(_key(assignment)), assignment.shift
        if change is not None and (change.start_at, change.end_at) != (shift.start_at, shift.end_at):
            change = None
        result[assignment.pk] = Worked(shift.start_at, shift.end_at, change)
    return result


def planned_hours(assignment: Assignment) -> tuple[datetime, datetime]:
    """The hours the schedule had before an approved change of them, else the ones it has."""
    change = worked_hours([assignment])[assignment.pk].change
    if change is None:
        return assignment.shift.start_at, assignment.shift.end_at
    return change.planned_start_at, change.planned_end_at


def pending_reports(assignments: Iterable[Assignment]) -> dict:
    """assignment id -> the waiting report of the person on it."""
    rows = [a for a in assignments if a.employee_id]
    pending = _changes_for(rows, HoursChange.Status.PENDING)
    return {a.pk: pending[_key(a)] for a in rows if _key(a) in pending}


def current_assignments(changes: list[HoursChange]) -> dict:
    """change id -> the published assignment it is about, while the same person still has the shift (one query)."""
    if not changes:
        return {}
    published = (
        Assignment.objects.for_company(changes[0].company_id)
        .filter(
            shift__version__status=ScheduleVersion.Status.PUBLISHED,
            shift__version__period_id__in={c.period_id for c in changes},
            shift__slot_key__in={c.slot_key for c in changes},
            employee_id__in={c.employee_id for c in changes},
        )
        .select_related("shift__version", "shift__location", "shift__position")
    )
    by_key = {_key(a): a for a in published}
    return {c.pk: by_key[c.key] for c in changes if c.key in by_key}


def published_assignment(change: HoursChange) -> Assignment | None:
    """The published assignment this change is about, while the same person still has the shift."""
    return (
        Assignment.objects.for_company(change.company_id)
        .filter(
            employee_id=change.employee_id,
            shift__slot_key=change.slot_key,
            shift__version__period_id=change.period_id,
            shift__version__status=ScheduleVersion.Status.PUBLISHED,
        )
        .select_related("shift__version", "shift__location", "shift__position", "shift__shift_type")
        .first()
    )


# ----------------------------------------------------------------------------------------------- checks


def _lock_period(period_id) -> None:
    """First the period, then the person, like publishing and the changes in place: hours wait for a schedule that
    is being published and then see its people, instead of deadlocking with it."""
    SchedulePeriod.objects.select_for_update(no_key=True).filter(pk=period_id).first()


def _lock_person(profile_id) -> None:
    """Changes of one person's hours wait for each other (overlap checks see each other's result). `no_key`: rows
    about the person (the history of a schedule being published) can still be added."""
    EmployeeProfile.objects.select_for_update(no_key=True).filter(pk=profile_id).first()


def _load(assignment_id, company_id) -> Assignment:
    assignment = (
        Assignment.objects.for_company(company_id)
        .filter(pk=assignment_id)
        .select_related(
            "shift__version", "shift__location", "shift__position", "shift__shift_type", "employee__membership__user"
        )
        .first()
    )
    if assignment is None:
        raise HttpError(404, "Nie znaleziono tej zmiany.")
    if assignment.shift.version.status != ScheduleVersion.Status.PUBLISHED:
        raise HttpError(409, NOT_PUBLISHED)
    return assignment


def _check_overlap(assignment: Assignment, start_at: datetime, end_at: datetime) -> None:
    """The new hours must not run into another published shift of the same person (any location)."""
    other = (
        Assignment.objects.for_company(assignment.company_id)
        .filter(
            employee_id=assignment.employee_id,
            shift__version__status=ScheduleVersion.Status.PUBLISHED,
            shift__start_at__lt=end_at,
            shift__end_at__gt=start_at,
        )
        .exclude(pk=assignment.pk)
        .select_related("shift__location")
        .order_by("shift__start_at")
        .first()
    )
    if other is not None:
        shift, tz = other.shift, ZoneInfo(other.shift.location.timezone)
        raise HttpError(
            409,
            f"Te godziny nachodzą na inną zmianę tej osoby: {_day(shift.date)}, "
            f"{local_time(shift.start_at, tz)}–{local_time(shift.end_at, tz)}, {shift.location.name}.",
        )


def _check_times(assignment: Assignment, start_at: datetime, end_at: datetime) -> None:
    if end_at - start_at > MAX_LENGTH:
        raise HttpError(400, TOO_LONG)
    _check_overlap(assignment, start_at, end_at)


def check_rules(assignment: Assignment, start_at: datetime, end_at: datetime) -> list[str]:
    """What the location's rules and the person's calendar have against these hours (Polish sentences; empty: fine).
    The manager may overrule all of it. Nothing about shifts that have already started: that is how it was."""
    from apps.scheduling.editing import problems_with_hours

    hard, asked = problems_with_hours(assignment, start_at, end_at)
    return [*hard, *asked]


WEEKDAYS = ("pon.", "wt.", "śr.", "czw.", "pt.", "sob.", "niedz.")


def _day(day) -> str:
    return f"{WEEKDAYS[day.weekday()]} {day:%d.%m}"


# ----------------------------------------------------------------------------------------------- notifications


def payload(change: HoursChange, shift: Shift | None = None) -> dict:
    """What a notification about a change says (the text is built on read)."""
    tz = ZoneInfo(change.location.timezone)
    return {
        "change_id": str(change.pk),
        "date": change.date.isoformat(),
        "start_time": local_time(change.start_at, tz),
        "end_time": local_time(change.end_at, tz),
        "planned_start_time": local_time(change.planned_start_at, tz),
        "planned_end_time": local_time(change.planned_end_at, tz),
        "difference": difference_minutes(change),
        # The manager changed the plan before the shift: no overtime to speak of.
        "in_advance": change.status == HoursChange.Status.PLAN,
        "location_name": change.location.name,
        "position_name": shift.position.name if shift else "",
        "employee_name": change.employee.membership.user.full_name or "Pracownik bez imienia",
        "reason": change.reason,
    }


def _user_of(profile: EmployeeProfile):
    return profile.membership.user_id


# ----------------------------------------------------------------------------------------------- the employee


def check_report(assignment: Assignment, start: time, end: time, *, today=None) -> tuple[datetime, datetime]:
    """The moments of an employee's report of other hours on their published shift, or a Polish HttpError.
    Saves nothing (the assistant checks its proposals with it too)."""
    today = today or timezone.localdate()
    shift = assignment.shift
    if shift.version.status != ScheduleVersion.Status.PUBLISHED:
        raise HttpError(409, NOT_PUBLISHED)
    if shift.date < today - timedelta(days=PAST_DAYS):
        raise HttpError(409, TOO_OLD)
    start_at, end_at = resolve(shift, start, end)
    current = worked_hours([assignment])[assignment.pk]
    if (start_at, end_at) == (current.start_at, current.end_at):
        raise HttpError(400, SAME_HOURS)
    waiting = pending_reports([assignment]).get(assignment.pk)
    if waiting is not None and (waiting.start_at, waiting.end_at) == (start_at, end_at):
        raise HttpError(409, "Takie zgłoszenie już czeka na kierownika.")
    _check_times(assignment, start_at, end_at)
    return start_at, end_at


def report(
    profile: EmployeeProfile,
    assignment_id,
    start: time,
    end: time,
    reason: str,
    user,
    *,
    source_request=None,
    today=None,
) -> HoursChange:
    """The employee's report of other hours on one of their published shifts. It waits for the manager."""
    with transaction.atomic():
        _lock_period(_load(assignment_id, profile.company_id).shift.version.period_id)
        _lock_person(profile.pk)
        assignment = _load(assignment_id, profile.company_id)
        if assignment.employee_id != profile.pk:
            raise HttpError(404, "Nie znaleziono tej zmiany.")
        shift = assignment.shift
        start_at, end_at = check_report(assignment, start, end, today=today)
        planned_start_at, planned_end_at = planned_hours(assignment)
        now = timezone.now()
        HoursChange.objects.for_company(profile.company_id).filter(
            period_id=shift.version.period_id,
            slot_key=shift.slot_key,
            employee=profile,
            status=HoursChange.Status.PENDING,
        ).update(status=HoursChange.Status.CANCELLED, decided_at=now)
        change = HoursChange.objects.create(
            company_id=profile.company_id,
            location=shift.location,
            period_id=shift.version.period_id,
            slot_key=shift.slot_key,
            employee=profile,
            date=shift.date,
            planned_start_at=planned_start_at,
            planned_end_at=planned_end_at,
            start_at=start_at,
            end_at=end_at,
            reason=reason.strip()[:REASON_MAX],
            requested_by=user,
            source_request=source_request,
        )
        notify(profile.company_id, location_manager_ids(shift.location), "hours_reported", payload(change, shift))
    return change


def cancel(change: HoursChange, profile: EmployeeProfile) -> HoursChange:
    """The employee takes back a report that still waits for the manager."""
    with transaction.atomic():
        locked = HoursChange.objects.for_company(change.company_id).select_for_update().get(pk=change.pk)
        if locked.employee_id != profile.pk or locked.by_manager:
            raise HttpError(404, "Nie znaleziono tego zgłoszenia.")
        if locked.status != HoursChange.Status.PENDING:
            raise HttpError(409, DECIDED)
        locked.status = HoursChange.Status.CANCELLED
        locked.decided_at = timezone.now()
        locked.save(update_fields=["status", "decided_at"])
    return locked


# ----------------------------------------------------------------------------------------------- the manager


def _write(assignment: Assignment, start_at: datetime, end_at: datetime, *, forced: bool) -> None:
    """The published shift gets these hours. So does the same shift in newer drafts, while the person has it there
    with the hours it had: publishing a draft must not bring the old ones back. The person stays on it with their
    hours when the schedule is arranged again. `forced`: the manager overruled the rules. The caller holds the period
    and the person."""
    from apps.marketplace.services import ACTIVE, expire_offer, offer_query
    from apps.scheduling.editing import hours_by_hand, hours_by_manager, load_version, save_scores

    shift = assignment.shift
    version, had = shift.version, (shift.start_at, shift.end_at)
    if had == (start_at, end_at):
        return
    drafts = (
        Assignment.objects.for_company(assignment.company_id)
        .filter(
            employee_id=assignment.employee_id,
            shift__version__period_id=version.period_id,
            shift__version__number__gt=version.number,
            shift__slot_key=shift.slot_key,
            shift__start_at=had[0],
            shift__end_at=had[1],
        )
        .select_related("shift__version")
    )
    # Whoever wanted this shift agreed to other hours.
    for offer in offer_query(assignment.company_id).filter(assignment=assignment, status__in=ACTIVE):
        expire_offer(offer)
    by_hand, started = hours_by_hand(shift, start_at, end_at), had[0] <= timezone.now()
    for row in [*drafts, assignment]:
        row.shift.start_at, row.shift.end_at, row.shift.own_hours = start_at, end_at, by_hand
        row.shift.save(update_fields=["start_at", "end_at", "own_hours"])
        hours_by_manager(row.shift)
        # An override of a shift that has not started was about the hours before, one of a started shift is history.
        row.pinned, row.forced = row.pinned or by_hand, forced or (row.forced and started)
        row.save(update_fields=["pinned", "forced"])
    save_scores(version, load_version(version).scores)


def _replace_approved(change: HoursChange, user, now) -> None:
    HoursChange.objects.for_company(change.company_id).filter(
        period_id=change.period_id,
        slot_key=change.slot_key,
        employee_id=change.employee_id,
        status=HoursChange.Status.APPROVED,
    ).exclude(pk=change.pk).update(status=HoursChange.Status.REPLACED, decided_at=now, decided_by=user)


def _rules_or_word(
    assignment: Assignment, start_at: datetime, end_at: datetime, force: bool | None, known: Sequence[str]
) -> bool:
    """Whether the hours break hard rules the manager overrules (`force`, or problems the accepted plan named:
    `known`); without the manager's word a 409 names them, and the ordinary rules worth a question too. `force=None`:
    an app from before this question, which saves the hours as it always did."""
    from apps.scheduling.editing import problems_with_hours

    hard, asked = problems_with_hours(assignment, start_at, end_at)
    if force is False and any(p not in known for p in (*hard, *asked)):
        raise HttpError(409, BREAKS_RULES + " ".join((*hard, *asked)))
    return bool(hard)


def check_approve(change: HoursChange, assignment: Assignment) -> None:
    """Approved hours must not run into another shift of the person (a Polish HttpError). Saves nothing."""
    _check_times(assignment, change.start_at, change.end_at)


def _approve(change: HoursChange, assignment: Assignment, user, now, *, forced: bool) -> None:
    """The reported hours become the shift's; the report remembers what the schedule said before."""
    change.planned_start_at, change.planned_end_at = planned_hours(assignment)
    _replace_approved(change, user, now)
    _write(assignment, change.start_at, change.end_at, forced=forced)
    change.status, change.decided_by, change.decided_at = HoursChange.Status.APPROVED, user, now
    change.save(update_fields=["status", "decided_by", "decided_at", "planned_start_at", "planned_end_at"])


def decide(
    change: HoursChange, user, *, approve: bool, force: bool | None = None, known: Sequence[str] = ()
) -> HoursChange:
    """Approve or reject a waiting report. A report whose person lost the shift ends as expired (409). `force` and
    `known`: see `_rules_or_word`."""
    gone = False
    with transaction.atomic():
        _lock_period(change.period_id)
        _lock_person(change.employee_id)
        locked = (
            HoursChange.objects.for_company(change.company_id)
            .select_for_update()
            .select_related("location", "employee__membership__user")
            .get(pk=change.pk)
        )
        if locked.status != HoursChange.Status.PENDING:
            raise HttpError(409, DECIDED)
        assignment = published_assignment(locked)
        now = timezone.now()
        if assignment is None:
            locked.status, locked.decided_at = HoursChange.Status.EXPIRED, now
            locked.save(update_fields=["status", "decided_at"])
            gone = True
        else:
            if approve:
                check_approve(locked, assignment)
                forced = _rules_or_word(assignment, locked.start_at, locked.end_at, force, known)
                _approve(locked, assignment, user, now, forced=forced)
            else:
                locked.status, locked.decided_by, locked.decided_at = HoursChange.Status.REJECTED, user, now
                locked.save(update_fields=["status", "decided_by", "decided_at"])
            kind = "hours_approved" if approve else "hours_rejected"
            notify(locked.company_id, [_user_of(locked.employee)], kind, payload(locked, assignment.shift))
    if gone:  # after the block, so the cancelled report stays saved
        raise HttpError(409, GONE)
    return locked


def check_set(assignment: Assignment, start: time, end: time) -> tuple[datetime, datetime]:
    """The moments of the manager's own change of a person's hours on a published shift, or a Polish HttpError.
    Saves nothing (the assistant's plan is checked with it before the manager accepts it)."""
    if assignment.employee_id is None:
        raise HttpError(409, NOBODY)
    shift = assignment.shift
    if shift.version.status != ScheduleVersion.Status.PUBLISHED:
        raise HttpError(409, NOT_PUBLISHED)
    start_at, end_at = resolve(shift, start, end)
    current = worked_hours([assignment])[assignment.pk]
    waiting = pending_reports([assignment]).get(assignment.pk)
    if (start_at, end_at) == (current.start_at, current.end_at) and waiting is None:
        raise HttpError(400, SAME_HOURS)
    _check_times(assignment, start_at, end_at)
    return start_at, end_at


@dataclass(frozen=True)
class Seen:
    """What the hours of a shift were when a change of them was prepared (the assistant's plan): the hours that
    counted and the waiting report. Applying the change later checks that both are still the same."""

    start_at: str
    end_at: str
    waiting_id: str | None

    @classmethod
    def of(cls, assignment: Assignment) -> Seen:
        current = worked_hours([assignment])[assignment.pk]
        waiting = pending_reports([assignment]).get(assignment.pk)
        return cls(current.start_at.isoformat(), current.end_at.isoformat(), str(waiting.pk) if waiting else None)

    def as_dict(self) -> dict:
        return {"start_at": self.start_at, "end_at": self.end_at, "waiting_id": self.waiting_id}

    @classmethod
    def from_dict(cls, data: dict | None) -> Seen | None:
        if not data:
            return None
        return cls(data["start_at"], data["end_at"], data.get("waiting_id"))

    def same_as(self, other: Seen) -> bool:
        return (
            datetime.fromisoformat(self.start_at) == datetime.fromisoformat(other.start_at)
            and datetime.fromisoformat(self.end_at) == datetime.fromisoformat(other.end_at)
            and self.waiting_id == other.waiting_id
        )


def compared_with(assignment: Assignment, now: datetime) -> tuple[bool, tuple[datetime, datetime]]:
    """What the manager's change of a shift is compared with: (it has not started yet, the hours before). Before the
    start the hours it has now give way to a new plan; afterwards the plan stays and the difference counts."""
    shift = assignment.shift
    if shift.start_at > now:
        return True, (shift.start_at, shift.end_at)
    return False, planned_hours(assignment)


def set_hours(
    assignment: Assignment,
    start: time,
    end: time,
    reason: str,
    user,
    *,
    employee_id=None,
    seen: Seen | None = None,
    force: bool | None = None,
    known: Sequence[str] = (),
) -> Worked:
    """The manager's own change of one person's hours on a published shift, at once. Before the shift starts it is a
    new plan; afterwards it says how it really was, and the difference counts as overtime or a shorter shift (the
    hours from before bring that back to nothing). A waiting report of the shift is approved when the hours are the
    same, otherwise replaced.

    `employee_id`: the person the manager saw (409 when the shift went to someone else meanwhile). `seen`: the
    hours when the change was prepared (409 when they or the waiting report changed since). `force` and `known`: see
    `_rules_or_word`."""
    with transaction.atomic():
        # The period, the shift row, the person: the order of every change of a published schedule.
        _lock_period(assignment.shift.version.period_id)
        locked = (
            Assignment.objects.for_company(assignment.company_id)
            .select_for_update(of=("self",))
            .filter(pk=assignment.pk)
            .first()
        )
        if locked is None:
            raise HttpError(404, "Nie znaleziono tej zmiany.")
        if locked.employee_id is None:
            raise HttpError(409, NOBODY)
        if employee_id is not None and str(locked.employee_id) != str(employee_id):
            raise HttpError(409, OTHER_PERSON)
        _lock_person(locked.employee_id)
        assignment = _load(assignment.pk, assignment.company_id)
        shift = assignment.shift
        if seen is not None and not seen.same_as(Seen.of(assignment)):
            raise HttpError(409, CHANGED_MEANWHILE)
        start_at, end_at = check_set(assignment, start, end)
        forced = _rules_or_word(assignment, start_at, end_at, force, known)
        waiting = pending_reports([assignment]).get(assignment.pk)
        now = timezone.now()
        employee_user = [_user_of(assignment.employee)]
        if waiting is not None and (waiting.start_at, waiting.end_at) == (start_at, end_at):
            _approve(waiting, assignment, user, now, forced=forced)
            notify(assignment.company_id, employee_user, "hours_approved", payload(waiting, shift))
            return worked_hours([assignment])[assignment.pk]
        if waiting is not None:
            waiting.status, waiting.decided_by, waiting.decided_at = HoursChange.Status.REPLACED, user, now
            waiting.save(update_fields=["status", "decided_by", "decided_at"])
        in_advance, plan = compared_with(assignment, now)
        change = HoursChange(
            company_id=assignment.company_id,
            location=shift.location,
            period_id=shift.version.period_id,
            slot_key=shift.slot_key,
            employee=assignment.employee,
            date=shift.date,
            planned_start_at=plan[0],
            planned_end_at=plan[1],
            start_at=start_at,
            end_at=end_at,
            reason=reason.strip()[:REASON_MAX],
            status=HoursChange.Status.PLAN if in_advance else HoursChange.Status.APPROVED,
            by_manager=True,
            requested_by=user,
            decided_by=user,
            decided_at=now,
        )
        _replace_approved(change, user, now)
        _write(assignment, start_at, end_at, forced=forced)
        # Hours equal to the plan are no change of it.
        if (start_at, end_at) != plan:
            change.save()
        notify(assignment.company_id, employee_user, "hours_set", payload(change, shift))
        return worked_hours([assignment])[assignment.pk]


def _holders(version: ScheduleVersion) -> dict[tuple[str, str], tuple[datetime, datetime]]:
    """(slot_key, employee id) of every filled shift of a version -> its planned hours."""
    return {
        (key, str(employee)): (start, end)
        for key, employee, start, end in Assignment.objects.for_company(version.company_id)
        .filter(shift__version=version, employee__isnull=False)
        .values_list("shift__slot_key", "employee_id", "shift__start_at", "shift__end_at")
    }


def _expire(changes: list[HoursChange], *, replanned: bool = False) -> None:
    """End waiting reports and approved changes for good (`expired`). Each person is told. The person still has the
    shift when `replanned` (the manager gave it other hours in a draft)."""
    if not changes:
        return
    HoursChange.objects.for_company(changes[0].company_id).filter(pk__in=[c.pk for c in changes]).update(
        status=HoursChange.Status.EXPIRED, decided_at=timezone.now()
    )
    for change in changes:
        notify(
            change.company_id,
            [_user_of(change.employee)],
            "hours_lost",
            {**payload(change), "approved": change.status == HoursChange.Status.APPROVED, "replanned": replanned},
        )


def _open_changes(company_id, **filters) -> list[HoursChange]:
    return list(
        HoursChange.objects.for_company(company_id)
        .filter(status__in=[HoursChange.Status.PENDING, HoursChange.Status.APPROVED], **filters)
        .select_related("location", "employee__membership__user")
    )


def person_left_shift(assignment: Assignment, employee_id) -> None:
    """A published shift went from `employee_id` to someone else (or nobody) in place: a handover, the manager's
    change or swap, a clash taken off. Their waiting report and approved change of it expire, and they are told. The
    shift keeps its hours: whoever has it now has the hours the schedule shows."""
    if employee_id is None:
        return
    shift = assignment.shift
    _expire(
        _open_changes(
            assignment.company_id, period_id=shift.version.period_id, slot_key=shift.slot_key, employee_id=employee_id
        )
    )


def shifts_deleted(company_id, period_id, slot_keys: Sequence[str]) -> None:
    """The manager deletes these shifts with their published schedule: other hours of them end, and people are told."""
    _expire(_open_changes(company_id, period_id=period_id, slot_key__in=slot_keys))


def hours_came_back(company_id, change_ids) -> None:
    """A deleted published schedule is back with the waiting reports and approved changes of its shifts, as they were
    (docs/plan.md, section 87; the caller has set their status back). A schedule deleted before hours were written
    into it (docs/plan.md, section 98) gets the approved ones now."""
    back = [c for c in _open_changes(company_id, pk__in=list(change_ids)) if c.status == HoursChange.Status.APPROVED]
    current = current_assignments(back)
    for change in back:
        if (assignment := current.get(change.pk)) is not None:
            _write(assignment, change.start_at, change.end_at, forced=False)


def refresh_after_publish(version: ScheduleVersion) -> int:
    """A newly published version: waiting reports and approved changes of people who no longer have that shift
    expire, and so do the ones about other hours than it has now (the manager's newer decision counts).
    Everyone is told. Returns how many expired."""
    holders = _holders(version)
    open_changes = _open_changes(version.company_id, period_id=version.period_id)
    counted = {c.key: (c.start_at, c.end_at) for c in open_changes if c.status == HoursChange.Status.APPROVED}
    lost, replanned = [], []
    for change in open_changes:
        now = holders.get((change.slot_key, str(change.employee_id)))
        if now is None:
            lost.append(change)
        elif now != counted.get(change.key, (change.planned_start_at, change.planned_end_at)):
            replanned.append(change)
    _expire(lost)
    _expire(replanned, replanned=True)
    return len(lost) + len(replanned)
