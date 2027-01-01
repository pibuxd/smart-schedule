"""Looking at a schedule version, editing it by hand, and publishing it.

- `load_version` reads a saved version for the engine (its own slots, people and pins) and validates it.
- `check_changes` / `apply_changes`: a manual change (who works which slot) is validated by the same validator as
  the generator's result; a change that would add a hard problem is refused with the validator's sentences,
  unless the manager forces it (`force=True`): the manager has the last word, so the person is saved as
  `forced` and pinned, and the validator reports those problems as waived (they never block publishing).
  Only the newest version of a period can be edited, and only while it is a draft. Days that have passed can be
  corrected too (someone swapped outside the app), so hours are counted as they were worked; such a
  correction is pinned, because arranging again must not undo what really happened.
- `find_clashes`: other shifts of the person at the same time (here, or another location's draft or published
  schedule); with `remove_clashes` the manager's confirmed change takes the person off them first.
- `add_seat` / `remove_seat`: one more or one fewer place on a shift of one day. The same number is saved as that
  date's staffing (`apps.staffing.day_staffing`), so arranging the schedule again keeps it.
- `add_shift` / `change_hours`: a shift outside the location's settings (any day, hours and position), or other hours of
  one place. Both are the manager's own (`Shift.own_hours`), checked like any manual change of people, and stay when
  the schedule is arranged again (docs/plan.md, section 75).
- `start_draft`: editing a published schedule starts a new draft copy (publishing makes it the published one).
- `delete_version`: the bin removes the version on screen, also the published schedule ("Usuń grafik"): people no longer
  see it and are told, but shifts that have started stay, because hours and pay are counted from them.
- `publish`: the draft becomes the published version, the previous one is kept as history, the history of
  assignments (`AssignmentEvent`) gets one row for every slot whose person changed, open offers of given-away
  shifts follow the slot (or end, when the giver lost it), and the employees of the location get an in-app notice.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from functools import partial
from time import monotonic
from typing import TYPE_CHECKING, Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from ninja.errors import HttpError

from apps.core.names import by_surname
from apps.scheduling.models import (
    MOVED,
    Assignment,
    AssignmentEvent,
    GenerationRun,
    SchedulePeriod,
    ScheduleVersion,
    Shift,
)
from apps.scheduling.periods import ARRANGING
from apps.scheduling.problem_builder import BuiltProblem, build_problem_for_version, saved_places, slot_key
from apps.staffing import day_staffing
from apps.staffing.models import MAIN_SET, EmployeeProfile, LocationClosure, Position, ShiftType, works_in_q
from apps.tenancy.models import Role
from engine.explain import added_violations, new_soft_violations, new_waived_violations, without_pin, worse_for_shift
from engine.problem import Problem, Slot, shift_bounds
from engine.scoring import Scores, score
from engine.validator import FORCEABLE, WAIVABLE, Code, ValidationReport, Violation, position_violation, validate

if TYPE_CHECKING:
    from apps.deletions.models import Deletion

# Hard rules the manager may break by hand (docs/plan.md, section 26, point 7): the generator always keeps them,
# but a manual change, a removed place or publishing is not refused; the manager sees them as a warning. The target of
# hours is one of them, because whoever loses a shift falls below it and has no shift to be put on "anyway".
MANAGER_MAY_BREAK = frozenset({Code.EXPERIENCE, "target_hours"})


def _may_keep(violation: Violation) -> bool:
    return violation.code in MANAGER_MAY_BREAK or violation.rule_code in MANAGER_MAY_BREAK


def blocking(violations) -> list[Violation]:
    """Hard problems that stop a manual change or publishing."""
    return [v for v in violations if not _may_keep(v)]


def accepted(violations) -> list[Violation]:
    """Hard problems the manager is allowed to keep (shown as a warning, never refused)."""
    return [v for v in violations if _may_keep(v)]


# Switched off or removed while the screen was open.
PERSON_GONE = "Tej osoby nie ma już w tym lokalu. Odśwież stronę."
NOT_EDITABLE = "Ten grafik jest już opublikowany albo jest starszą wersją. Zacznij poprawki od najnowszej wersji."


@dataclass
class LoadedVersion:
    version: ScheduleVersion
    built: BuiltProblem
    schedule: dict[str, str | None]
    report: ValidationReport

    @property
    def problem(self) -> Problem:
        return self.built.problem

    @property
    def location_id(self) -> str:
        return str(self.version.period.location_id)

    @property
    def scores(self) -> Scores:
        return score(self.problem, self.report, location=self.location_id)


def load_version(version: ScheduleVersion) -> LoadedVersion:
    built, schedule = build_problem_for_version(version)
    return LoadedVersion(version, built, schedule, validate(built.problem, schedule))


def latest_version(period: SchedulePeriod) -> ScheduleVersion | None:
    return ScheduleVersion.objects.for_company(period.company_id).filter(period=period).order_by("-number").first()


def is_editable(version: ScheduleVersion) -> bool:
    if version.status != ScheduleVersion.Status.DRAFT:
        return False
    newest = latest_version(version.period)
    return newest is not None and newest.pk == version.pk


def to_fix(loaded: LoadedVersion) -> list[Violation]:
    """The hard problems of a saved schedule without those only about shifts that have already started. Who worked them
    is a fact: someone removed from the location or moved to another position since still worked there, and a
    correction has to be published for the hours to count."""
    return [v for v in loaded.report.hard if not _is_fact(loaded.problem, v)]


def _is_fact(problem: Problem, violation: Violation) -> bool:
    """Only about shifts that have already started: how they were worked cannot be arranged differently any more."""
    now, slots = timezone.now(), problem.slot_by_id
    about = violation.slots or violation.counted
    return violation.code in WAIVABLE and bool(about) and all(slots[s].start_utc <= now for s in about)


def published_version(version: ScheduleVersion) -> ScheduleVersion | None:
    """The published schedule of the same period: what people see now."""
    return (
        ScheduleVersion.objects.for_company(version.company_id)
        .select_related("period__location")
        .filter(period_id=version.period_id, status=ScheduleVersion.Status.PUBLISHED)
        .first()
    )


def stops_publishing(loaded: LoadedVersion) -> list[Violation]:
    """The problems of `to_fix` this schedule cannot be published with. A correction may keep what the manager can
    overrule and the published schedule has too (a rule became "bez wyjątków" since, somebody marked another day):
    people work by that schedule already, so it is a warning and no reason to hold back a change about somebody else.
    Someone who left or two shifts at once still have to be dealt with."""
    problems = blocking(to_fix(loaded))
    if loaded.version.status != ScheduleVersion.Status.DRAFT or not any(v.code in FORCEABLE for v in problems):
        return problems
    published = published_version(loaded.version)
    if published is None:
        return problems
    now = load_version(published)
    # Somebody's shift with other hours (the day's staffing changed and the schedule was arranged again) is a new one.
    had = {(s.id, s.start_utc, s.end_utc): now.schedule.get(s.id) for s in now.problem.slots}
    gained = {
        s.id: person
        for s in loaded.problem.slots
        if (person := loaded.schedule.get(s.id)) and had.get((s.id, s.start_utc, s.end_utc)) != person
    }
    added = added_violations(now.report, loaded.report, gained)
    return [v for v in problems if v.code not in FORCEABLE or v in added]


def save_scores(version: ScheduleVersion, scores: Scores) -> None:
    notes = (version.scores or {}).get("notes", [])
    version.scores = {**scores.as_dict(), "notes": notes, **moved_hours(version)}
    version.is_complete = scores.is_complete
    version.save(update_fields=["scores", "is_complete"])


# ----------------------------------------------------------------------------------------------- manual changes


@dataclass(frozen=True)
class CheckResult:
    ok: bool
    problems: list[str]  # new hard problems (Polish sentences); empty when ok
    warnings: list[str]  # new broken soft rules, for information (with clashes: once the person is off them)
    before: Scores
    after: Scores
    # Not ok, but the manager may save it anyway (`force`): every new problem is one the manager can overrule.
    can_force: bool = False
    # Slot keys that get the `forced` mark when the change is saved with `force`, and the scores then.
    forced: frozenset[str] = field(default_factory=frozenset)
    after_forced: Scores | None = None
    clashes: list = field(default_factory=list)  # Clash: other shifts of the person at the same time
    problems_if_removed: list[str] = field(default_factory=list)  # new hard problems left after taking them off
    # Those problems are all ones the manager may overrule: one confirmation sends `remove_clashes` and `force`.
    can_force_if_removed: bool = False

    @property
    def ok_if_removed(self) -> bool:
        """Fine once the person is taken off the clashing shifts (and the manager may change all of them)."""
        return all(c.can_remove for c in self.clashes) and not self.problems_if_removed


def _resolve(loaded: LoadedVersion, changes: Mapping[str, str | None]) -> dict[str, str | None]:
    """shift id -> employee id, translated to slot keys; refuses unknown shifts and people."""
    shifts = dict(
        (str(pk), key)
        for pk, key in Shift.objects.for_company(loaded.version.company_id)
        .filter(version=loaded.version, pk__in=list(changes))
        .values_list("pk", "slot_key")
    )
    result = {}
    for shift_id, employee_id in changes.items():
        if shift_id not in shifts:
            raise HttpError(404, "Nie ma takiej zmiany w tym grafiku.")
        if employee_id is not None and employee_id not in loaded.problem.employee_by_id:
            raise HttpError(404, PERSON_GONE)
        result[shifts[shift_id]] = employee_id
    return result


WEEKDAYS = ("pon.", "wt.", "śr.", "czw.", "pt.", "sob.", "niedz.")


@dataclass(frozen=True)
class Clash:
    """Another shift the person put on a shift has at the same time: in this schedule, or in a draft or the published
    schedule of another location. The manager may take the person off it (docs/plan.md, section 27)."""

    employee: str
    shift_id: str
    version_id: str
    period_id: str
    location_id: str
    location_name: str
    kind: str  # "here", "draft" or "published"
    start: datetime
    end: datetime
    text: str
    can_remove: bool
    reason: str = ""  # why the person cannot be taken off it
    slot_key: str = ""  # "here": the slot of this schedule


def _when(start: datetime, end: datetime, tz: str) -> str:
    begin, finish = start.astimezone(ZoneInfo(tz)), end.astimezone(ZoneInfo(tz))
    return f"{WEEKDAYS[begin.weekday()]} {begin:%d.%m}, {begin:%H:%M}–{finish:%H:%M}"


def _other_version_ids(version: ScheduleVersion) -> list:
    return _versions_around(version.period)


def _versions_around(period: SchedulePeriod) -> list:
    """Versions of other periods around this one that hold people's shifts: each published schedule, and its
    newest draft when that is newer."""
    other_versions: dict = {}
    for version_id, period_id, status in (
        ScheduleVersion.objects.for_company(period.company_id)
        .filter(status__in=[ScheduleVersion.Status.DRAFT, ScheduleVersion.Status.PUBLISHED])
        .exclude(period_id=period.pk)
        .filter(
            period__start__lte=period.end + timedelta(days=1),
            period__end__gte=period.start - timedelta(days=1),
        )
        .order_by("number")
        .values_list("pk", "period_id", "status")
    ):
        kept = other_versions.setdefault(period_id, {})
        if status == ScheduleVersion.Status.PUBLISHED:
            kept.clear()  # an older draft is history once a newer version is published
        kept[status] = version_id
    return [v for kept in other_versions.values() for v in kept.values()]


def busy_elsewhere(period: SchedulePeriod, people, start: datetime, end: datetime) -> list[tuple]:
    """Shifts these people have between `start` and `end` in the schedules of other periods (published, or a newer
    draft): (employee id, start, end). A deleted schedule that comes back gives no shift to somebody busy by now
    (docs/plan.md, section 87)."""
    rows = Assignment.objects.for_company(period.company_id).filter(
        shift__version__in=_versions_around(period),
        employee__in=people,
        shift__start_at__lt=end,
        shift__end_at__gt=start,
    )
    return list(rows.values_list("employee_id", "shift__start_at", "shift__end_at"))


@dataclass(frozen=True)
class _Around:
    """What clashes are looked up in, read once for all the drops of a drag."""

    shift_ids: Mapping[str, str]  # slot key -> shift id, in this schedule
    elsewhere: list[Assignment]  # people's shifts in the other schedules on the days of this one


def _around(loaded: LoadedVersion, people: set[str] | None = None) -> _Around:
    """`people`: only their shifts elsewhere (None: everyone's)."""
    version, day = loaded.version, timedelta(days=1)
    shifts = Shift.objects.for_company(version.company_id).filter(version=version)
    rows = (
        Assignment.objects.for_company(version.company_id)
        .filter(
            shift__version__in=_other_version_ids(version),
            shift__date__range=(version.period.start - day, version.period.end + day),
            employee__isnull=False,
        )
        .select_related("shift__location", "shift__version")
    )
    if people is not None:
        rows = rows.filter(employee__in=people)
    return _Around({key: str(pk) for pk, key in shifts.values_list("pk", "slot_key")}, list(rows))


def find_clashes(
    loaded: LoadedVersion,
    by_key: Mapping[str, str | None],
    manages: set[str] | None = None,
    around: _Around | None = None,
) -> list[Clash]:
    """Shifts at the same time as the new assignments in `by_key` (slot key -> employee). `manages`: the ids of the
    locations the manager runs (None: all); only their schedules can be changed from here."""
    problem, version = loaded.problem, loaded.version
    slots = problem.slot_by_id
    wanted = {
        key: employee
        for key, employee in by_key.items()
        if employee and key in slots and loaded.schedule.get(key) != employee
    }
    if not wanted:
        return []
    around = around or _around(loaded, set(wanted.values()))
    names = {e.id: e.name for e in problem.employees}
    after = {**loaded.schedule, **by_key}
    result: list[Clash] = []
    # In this schedule: the person stays on another slot at the same time.
    here_keys = {
        other: key
        for key, employee in wanted.items()
        for other, someone in after.items()
        if other != key
        and other not in by_key  # asked for in the same change: stays a problem
        and someone == employee
        and other in slots
        and slots[other].start_utc < slots[key].end_utc
        and slots[key].start_utc < slots[other].end_utc
    }
    location = version.period.location
    for other in here_keys:
        slot = slots[other]
        employee = after[other]
        result.append(
            Clash(
                employee=employee,
                shift_id=around.shift_ids[other],
                version_id=str(version.pk),
                period_id=str(version.period_id),
                location_id=str(location.pk),
                location_name=location.name,
                kind="here",
                start=slot.start_utc,
                end=slot.end_utc,
                text=f"{names.get(employee, 'Ta osoba')} ma w tym czasie inną zmianę: "
                f"{_when(slot.start_utc, slot.end_utc, location.timezone)}.",
                can_remove=True,
                slot_key=other,
            )
        )
    people = set(wanted.values())
    rows = [row for row in around.elsewhere if str(row.employee_id) in people]
    now = timezone.now()
    elsewhere: dict[tuple, Clash] = {}  # (period, slot, person): the published shift wins over its draft copy
    for row in sorted(rows, key=lambda r: r.shift.version.status != ScheduleVersion.Status.PUBLISHED):
        shift = row.shift
        for key, employee in wanted.items():
            slot = slots[key]
            overlaps = shift.start_at < slot.end_utc and slot.start_utc < shift.end_at
            if str(row.employee_id) != employee or not overlaps:
                continue
            draft = shift.version.status == ScheduleVersion.Status.DRAFT
            where = f"w {'szkicu grafiku' if draft else 'grafiku'} lokalu {shift.location.name}"
            reason = ""
            if manages is not None and str(shift.location_id) not in manages:
                reason = f"Nie prowadzisz lokalu {shift.location.name}, więc poproś jego kierownika o zmianę."
            elif not draft and shift.start_at <= now:
                reason = "Ta zmiana już się zaczęła, więc nie można jej zmienić."
            elsewhere.setdefault(
                (shift.version.period_id, shift.slot_key, employee),
                Clash(
                    employee=employee,
                    shift_id=str(shift.pk),
                    version_id=str(shift.version_id),
                    period_id=str(shift.version.period_id),
                    location_id=str(shift.location_id),
                    location_name=shift.location.name,
                    kind="draft" if draft else "published",
                    start=shift.start_at,
                    end=shift.end_at,
                    text=f"{names.get(employee, 'Ta osoba')} ma w tym czasie zmianę {where}: "
                    f"{_when(shift.start_at, shift.end_at, shift.location.timezone)}.",
                    can_remove=not reason,
                    reason=reason,
                ),
            )
    return [*result, *elsewhere.values()]


def _without_clashes(problem: Problem, clashes: list[Clash]) -> Problem:
    """The problem as if the person were taken off the other locations' clashing shifts."""
    gone = {(c.employee, c.start, c.end) for c in clashes if c.kind == "published"}
    if not gone:
        return problem
    kept = tuple(e for e in problem.external_shifts if (e.employee, e.start_utc, e.end_utc) not in gone)
    return replace(problem, external_shifts=kept)


def _forcing(problem: Problem, standing, by_key, schedule, before: ValidationReport, gained, new, location: str):
    """Slot keys whose `forced` mark overrules every problem in `new` (empty when that is not enough), and the scores
    then. First only the changed slots the problems are about (a place left empty too: nobody responsible is left at
    closing); if that is not enough, every slot that gets a person, and at last every changed slot."""
    if not new or not all(v.code in FORCEABLE for v in new):
        return frozenset(), None
    touched = {k for k, e in by_key.items() if any(k in v.slots or (not v.slots and v.employee == e) for v in new)}
    filled = {k for k, e in by_key.items() if e is not None}
    for keys in (touched, filled, set(by_key)):
        if not keys:
            continue
        trial = replace(problem, forced={**standing, **{k: by_key[k] for k in keys}})
        report = validate(trial, schedule)
        if not blocking(added_violations(before, report, gained)):
            return frozenset(keys), score(trial, report, location=location)
    return frozenset(), None


def _check(
    loaded: LoadedVersion,
    by_key: Mapping[str, str | None],
    before: ValidationReport | None = None,
    *,
    manages: set[str] | None = None,
    clashes: bool = False,
    around: _Around | None = None,
    hours_of: str | None = None,
) -> CheckResult:
    """The result of putting `by_key` (slot key -> employee id or None) into the schedule of `loaded`. With
    `clashes`, also the person's other shifts at the same time and what is left once they are taken off them.
    `hours_of`: the shift whose hours the manager writes by hand, so a short rest and a long day are named among the
    problems also when those rules are ordinary ones (`hours_to_ask_about`). They never stop a save."""
    problem = loaded.problem
    for key in by_key:  # a manual change moves the pin to the new person
        problem = without_pin(problem, key)
    before = before or validate(problem, loaded.schedule)
    after_schedule = {**loaded.schedule, **by_key}
    # An earlier override was about the person who held the slot; the new one needs the manager's word again.
    standing = {k: v for k, v in problem.forced.items() if by_key.get(k, v) == v}
    if standing != problem.forced:
        problem = replace(problem, forced=standing)
    after = validate(problem, after_schedule)
    gained = {k: e for k, e in by_key.items() if e is not None and loaded.schedule.get(k) != e}
    added = added_violations(before, after, gained)
    # An earlier override does not cover this change: what it would newly waive needs the manager's word too.
    new = blocking([*added, *new_waived_violations(before, after, gained)])
    warnings = [v.message for v in accepted(added)] + new_soft_violations(before, after)
    force = partial(_forcing, standing=standing, by_key=by_key, before=before, gained=gained)
    forced, after_forced = force(problem, schedule=after_schedule, new=new, location=loaded.location_id)

    asked = hours_to_ask_about(problem, before, after, hours_of)
    found = find_clashes(loaded, by_key, manages, around) if clashes else []
    asked_if_removed = asked
    problems_if_removed = [v.message for v in new]
    can_force_if_removed = bool(forced)
    if found:
        freed = _without_clashes(problem, found)
        moved = {**after_schedule, **{c.slot_key: None for c in found if c.kind == "here"}}
        removed = validate(freed, moved)
        left = blocking([*added_violations(before, removed, gained), *new_waived_violations(before, removed, gained)])
        problems_if_removed = [v.message for v in left]
        can_force_if_removed = bool(force(freed, schedule=moved, new=left, location=loaded.location_id)[0])
        # The change cannot be saved with both shifts, so what the manager reads counts only the one that stays.
        kept_on = accepted(added_violations(before, removed, gained))
        warnings = [v.message for v in kept_on] + new_soft_violations(before, removed)
        asked_if_removed = hours_to_ask_about(freed, before, removed, hours_of)
        can_force_if_removed = can_force_if_removed or (bool(asked_if_removed) and not left)
    return CheckResult(
        ok=not new and not asked,
        problems=[v.message for v in new] + asked,
        warnings=[text for text in warnings if text not in asked_if_removed][:5],
        before=score(problem, before, location=loaded.location_id),
        after=score(problem, after, location=loaded.location_id),
        can_force=bool(forced) or (bool(asked) and not new),
        forced=forced,
        after_forced=after_forced,
        clashes=found,
        problems_if_removed=problems_if_removed + asked_if_removed,
        can_force_if_removed=can_force_if_removed,
    )


def hours_to_ask_about(
    problem: Problem, before: ValidationReport, after: ValidationReport, slot: str | None
) -> list[str]:
    """What the manager is asked about before hours written by hand are saved, besides the hard problems: the person
    would rest too short or work too long that day, and those rules are switched on as ordinary ones. Nothing about
    shifts that have already started."""
    if slot is None:
        return []
    worse = worse_for_shift(before, after, slot)
    return list(dict.fromkeys(v.message for v in worse if not _is_fact(problem, v)))


def check_changes(
    loaded: LoadedVersion,
    changes: Mapping[str, str | None],
    manages: set[str] | None = None,
    before: ValidationReport | None = None,
) -> tuple[CheckResult, dict[str, str | None]]:
    """Validate the version with `changes` (shift id -> employee id or None) applied; nothing is saved.
    Also lists the clashing shifts and whether the change would be fine once the person is taken off them.
    `before`: what to compare with, when it is not `loaded` itself."""
    by_key = _resolve(loaded, changes)
    return _check(loaded, by_key, before, manages=manages, clashes=True), by_key


# How long the checks of one drag may take. A month of a location with 60 people and 300 requests needs ten seconds, and
# every drag asks again: two of them would keep both processes that serve the website busy, for every company.
DROPS_BUDGET_S = 1.5


def check_drops(loaded: LoadedVersion, shift_id: str, manages: set[str] | None = None) -> dict[str, CheckResult]:
    """What dropping the person of `shift_id` on every other shift would do (a swap, or a move onto an empty
    shift), by the id of the shift dropped on. One answer for the whole drag, so the screen has the result of
    each drop before the manager gets there. Shifts of the same person are left out; days that have passed are
    in, because a draft can correct them. One validator run per shift (about 5 ms each on a month of one
    location), none for a shift of a position the person does not have: that is never possible. The nearest days go
    first: what does not fit in `DROPS_BUDGET_S` is left out, and the screen checks such a shift when the manager
    gets there. Other shifts at the same time (`clashes`) are looked up only for drops that put someone on two shifts
    at once, here or in another location's draft or published schedule (read once). Nothing is saved."""
    until = monotonic() + DROPS_BUDGET_S
    around = _around(loaded)
    keys = {pk: key for key, pk in around.shift_ids.items()}
    if shift_id not in keys:
        raise HttpError(404, "Nie ma takiej zmiany w tym grafiku.")
    source = keys[shift_id]
    person = loaded.schedule.get(source)
    if person is None:
        return {}
    # Before the drop only pins differ between targets, and a pin never breaks the schedule it was read from,
    # so one "before" serves every target that is not pinned itself.
    pinned = loaded.problem.pinned
    before = validate(without_pin(loaded.problem, source), loaded.schedule)
    now = score(loaded.problem, before, location=loaded.location_id)
    slots = loaded.problem.slot_by_id
    busy: dict[str, list] = defaultdict(list)  # person -> (start, end, slot key here or None) of their shifts
    for key, employee in loaded.schedule.items():
        if employee and key in slots:
            busy[employee].append((slots[key].start_utc, slots[key].end_utc, key))
    for row in around.elsewhere:
        busy[str(row.employee_id)].append((row.shift.start_at, row.shift.end_at, None))

    def clashing(by_key) -> bool:
        return any(
            k not in by_key and start < slots[key].end_utc and slots[key].start_utc < end
            for key, employee in by_key.items()
            if employee
            for start, end, k in busy.get(employee, ())
        )

    results = {}
    day = slots[source].date
    targets = [(target_id, target) for target_id, target in keys.items() if target in slots]
    for target_id, target in sorted(targets, key=lambda t: abs(slots[t[1]].date - day)):
        other = loaded.schedule.get(target)
        if other == person:
            continue
        by_key = {target: person, source: other}
        wrong = [position_violation(loaded.problem, slots[k], e) for k, e in by_key.items() if e]
        if any(wrong):
            problems = [v.message for v in wrong if v]
            results[target_id] = CheckResult(False, problems, [], now, now, problems_if_removed=problems)
            continue
        if monotonic() > until:
            continue
        before_drop = None if target in pinned else before
        results[target_id] = _check(
            loaded, by_key, before_drop, manages=manages, clashes=clashing(by_key), around=around
        )
    return results


def apply_changes(
    version: ScheduleVersion,
    changes: Mapping[str, str | None],
    user,
    force: bool = False,
    today: date | None = None,
    *,
    remove_clashes: bool = False,
    manages: set[str] | None = None,
    before: ValidationReport | None = None,
) -> CheckResult:
    """Save a manual change of people. Refused (409) when the version is not editable, or when it adds a hard
    problem and the manager did not `force` it. `remove_clashes`: first take the person off their other shifts at
    the same time (the manager confirmed it), here and in other locations the manager runs. `before`: the report from
    before a change of the shift itself (its hours), which the caller has just saved."""
    today = today or timezone.localdate()
    with transaction.atomic():
        version = _locked(version)
        if not is_editable(version):
            raise HttpError(409, NOT_EDITABLE)
        loaded = load_version(version)
        result, by_key = check_changes(loaded, changes, manages, before)
        clashes = result.clashes if remove_clashes else []
        if clashes:
            blocked = next((c for c in clashes if not c.can_remove), None)
            if blocked is not None:
                raise HttpError(409, f"{blocked.text} {blocked.reason}")
            if result.problems_if_removed and not (force and result.can_force_if_removed):
                raise HttpError(409, "Tej zmiany nie można zapisać: " + " ".join(result.problems_if_removed))
            for clash in clashes:  # other locations first, so this schedule is checked against what is left
                if clash.kind == "draft":
                    other = ScheduleVersion.objects.for_company(version.company_id).filter(pk=clash.version_id).first()
                    if other is None:
                        continue  # deleted a moment ago, so there is nothing to take off
                    try:
                        apply_changes(other, {clash.shift_id: None}, user)
                    except HttpError as error:
                        raise HttpError(
                            409, f"W szkicu grafiku lokalu {clash.location_name}: {error.message}"
                        ) from error
                elif clash.kind == "published":
                    take_off_published(clash, user, moved_to=version.period.location)
            # Read again (other locations changed); the change now also empties the clashing slots here.
            by_key = {**by_key, **{c.slot_key: None for c in clashes if c.kind == "here"}}
            loaded = load_version(version)
            result = _check(loaded, by_key, before)
        forced = result.forced if force else frozenset()
        if not result.ok and not forced:
            raise HttpError(409, "Tej zmiany nie można zapisać: " + " ".join(result.problems))
        people = loaded.problem.employee_by_id
        rows = Assignment.objects.for_company(version.company_id).filter(
            shift__version=version, shift__slot_key__in=list(by_key)
        )
        for assignment in rows.select_related("shift"):
            employee_id = by_key[assignment.shift.slot_key]
            if str(assignment.employee_id or "") == str(employee_id or ""):
                continue
            assignment.employee_id = employee_id
            assignment.manual = True
            assignment.borrowed = employee_id is not None and not (
                employee_id in people and people[employee_id].works_in(str(assignment.shift.location_id))
            )
            assignment.forced = assignment.shift.slot_key in forced
            # A new person (or a hole) is not pinned until the manager pins it, as check_changes assumed. Two
            # kinds stay through arranging again by themselves: a person put there anyway (the generator would never
            # repeat it) and a correction of a shift that has passed or started (it records what really happened).
            started = assignment.shift.date < today or assignment.shift.start_at <= timezone.now()
            assignment.pinned = started or (assignment.forced and employee_id is not None)
            assignment.save(update_fields=["employee", "manual", "borrowed", "pinned", "forced"])
        save_scores(version, result.after_forced if forced and result.after_forced else result.after)
    return result


def take_off_published(clash: Clash, user, *, moved_to) -> None:
    """Take a person off a published shift of another location in place (the manager confirmed a clash): the slot
    becomes a hole there and in that period's newest draft, with a history row; the person and the other managers
    are told. Open offers of that shift end."""
    from apps.marketplace.services import ACTIVE, expire_offer, offer_query
    from apps.notifications.services import location_manager_ids, notify

    _locked(ScheduleVersion(pk=clash.version_id, company_id=moved_to.company_id, period_id=clash.period_id))
    row = (
        Assignment.objects.select_for_update(of=("self",))
        .select_related("shift__location", "shift__position", "shift__version", "employee__membership__user")
        .filter(shift_id=clash.shift_id)
        .first()
    )
    if row is None or str(row.employee_id) != clash.employee:
        return  # someone changed it or deleted that schedule meanwhile; nothing to take off
    shift, employee = row.shift, row.employee
    company_id = shift.company_id
    for offer in offer_query(company_id).filter(assignment=row, status__in=ACTIVE):
        expire_offer(offer)
    for assignment in [row, *_newest_draft_rows(shift, employee)]:
        assignment.employee = None
        assignment.manual = True
        assignment.borrowed = False
        assignment.pinned = False
        assignment.forced = False
        assignment.save(update_fields=["employee", "manual", "borrowed", "pinned", "forced"])
    AssignmentEvent.objects.create(
        company_id=company_id,
        location_id=shift.location_id,
        period_id=shift.version.period_id,
        slot_key=shift.slot_key,
        from_employee=employee,
        to_employee=None,
        reason=AssignmentEvent.Reason.MANUAL,
        by=user,
    )
    save_scores(shift.version, load_version(shift.version).scores)
    from apps.worktime.services import person_left_shift

    person_left_shift(row, employee.pk)
    tz = ZoneInfo(shift.location.timezone)
    begin, finish = shift.start_at.astimezone(tz), shift.end_at.astimezone(tz)
    payload = {
        "date": shift.date.isoformat(),
        "start_time": f"{begin:%H:%M}",
        "end_time": f"{finish:%H:%M}",
        "position_name": shift.position.name,
        "location_name": shift.location.name,
        "moved_to": moved_to.name,
        "employee_name": employee.membership.user.full_name or "Pracownik bez imienia",
        "location_id": str(shift.location_id),
        "period_id": str(shift.version.period_id),
    }
    notify(company_id, [employee.membership.user_id], "shift_removed", payload)
    others = set(location_manager_ids(shift.location)) - {getattr(user, "pk", None)}
    notify(company_id, others, "shift_emptied", payload)


def _newest_draft_rows(shift: Shift, employee) -> list[Assignment]:
    newest = latest_version(shift.version.period)
    if newest is None or newest.status != ScheduleVersion.Status.DRAFT or newest.pk == shift.version_id:
        return []
    return list(
        Assignment.objects.for_company(shift.company_id).filter(
            shift__version=newest, shift__slot_key=shift.slot_key, employee=employee
        )
    )


def set_pinned(version: ScheduleVersion, shift_id: str, pinned: bool) -> Assignment:
    """Pin a person to a slot, or keep an empty slot empty: arranging the schedule again keeps it as it is."""
    from apps.scheduling.generation import ACTIVE

    with transaction.atomic():
        # Serialize with request_generation before checking both the job and the draft.
        version = _locked(version)
        if version.period.generation_runs.filter(status__in=ACTIVE).exists():
            raise HttpError(409, "Trwa układanie grafiku. Przypnij zmianę po zakończeniu.")
        if not is_editable(version):
            raise HttpError(409, NOT_EDITABLE)
        assignment = (
            Assignment.objects.for_company(version.company_id)
            .filter(shift__version=version, shift_id=shift_id)
            .select_related("shift")
            .first()
        )
        if assignment is None:
            raise HttpError(404, "Nie ma takiej zmiany w tym grafiku.")
        assignment.pinned = pinned
        assignment.save(update_fields=["pinned"])
    return assignment


# ----------------------------------------------------------------------------------------------- hours by hand

CLOSED_DAY = "Lokal jest tego dnia zamknięty. Najpierw usuń ten dzień z dni zamknięcia."
OUTSIDE_PERIOD = "Ten dzień jest poza okresem tego grafiku."


def _refuse_hours_by_hand(version: ScheduleVersion, day: date, start: time, end: time) -> None:
    from apps.scheduling.generation import ACTIVE

    if not is_editable(version):
        raise HttpError(409, NOT_EDITABLE)
    if version.period.generation_runs.filter(status__in=ACTIVE).exists():  # its result would replace this draft
        raise HttpError(409, "Trwa układanie grafiku. Zmień godziny po zakończeniu.")
    if start == end:
        raise HttpError(400, "Początek i koniec są takie same. Popraw jedną z godzin.")
    if not version.period.start <= day <= version.period.end:
        raise HttpError(400, OUTSIDE_PERIOD)


def _refuse_closed_day(version: ScheduleVersion, day: date) -> None:
    closures = LocationClosure.objects.for_company(version.company_id)
    if closures.filter(location=version.period.location, date=day).exists():
        raise HttpError(409, CLOSED_DAY)


def _check_slot(loaded: LoadedVersion, slot: Slot, employee: str | None, manages: set[str] | None) -> CheckResult:
    """What the schedule is like with `slot` (a new shift, or the same one with other hours) held by `employee`.
    The person comes to it anew, so an earlier override of this shift needs the manager's word again (a place left
    empty all the same stays so)."""
    problem = without_pin(loaded.problem, slot.id)
    others = tuple(s for s in problem.slots if s.id != slot.id)
    forced = {key: person for key, person in problem.forced.items() if key != slot.id or employee is None}
    problem = replace(problem, slots=(*others, slot), forced=forced)
    if employee is not None and employee not in problem.employee_by_id:
        raise HttpError(404, PERSON_GONE)
    changed = replace(loaded, built=replace(loaded.built, problem=problem), schedule={**loaded.schedule, slot.id: None})
    return _check(changed, {slot.id: employee}, loaded.report, manages=manages, clashes=True, hours_of=slot.id)


def check_new_shift(
    version: ScheduleVersion,
    day: date,
    start: time,
    end: time,
    position: Position,
    employee: str | None,
    manages: set[str] | None = None,
) -> CheckResult:
    """What adding this shift would do (`add_shift`); nothing is saved."""
    _refuse_hours_by_hand(version, day, start, end)
    _refuse_closed_day(version, day)
    loaded = load_version(version)
    start_at, end_at = shift_bounds(day, start, end, loaded.problem.tz)
    key = slot_key(day, str(uuid4()), str(position.pk), 1)
    slot = Slot(key, loaded.location_id, day, "", str(position.pk), start_at, end_at)
    return _check_slot(loaded, slot, employee, manages)


def add_shift(
    version: ScheduleVersion,
    day: date,
    start: time,
    end: time,
    position: Position,
    employee: str | None,
    user,
    *,
    force: bool = False,
    remove_clashes: bool = False,
    manages: set[str] | None = None,
) -> Shift:
    """A shift outside the location's settings: any day of the period (also one that has passed), hours and position,
    with a person or empty. Its key has an id of its own where other shifts have their type, so it is a group of one
    place. With a person it is pinned: the manager wrote both down, so arranging again keeps both."""
    with transaction.atomic():
        version = _locked(version)
        _refuse_hours_by_hand(version, day, start, end)
        _refuse_closed_day(version, day)
        before = load_version(version).report
        location = version.period.location
        start_at, end_at = shift_bounds(day, start, end, ZoneInfo(location.timezone))
        shift = Shift.objects.create(
            company_id=version.company_id,
            version=version,
            location=location,
            date=day,
            position=position,
            start_at=start_at,
            end_at=end_at,
            slot_key=slot_key(day, str(uuid4()), str(position.pk), 1),
            own_hours=True,
        )
        Assignment.objects.create(company_id=version.company_id, shift=shift)
        _put_by_hand(version, shift, employee, user, before, force, remove_clashes, manages)
    return shift


def _put_by_hand(version, shift, employee, user, before, force, remove_clashes, manages) -> None:
    """The person on a shift whose hours the manager has just written (the shift is saved, its place still empty)."""
    if employee is None:
        save_scores(version, load_version(version).scores)
        return
    apply_changes(
        version,
        {str(shift.pk): employee},
        user,
        force,
        remove_clashes=remove_clashes,
        manages=manages,
        before=before,
    )
    Assignment.objects.for_company(version.company_id).filter(shift=shift).update(pinned=True)


def check_hours(
    version: ScheduleVersion, shift_id: str, start: time, end: time, manages: set[str] | None = None
) -> CheckResult:
    """What other hours of this shift would do (`change_hours`); nothing is saved."""
    shift = _shift_to_change(version, shift_id)
    _refuse_hours_by_hand(version, shift.date, start, end)
    loaded = load_version(version)
    start_at, end_at = shift_bounds(shift.date, start, end, loaded.problem.tz)
    slot = replace(loaded.problem.slot_by_id[shift.slot_key], start=start_at, end=end_at)
    return _check_slot(loaded, slot, loaded.schedule.get(shift.slot_key), manages)


def _shift_to_change(version: ScheduleVersion, shift_id: str) -> Shift:
    rows = Shift.objects.for_company(version.company_id).filter(version=version, pk=shift_id)
    shift = rows.select_related("assignment", "shift_type", "position").first()
    if shift is None:
        raise HttpError(404, "Nie ma takiej zmiany w tym grafiku.")
    return shift


def change_hours(
    version: ScheduleVersion,
    shift_id: str,
    start: time,
    end: time,
    user,
    *,
    force: bool = False,
    remove_clashes: bool = False,
    manages: set[str] | None = None,
) -> Shift:
    """Other hours of one place, for whoever has it. The settings stay as they are; the hours they give that day end
    the difference (`own_hours`). The person is pinned with their hours, except when the usual ones come back."""
    with transaction.atomic():
        version = _locked(version)
        shift = _shift_to_change(version, shift_id)
        _refuse_hours_by_hand(version, shift.date, start, end)
        before = load_version(version).report
        tz = ZoneInfo(version.period.location.timezone)
        shift.start_at, shift.end_at = shift_bounds(shift.date, start, end, tz)
        shift.own_hours = hours_by_hand(shift, shift.start_at, shift.end_at)
        shift.save(update_fields=["start_at", "end_at", "own_hours"])
        shift.version = version
        hours_by_manager(shift)
        assignment = shift.assignment
        employee, pinned = assignment.employee_id, assignment.pinned
        if employee is not None:
            assignment.employee, assignment.forced = None, False
            assignment.save(update_fields=["employee", "forced"])
        _put_by_hand(version, shift, str(employee) if employee else None, user, before, force, remove_clashes, manages)
        if not shift.own_hours:
            Assignment.objects.for_company(version.company_id).filter(shift=shift, forced=False).update(pinned=pinned)
    return shift


def hours_by_hand(shift: Shift, start_at: datetime, end_at: datetime) -> bool:
    """Whether these hours of the shift are the manager's own (`Shift.own_hours`), not the ones the location's
    settings give it that day."""
    if shift.shift_type is None:
        return True
    location = shift.version.period.location
    tz = ZoneInfo(location.timezone)
    usual = day_staffing.day_hours(
        location, shift.date, shift.shift_type, shift.position, used_set(shift.version, shift.date)
    )
    return None in usual or (start_at, end_at) != shift_bounds(shift.date, *usual, tz)


def problems_with_hours(assignment: Assignment, start_at: datetime, end_at: datetime) -> tuple[list[str], list[str]]:
    """The problems that other hours of a published shift would add to its schedule for the person who has it: the hard
    ones and the ones only worth a question (`hours_to_ask_about`). The manager may overrule them all; two shifts at
    once are refused before (`worktime.services`)."""
    loaded, key = load_version(assignment.shift.version), assignment.shift.slot_key
    person, tz = str(assignment.employee_id), loaded.problem.tz
    slot = replace(loaded.problem.slot_by_id[key], start=start_at.astimezone(tz), end=end_at.astimezone(tz))
    slots = tuple(slot if s.id == key else s for s in loaded.problem.slots)
    # As in a draft: an earlier override was about the hours before.
    forced = {k: v for k, v in loaded.problem.forced.items() if k != key}
    problem = replace(without_pin(loaded.problem, key), slots=slots, forced=forced)
    after, gained = validate(problem, loaded.schedule), {key: person}
    new = [*added_violations(loaded.report, after, gained), *new_waived_violations(loaded.report, after, gained)]
    hard = list(dict.fromkeys(v.message for v in blocking(new) if not _is_fact(problem, v)))
    return hard, hours_to_ask_about(problem, loaded.report, after, key)


# ----------------------------------------------------------------------------------------------- places on a shift

DAY_PASSED = "Ten dzień już minął, więc jego obsady nie można zmienić."


def used_set(version: ScheduleVersion, day: date) -> int:
    """The set of shifts of the location's settings that this day of the schedule follows (docs/plan.md section 83)."""
    location = version.period.location
    sets = day_staffing.weekly_sets(version.company_id, location.pk)[day.weekday()]
    if len(sets) == 1 or day_staffing.has_exceptions(location, day):
        return MAIN_SET
    shifts = Shift.objects.for_company(version.company_id).filter(version=version, date=day)
    return day_staffing.closest_set(sets, saved_places(shifts, ZoneInfo(location.timezone)))


def _seats(version: ScheduleVersion, prefix: str) -> list[Shift]:
    """The places of one shift and position on one day, in the order of their place numbers."""
    rows = Shift.objects.for_company(version.company_id).filter(version=version, slot_key__startswith=prefix)
    return sorted(rows.select_related("assignment"), key=lambda s: int(s.slot_key.rsplit("/", 1)[1]))


def _mark_experienced(version, location, day, shift_type, position, seats: list[Shift]) -> None:
    """The first N places of the day need an experienced person, N = the date's staffing (as arranging numbers them)."""
    need = day_staffing.day_experienced(location, day, shift_type, position)
    for number, seat in enumerate(seats, start=1):
        wanted = number <= need
        if seat.needs_experienced != wanted:
            seat.needs_experienced = wanted
            seat.save(update_fields=["needs_experienced"])


def add_seat(version: ScheduleVersion, day: date, shift_type: ShiftType, position: Position) -> Shift:
    """One more place (empty) on this shift and position that day, in the draft and in the date's staffing."""
    with transaction.atomic():
        version = _locked(version)
        if not is_editable(version):
            raise HttpError(409, NOT_EDITABLE)
        period, location = version.period, version.period.location
        if not period.start <= day <= period.end:
            raise HttpError(400, OUTSIDE_PERIOD)
        if day < timezone.localdate():
            raise HttpError(409, DAY_PASSED)
        _refuse_closed_day(version, day)
        day_staffing.fix_day_set(location, day, used_set(version, day))
        seats = _seats(version, slot_key(day, str(shift_type.pk), str(position.pk), 0)[:-1])
        usual = next((seat for seat in seats if not seat.own_hours), None)  # hours written by hand are one person's
        if usual is not None:
            start_at, end_at = usual.start_at, usual.end_at
        else:
            start, end = day_staffing.day_hours(location, day, shift_type, position)
            if start is None or end is None:
                raise HttpError(
                    409,
                    f"Zmiana „{shift_type.name}” ma dowolne godziny. Ustaw je na ten dzień w ustawieniach lokalu, "
                    "w kalendarzu obsady.",
                )
            start_at, end_at = shift_bounds(day, start, end, ZoneInfo(location.timezone))
        place = int(seats[-1].slot_key.rsplit("/", 1)[1]) + 1 if seats else 1
        shift = Shift.objects.create(
            company_id=version.company_id,
            version=version,
            location=location,
            date=day,
            shift_type=shift_type,
            position=position,
            start_at=start_at,
            end_at=end_at,
            slot_key=slot_key(day, str(shift_type.pk), str(position.pk), place),
        )
        Assignment.objects.create(company_id=version.company_id, shift=shift)
        day_staffing.set_day_count(location, day, shift_type, position, len(seats) + 1)
        _mark_experienced(version, location, day, shift_type, position, [*seats, shift])
        save_scores(version, load_version(version).scores)
    return shift


def remove_seat(version: ScheduleVersion, shift_id: str) -> None:
    """One place fewer on this shift that day; whoever had this place loses it. The other places keep their people
    and hours, and their numbers stay 1…n, as arranging the schedule again would number them. A shift outside the
    settings just goes, also on a day that has passed (no staffing says it was needed). Refused (409) when the
    schedule would break a hard rule it kept before (e.g. a beginner left without an experienced person)."""
    with transaction.atomic():
        version = _locked(version)
        if not is_editable(version):
            raise HttpError(409, NOT_EDITABLE)
        shift = Shift.objects.for_company(version.company_id).filter(version=version, pk=shift_id).first()
        if shift is None:
            raise HttpError(404, "Nie ma takiej zmiany w tym grafiku.")
        outside_settings = shift.own_hours and shift.shift_type_id is None
        if shift.date < timezone.localdate() and not outside_settings:
            raise HttpError(409, DAY_PASSED)
        before = load_version(version).report
        if shift.shift_type_id is not None:
            day_staffing.fix_day_set(version.period.location, shift.date, used_set(version, shift.date))
        seats = _seats(version, shift.slot_key.rsplit("/", 1)[0] + "/")
        last = seats[-1]
        if last.pk != shift.pk:
            place = next(s for s in seats if s.pk == shift.pk)
            for name in ("start_at", "end_at", "own_hours"):
                setattr(place, name, getattr(last, name))
            place.save(update_fields=["start_at", "end_at", "own_hours"])
            kept, removed = last.assignment, place.assignment
            for name in ("employee_id", "pinned", "manual", "borrowed", "forced"):
                setattr(removed, name, getattr(kept, name))
            removed.save(update_fields=["employee", "pinned", "manual", "borrowed", "forced"])
        last.delete()
        if shift.shift_type is not None:  # a deleted shift type has no staffing to change
            day_staffing.set_day_count(
                version.period.location, shift.date, shift.shift_type, shift.position, len(seats) - 1
            )
            _mark_experienced(
                version, version.period.location, shift.date, shift.shift_type, shift.position, seats[:-1]
            )
        loaded = load_version(version)
        problems = [v.message for v in blocking(added_violations(before, loaded.report, {}))]
        if problems:  # like any manual change; raising here undoes the removal
            raise HttpError(409, "Tego miejsca nie można usunąć: " + " ".join(problems))
        save_scores(version, loaded.scores)


# ----------------------------------------------------------------------------------------------- drafts, publishing


def lock_period(version: ScheduleVersion) -> None:
    """Lock the company row, then the period. Generation also locks the company first, so publishing while a
    schedule is being queued waits instead of deadlocking (same lock order everywhere). `no_key`: rows that only
    point at the company or the period (the shifts of a new version, a volunteer) are saved without waiting for it."""
    from apps.tenancy.models import Company

    Company.objects.select_for_update(no_key=True).filter(pk=version.company_id).first()
    SchedulePeriod.objects.select_for_update(no_key=True).filter(pk=version.period_id).first()


def _locked(version: ScheduleVersion) -> ScheduleVersion:
    """The version as it is once nobody else is changing this schedule: an edit, a pin, publishing, deleting and
    the result of arranging wait for each other. 404 when someone has just deleted it."""
    lock_period(version)
    fresh = ScheduleVersion.objects.select_related("period__location").filter(pk=version.pk).first()
    if fresh is None:
        raise HttpError(404, "Tej wersji grafiku już nie ma.")
    return fresh


def start_draft(version: ScheduleVersion, user) -> ScheduleVersion:
    """A new draft copy of the published schedule to correct (the newest draft itself when there already is one).
    `version` may come from a screen opened before someone else published: the copy is of the newest one, so the
    people from before that publication do not come back."""
    with transaction.atomic():
        period = _locked(version).period
        newest = latest_version(period)
        if newest.status == ScheduleVersion.Status.DRAFT:
            return newest
        if period.status == SchedulePeriod.Status.COLLECTING:  # the started shifts left by "Usuń grafik"
            period.status = SchedulePeriod.Status.DRAFT
            period.save(update_fields=["status"])
        return _copy_version(newest, newest.number + 1, user)


def restore_version(version: ScheduleVersion, user) -> ScheduleVersion:
    """ "Wróć do tej wersji": an older draft comes back as a new draft (the next number), with its people, pins and
    manual changes; the current draft becomes history, so every attempt stays on the list. Only drafts made after the
    last publication: the days of a published schedule that have passed really happened."""
    with transaction.atomic():
        version = _locked(version)
        reason = restore_refusal(version)
        if reason:
            raise HttpError(409, reason)
        newest = latest_version(version.period)
        copy = _copy_version(version, newest.number + 1, user, restored=True)
        supersede_older_drafts(version.period, copy)
        save_scores(copy, load_version(copy).scores)  # the rules may have changed since
    return copy


def restore_refusal(version: ScheduleVersion) -> str:
    """Why the manager cannot go back to `version` ("" when they can)."""
    period = version.period
    if version.published_at is not None:
        return "Do opublikowanej wersji nie wracasz. Popraw obecny grafik albo ułóż go od nowa."
    newest = latest_version(period)
    if newest is None or newest.pk == version.pk:
        return "To już jest obecna wersja."
    published = (
        ScheduleVersion.objects.for_company(period.company_id)
        .filter(period=period, published_at__isnull=False)
        .aggregate(n=Max("number"))["n"]
    )
    if published is not None and version.number < published:
        return "Ta wersja powstała przed publikacją, więc nie da się do niej wrócić."
    if period.generation_runs.filter(status__in=(GenerationRun.Status.QUEUED, GenerationRun.Status.RUNNING)).exists():
        return ARRANGING
    return ""


def moved_hours(version: ScheduleVersion) -> dict[str, list[str]]:
    """The part of a version's `scores` that says which hours the generator moved, to keep when they are rewritten."""
    moved = (version.scores or {}).get(MOVED)
    return {MOVED: moved} if moved else {}


def hours_by_manager(shift: Shift) -> None:
    """The manager gave this shift its hours, so they are no longer the ones "Ułóż z widełkami" moved."""
    version = shift.version
    if shift.slot_key in (version.scores or {}).get(MOVED, []):
        version.scores = {**version.scores, MOVED: [key for key in version.scores[MOVED] if key != shift.slot_key]}
        version.save(update_fields=["scores"])


def _copy_version(version: ScheduleVersion, number: int, user, *, restored: bool = False) -> ScheduleVersion:
    """A new version `number` of the same period with the same shifts and assignments (caller holds the lock)."""
    copy = ScheduleVersion.objects.create(
        company_id=version.company_id,
        period=version.period,
        number=number,
        created_by=user,
        scores=version.scores,
        is_complete=version.is_complete,
        restored_from=version.number if restored else None,
    )
    shifts = list(Shift.objects.for_company(version.company_id).filter(version=version).select_related("assignment"))
    new_shifts = Shift.objects.bulk_create(
        Shift(
            company_id=s.company_id,
            version=copy,
            location_id=s.location_id,
            date=s.date,
            shift_type_id=s.shift_type_id,
            position_id=s.position_id,
            start_at=s.start_at,
            end_at=s.end_at,
            slot_key=s.slot_key,
            needs_experienced=s.needs_experienced,
            own_hours=s.own_hours,
        )
        for s in shifts
    )
    old = {s.slot_key: s.assignment for s in shifts}
    Assignment.objects.bulk_create(
        Assignment(
            company_id=s.company_id,
            shift=s,
            employee_id=old[s.slot_key].employee_id,
            pinned=old[s.slot_key].pinned,
            borrowed=old[s.slot_key].borrowed,
            manual=old[s.slot_key].manual,
            forced=old[s.slot_key].forced,
        )
        for s in new_shifts
    )
    return copy


def supersede_older_drafts(period: SchedulePeriod, newer_than: ScheduleVersion) -> None:
    ScheduleVersion.objects.for_company(period.company_id).filter(
        period=period, status=ScheduleVersion.Status.DRAFT, number__lt=newer_than.number
    ).update(status=ScheduleVersion.Status.SUPERSEDED)


PUBLISHED_MEANWHILE = "Ten grafik został w tym czasie opublikowany. Odśwież stronę i zdecyduj, czy go usunąć."
UNPUBLISHED_MEANWHILE = "Ta wersja nie jest już opublikowana, bo ktoś w tym czasie zmienił grafik. Odśwież stronę."
ALL_STARTED = (
    "Wszystkie zmiany z tego grafiku już się zaczęły i liczą się z nich godziny, więc nie ma czego usunąć. "
    "Kto naprawdę pracował, poprawisz przyciskiem „Popraw grafik”."
)


def delete_version(version: ScheduleVersion, user, *, published: bool = False, via: str = "screen") -> Deletion:
    """The bin in "Grafik": only the version the manager is looking at goes. For a day it can be restored
    (`apps/deletions/schedules.py`, docs/plan.md, section 87); the result is the entry of the list "Usunięte".

    - The newest draft ("Usuń szkic"): the version before it is current again (`_settle`).
    - An older version from the history just disappears.
    - The published schedule ("Usuń grafik"): `_withdraw`. `published` says that the manager saw it as published and
      confirmed that; a screen opened before somebody published it must not delete what people already see.

    `via`: on a screen, or by the assistant's plan that the person approved."""
    from apps.deletions.schedules import Taking

    with transaction.atomic():
        version = _locked(version)
        period = version.period
        is_published = version.status == ScheduleVersion.Status.PUBLISHED
        if is_published != published:
            raise HttpError(409, PUBLISHED_MEANWHILE if is_published else UNPUBLISHED_MEANWHILE)
        now = timezone.now()
        if not is_published and latest_version(period).pk != version.pk:
            taking = Taking(version, user, via, "version", now)
            version.delete()
            return taking.done()
        arranging = (GenerationRun.Status.QUEUED, GenerationRun.Status.RUNNING)
        if period.generation_runs.filter(status__in=arranging).exists():
            raise HttpError(409, ARRANGING)
        if is_published:
            if what_goes(version, now) == "nothing":
                raise HttpError(409, ALL_STARTED)
            taking = Taking(version, user, via, "published", now)
            taking.events = _withdraw(version, user, now)
        else:
            taking = Taking(version, user, via, "draft", now)
            version.delete()
        _settle(period)
        return taking.done()


def what_goes(version: ScheduleVersion, now: datetime | None = None) -> Literal["everything", "not_started", "nothing"]:
    """What the bin takes from this version. In a published one the shifts that have started stay when somebody worked
    any of them; when all have started there is nothing to take."""
    if version.status != ScheduleVersion.Status.PUBLISHED:
        return "everything"
    now = now or timezone.now()
    shifts = Shift.objects.for_company(version.company_id).filter(version=version)
    if not shifts.filter(start_at__lte=now, assignment__employee__isnull=False).exists():
        return "everything"
    return "not_started" if shifts.filter(start_at__gt=now).exists() else "nothing"


def _settle(period: SchedulePeriod) -> None:
    """What is current once a version is gone. An earlier version becomes the editable draft (one published long ago
    too: nobody sees it any more). With no draft and no published schedule the period collects availability again,
    as before the first arranging."""
    newest = latest_version(period)
    if newest is not None and newest.status == ScheduleVersion.Status.SUPERSEDED:
        newest.status = ScheduleVersion.Status.DRAFT
        newest.published_at = None
        newest.save(update_fields=["status", "published_at"])
    if period.status == SchedulePeriod.Status.PUBLISHED:
        return  # only a draft of its correction went
    drafted = newest is not None and newest.status == ScheduleVersion.Status.DRAFT
    period.status = SchedulePeriod.Status.DRAFT if drafted else SchedulePeriod.Status.COLLECTING
    period.save(update_fields=["status"])


def _withdraw(version: ScheduleVersion, user, now: datetime) -> list[AssignmentEvent]:
    """Take a published schedule back (the caller holds the locks and settles the period). Shifts that have started are
    facts, so when somebody worked any, the version stays published with those only: hours and pay count from them and
    arranging again keeps them. The period is not published any more, so nothing calls its other days free. Offers and
    other hours of the shifts that go end with them, and everyone who saw the schedule is told. Returns what it wrote
    into the history of the places."""
    from apps.assistant.agreements import reopen
    from apps.marketplace.models import ShiftClaim
    from apps.notifications.services import notify
    from apps.worktime.services import shifts_deleted

    period = version.period
    worked = what_goes(version, now) == "not_started"
    going = Shift.objects.for_company(version.company_id).filter(version=version)
    if worked:
        going = going.filter(start_at__gt=now)
    rows = list(
        Assignment.objects.for_company(version.company_id)
        .filter(shift__in=going, employee__isnull=False)
        .select_related("shift")
    )
    readers = _readers(version) | set(
        ShiftClaim.objects.for_company(version.company_id)
        .filter(offer__assignment__shift__in=going, status=ShiftClaim.Status.PENDING)
        .values_list("employee__membership__user_id", flat=True)
    )
    shifts_deleted(version.company_id, period.pk, [row.shift.slot_key for row in rows])
    events = AssignmentEvent.objects.bulk_create(
        AssignmentEvent(
            company_id=version.company_id,
            location_id=row.shift.location_id,
            period_id=period.pk,
            slot_key=row.shift.slot_key,
            from_employee_id=row.employee_id,
            to_employee_id=None,
            reason=AssignmentEvent.Reason.MANUAL,
            by=user,
        )
        for row in rows
    )
    if worked:
        going.delete()
        save_scores(version, load_version(version).scores)
    else:
        version.delete()
    period.status = SchedulePeriod.Status.COLLECTING
    reopen(period)
    notify(version.company_id, readers, "schedule_deleted", {**_period_payload(period), "started_stay": worked})
    return events


@dataclass(frozen=True)
class Publication:
    """What publishing did, for the sentence right after it ("Opublikowane. 23 osoby widzą już swoje zmiany.").
    The numbers come from the same people the notification goes to (`_with_shift`, `_readers`)."""

    version: ScheduleVersion
    # It replaced a schedule people already had, so they got "Grafik poprawiony".
    correction: bool
    # Names of the people whose shifts are different now; only in a correction (`changed_people`).
    changed_people: list[str]
    # How many people with a shift in it can open it in "Mój grafik" now.
    seen_by: int
    # How many people got the notification: also the location's people without a shift.
    notified: int
    # Names of the people with a shift who have not accepted the invitation: they see nothing and were not told.
    not_joined: list[str]


def publish(version: ScheduleVersion, user, *, notify: bool = True) -> ScheduleVersion:
    """`publish_version`, for whoever only needs the version."""
    return publish_version(version, user, notify=notify).version


def publish_version(version: ScheduleVersion, user, *, notify: bool = True) -> Publication:
    """Make the draft the published schedule of its period. Holes are allowed (the screen warns); hard problems
    are not, unless the published schedule has them already (`stops_publishing`). The previous published version and
    older drafts become history."""
    with transaction.atomic():
        version = _locked(version)
        if not is_editable(version):
            raise HttpError(409, "Opublikować można tylko najnowszy szkic grafiku.")
        loaded = load_version(version)
        problems = stops_publishing(loaded)
        if problems:
            reasons = " ".join(v.message for v in problems[:5])
            raise HttpError(409, "Grafiku nie można opublikować, bo łamie reguły: " + reasons)
        period = version.period
        previous = published_version(version)
        # Not a correction either when "Usuń grafik" left only the started shifts of the previous one.
        correction = period.status == SchedulePeriod.Status.PUBLISHED
        changed = changed_people(loaded)
        _record_history(version, previous, user)
        ScheduleVersion.objects.for_company(version.company_id).filter(
            period=period, status=ScheduleVersion.Status.PUBLISHED
        ).update(status=ScheduleVersion.Status.SUPERSEDED)
        supersede_older_drafts(period, version)
        version.status = ScheduleVersion.Status.PUBLISHED
        version.published_at = timezone.now()
        save_scores(version, loaded.scores)
        version.save(update_fields=["status", "published_at"])
        from apps.assistant.agreements import consume

        consume(version.period, version.published_at)
        period.status = SchedulePeriod.Status.PUBLISHED
        period.save(update_fields=["status"])
        from apps.history.services import record

        record(
            "schedule_published",
            company_id=version.company_id,
            user=user,
            location=period.location,
            facts={"start": period.start.isoformat(), "end": period.end.isoformat(), "correction": correction},
        )
        from apps.marketplace.services import refresh_after_publish

        refresh_after_publish(version, previous)
        from apps.worktime.services import refresh_after_publish as refresh_hours

        refresh_hours(version)
        correction = correction and previous is not None
        notified = _notify_published(version, first=not correction) if notify else 0
        return Publication(
            version=version,
            correction=correction,
            changed_people=changed,
            seen_by=_seen_by(version),
            notified=notified,
            not_joined=not_joined(version),
        )


def _record_history(version: ScheduleVersion, previous: ScheduleVersion | None, user) -> None:
    before: dict[str, str | None] = {}
    if previous is not None:
        before = {
            key: str(employee) if employee else None
            for key, employee in Assignment.objects.for_company(version.company_id)
            .filter(shift__version=previous)
            .values_list("shift__slot_key", "employee")
        }
    events = []
    rows = list(
        Assignment.objects.for_company(version.company_id).filter(shift__version=version).select_related("shift")
    )
    for assignment in rows:
        key = assignment.shift.slot_key
        now = str(assignment.employee_id) if assignment.employee_id else None
        was = before.get(key)
        if now == was or (now is None and key not in before):
            continue
        events.append(
            AssignmentEvent(
                company_id=version.company_id,
                location_id=assignment.shift.location_id,
                period_id=version.period_id,
                slot_key=key,
                from_employee_id=was,
                to_employee_id=now,
                reason=AssignmentEvent.Reason.MANUAL if assignment.manual else AssignmentEvent.Reason.GENERATED,
                by=user,
            )
        )
    kept = {assignment.shift.slot_key for assignment in rows}
    for key, was in before.items():  # a place that is gone (removed by hand, or the staffing got smaller)
        if was is not None and key not in kept:
            events.append(
                AssignmentEvent(
                    company_id=version.company_id,
                    location_id=version.period.location_id,
                    period_id=version.period_id,
                    slot_key=key,
                    from_employee_id=was,
                    to_employee_id=None,
                    reason=AssignmentEvent.Reason.MANUAL,
                    by=user,
                )
            )
    AssignmentEvent.objects.bulk_create(events)


def changed_people(loaded: LoadedVersion) -> list[str]:
    """Names of the people whose shifts in this draft differ from the published schedule of the same period (another
    person, or other hours), so the manager knows whom to tell before publishing a correction. Empty when nothing is
    published yet."""
    version = loaded.version
    if version.status != ScheduleVersion.Status.DRAFT or version.period.status != SchedulePeriod.Status.PUBLISHED:
        return []
    published = published_version(version)
    if published is None:
        return []
    before = {
        key: (str(employee) if employee else None, start, end)
        for key, employee, start, end in Assignment.objects.for_company(version.company_id)
        .filter(shift__version=published)
        .values_list("shift__slot_key", "employee", "shift__start_at", "shift__end_at")
    }
    after = {slot.id: (loaded.schedule.get(slot.id), slot.start_utc, slot.end_utc) for slot in loaded.problem.slots}
    affected: set[str] = set()
    for key in before.keys() | after.keys():  # also places that are gone from the draft
        now, was = after.get(key), before.get(key)
        if now != was:
            affected.update(e for e, *_ in (now or (None,), was or (None,)) if e)
    return _names(EmployeeProfile.objects.for_company(version.company_id).filter(pk__in=affected))


def _names(profiles) -> list[str]:
    """Full names by surname, as on every list of people."""
    users = [profile.membership.user for profile in profiles.select_related("membership__user")]
    return [user.full_name or "Pracownik bez imienia" for user in sorted(users, key=by_surname)]


def _with_shift(version: ScheduleVersion):
    """People with at least one shift in this version."""
    in_schedule = Assignment.objects.for_company(version.company_id).filter(
        shift__version=version, employee__isnull=False
    )
    return EmployeeProfile.objects.for_company(version.company_id).filter(pk__in=in_schedule.values("employee"))


def _readers(version: ScheduleVersion) -> set:
    """Users who see this published schedule in "Mój grafik": whoever has a shift in it and the location's people."""
    profiles = _with_shift(version) | EmployeeProfile.objects.for_company(version.company_id).filter(
        works_in_q(version.period.location), is_active=True
    )
    return set(profiles.values_list("membership__user_id", flat=True))


def _seen_by(version: ScheduleVersion) -> int:
    """People with a shift here who can open "Mój grafik": not somebody who has not accepted the invitation yet, a
    deleted account or an employee taken off the company, whose past shifts stay (`tenancy.context.has_access`)."""
    removed = {"membership__role": Role.EMPLOYEE, "removed_at__isnull": False}
    return _with_shift(version).filter(membership__user__is_active=True).exclude(**removed).count()


def not_joined(version: ScheduleVersion) -> list[str]:
    """Names of the people with a shift here who have not accepted the invitation: `notify` skips them too."""
    return _names(_with_shift(version).exclude(membership__user__invited_phone=""))


def _period_payload(period: SchedulePeriod) -> dict:
    return {
        "period_id": str(period.pk),
        "location_name": period.location.name,
        "start": period.start.isoformat(),
        "end": period.end.isoformat(),
    }


def notify_restored(version: ScheduleVersion) -> None:
    """The deleted published schedule is back (docs/plan.md, section 87): whoever was told it was deleted is told."""
    from apps.marketplace.models import ShiftClaim
    from apps.notifications.services import notify

    volunteers = ShiftClaim.objects.for_company(version.company_id).filter(
        offer__assignment__shift__version=version, status=ShiftClaim.Status.PENDING
    )
    readers = _readers(version) | set(volunteers.values_list("employee__membership__user_id", flat=True))
    notify(version.company_id, readers, "schedule_restored", _period_payload(version.period))


def _notify_published(version: ScheduleVersion, *, first: bool) -> int:
    from apps.notifications.services import notify

    payload = {**_period_payload(version.period), "changed": not first}
    return notify(version.company_id, _readers(version), "schedule_published", payload)


def manual_changes(version: ScheduleVersion | None) -> int:
    """Manual changes that arranging the schedule again would drop (not pinned)."""
    return manual_changes_in([version.pk]).get(version.pk, 0) if version is not None else 0


def manual_changes_in(version_ids: Sequence) -> dict:
    """version id -> its `manual_changes`, for those that have any (one query for a whole list of periods)."""
    rows = Assignment.objects.filter(shift__version__in=version_ids, manual=True, pinned=False)
    return Counter(rows.values_list("shift__version_id", flat=True))


__all__ = [
    "CheckResult",
    "LoadedVersion",
    "accepted",
    "add_seat",
    "add_shift",
    "apply_changes",
    "blocking",
    "change_hours",
    "check_changes",
    "check_drops",
    "check_hours",
    "check_new_shift",
    "delete_version",
    "is_editable",
    "latest_version",
    "load_version",
    "manual_changes",
    "manual_changes_in",
    "not_joined",
    "problems_with_hours",
    "publish",
    "publish_version",
    "published_version",
    "remove_seat",
    "set_pinned",
    "start_draft",
    "stops_publishing",
    "to_fix",
    "what_goes",
]
