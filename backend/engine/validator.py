"""Independent schedule validator: hard rules, unfilled slots and how much each soft rule or request is broken.

Deliberately separate from the solver (stage 5): it shares only the `Problem` description, so a bug in the CP-SAT
model cannot hide itself. The solver's result is saved only if `validate(...).ok`; the same function answers the
"check my manual edit" endpoint (stage 8).

Every `Violation.message` is a Polish sentence for the manager.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from types import MappingProxyType
from typing import NamedTuple

from engine.problem import (
    BEGINNER,
    EXPERIENCED,
    AvailabilityState,
    Employee,
    Problem,
    Request,
    RequestLevel,
    RequestType,
    RuleConfig,
    Schedule,
    Slot,
    local_datetime,
)

# A "no exceptions" target_hours rule allows this relative deviation from the target.
TARGET_HOURS_HARD_TOLERANCE = 0.10
# hours_target with preferred days ("najlepiej pod koniec tygodnia"): the share of the request's degree that hours
# on other days take; the rest is how far the hours are from the target. Getting the hours matters more.
PREFERRED_DAYS_SHARE = 0.2

_EPS = 1e-9


def _slot_minutes(slot: Slot) -> int:
    """Whole minutes of a shift, as the solver counts hours (so both score an hours target the same)."""
    return round((slot.end_utc - slot.start_utc).total_seconds() / 60)


class Code(StrEnum):
    UNKNOWN_SLOT = "unknown_slot"
    UNKNOWN_EMPLOYEE = "unknown_employee"
    POSITION = "position"
    CANNOT = "cannot"
    ONE_SHIFT = "one_shift"  # the person marked "albo": at most one shift that day
    OVERLAP = "overlap"
    EXPERIENCE = "experience"  # the staffing asks for experienced people and less experienced ones took their places
    PINNED = "pinned"
    FROZEN = "frozen"
    RULE = "rule"  # a catalog rule; see Violation.rule_code


# What the manager may overrule by putting a person on a slot anyway (`Problem.forced`). Pins stay hard: a pin is the
# manager's own earlier decision. So do two shifts at the same time: nobody can work both, so it is a mistake.
FORCEABLE = frozenset({Code.CANNOT, Code.ONE_SHIFT, Code.EXPERIENCE, Code.RULE})
# What a saved schedule may break: the same, and the position. The schedule editor does not offer to overrule it (it is
# fixed in "Pracownicy"), but a change of the published schedule may have, and a person who worked a shift that has
# passed may have left or changed position since.
WAIVABLE = FORCEABLE | {Code.POSITION}
# Rules that count the shifts of a week: one still to come in the running week would make the problem worse.
_WEEKLY_RULES = frozenset({"same_shift_type_in_week", "max_shifts_per_week"})
# one_shift_a_day: a shift this soon after one that started the day before (a night) is the same as two in one day.
STRAIGHT_AFTER = timedelta(hours=4)


@dataclass(frozen=True)
class Violation:
    code: Code
    message: str
    employee: str | None = None
    slots: tuple[str, ...] = ()
    rule_code: str | None = None
    location: str | None = None
    # How far over the limit (hours, days, people). The message has the numbers, so every change makes it another one;
    # this tells whether the same problem got bigger or smaller (`engine.explain.added_violations`).
    excess: float = 0.0
    # A problem about a person as a whole (hours, days in a row) has no `slots`; these are the shifts it adds up.
    counted: tuple[str, ...] = ()


@dataclass(frozen=True)
class RuleMeasure:
    """How much one configured rule is broken: `degree` 0 (kept) … 1 (broken everywhere it could be)."""

    location: str
    code: str
    rank: int
    hard: bool
    instances: int  # how many places the rule could be broken in (0 = nothing to measure)
    degree: float
    violations: tuple[Violation, ...]


class RequestKind(StrEnum):
    TEXT = "text"  # a text request
    PREFER = "prefer"  # all "chętnie" days of one employee


@dataclass(frozen=True)
class RequestMeasure:
    location: str  # the employee's home location
    employee: str
    kind: RequestKind
    weight: float
    degree: float
    request_id: str | None = None
    date: date | None = None
    by_manager: bool = False  # a manager's instruction: scored with the manager's rules


@dataclass(frozen=True)
class ShiftsAgainst:
    """The shifts of an unmet request, to lead the manager to them (`shifts_against`)."""

    slots: tuple[str, ...] = ()
    # The shifts only add up to it (hours, days off in a week): none of them is wrong by itself.
    together: bool = False


@dataclass(frozen=True)
class ValidationReport:
    hard: tuple[Violation, ...]
    holes: tuple[str, ...]  # unfilled slot ids
    rules: tuple[RuleMeasure, ...]
    requests: tuple[RequestMeasure, ...]
    stability_changes: tuple[str, ...]  # slot ids whose person differs from the published schedule
    hours: Mapping[str, float] = field(default_factory=dict)  # employee id -> hours in this schedule
    # Text requests the schedule cannot keep or break (type "other", missing details): left to the manager.
    unscored_requests: tuple[str, ...] = ()
    # Hard problems the manager overruled on purpose (`Problem.forced`): shown as warnings, never blocking. Also the
    # ones only about shifts that have passed (`is_past`).
    waived: tuple[Violation, ...] = ()

    @property
    def ok(self) -> bool:
        """No hard rule is broken (unfilled slots are allowed; they are reported in `holes`)."""
        return not self.hard


# Requests that judge every shift by itself (`_Checker._judged`): the degree is the share of shifts not as asked.
_EACH_SHIFT = frozenset(
    {
        RequestType.AVOID_PERSON,
        RequestType.PREFER_PERSON,
        RequestType.SHIFT_TYPE,
        RequestType.POSITION,
        RequestType.LOCATION,
        RequestType.TIME_OF_DAY,
        RequestType.SHIFT_LENGTH,
        RequestType.NOT_ALONE,
    }
)


class _Interval(NamedTuple):
    start: datetime  # UTC
    end: datetime  # UTC
    date: date
    slot: Slot | None  # None for an external shift
    label: str = ""  # of an external shift; a slot's text is written only when a message needs it (`_Checker.label`)


@dataclass(frozen=True)
class _Measured:
    instances: int
    degree: float
    violations: tuple[Violation, ...]


def _ratio(violated: int, instances: int) -> float:
    return violated / instances if instances else 0.0


def _hm(value: datetime, problem: Problem) -> str:
    return value.astimezone(problem.tz).strftime("%H:%M")


def _slot_text(slot: Slot, problem: Problem) -> str:
    name = f" {slot.shift_name}" if slot.shift_name else ""
    return f"{slot.date:%d.%m}{name} {_hm(slot.start, problem)}–{_hm(slot.end, problem)}"


def max_hours_tolerance(rule: RuleConfig) -> float:
    """personal_max_hours: how far above the personal maximum is still fine, as a fraction (10 % -> 0.1)."""
    return max(0.0, float(rule.params["tolerance_pct"])) / 100


def _tolerance_text(rule: RuleConfig) -> str:
    pct = round(max_hours_tolerance(rule) * 100)
    return f"o ponad {pct}% " if pct else ""


def _hours_text(hours: float) -> str:
    """8 -> "8 h", 10.9833 -> "10 h 59 min" (rounded to the minute)."""
    minutes = round(hours * 60)
    whole, rest = divmod(minutes, 60)
    return f"{whole} h {rest} min" if rest else f"{whole} h"


def _shifts_text(count: int) -> str:
    """After "więcej niż": "1 zmianę", "4 zmiany", "5 zmian"."""
    if count == 1:
        return "1 zmianę"
    few = 2 <= count % 10 <= 4 and not 12 <= count % 100 <= 14
    return f"{count} {'zmiany' if few else 'zmian'}"


def experience_shifts(problem: Problem, rule: RuleConfig) -> dict[tuple[date, str], list[Slot]]:
    """Slots of one shift (day × shift type) of the rule's location, only of `position` when the rule names one. A shift
    outside the settings has no team of its own to look at."""
    position = rule.params.get("position")
    shifts: dict[tuple[date, str], list[Slot]] = defaultdict(list)
    for slot in problem.slots:
        if slot.location == rule.location and slot.shift_type and (not position or slot.position == position):
            shifts[(slot.date, slot.shift_type)].append(slot)
    return dict(sorted(shifts.items()))


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _has_free_run(days: list[date], busy: set[date], length: int) -> bool:
    """`days` (sorted) hold `length` free days in a row (calendar days, none of them in `busy`)."""
    run, previous = 0, None
    for day in days:
        if day in busy:
            run, previous = 0, None
            continue
        run = run + 1 if previous is not None and day == previous + timedelta(days=1) else 1
        previous = day
        if run >= length:
            return True
    return False


def position_violation(problem: Problem, slot: Slot, employee_id: str) -> Violation | None:
    """The problem of a person on a slot whose position they do not work on."""
    employee = problem.employee_by_id[employee_id]
    if slot.position in employee.positions:
        return None
    position = problem.position_names.get(slot.position)
    if not employee.positions and not employee.available:
        what = "nie pracuje już w tym lokalu"  # removed: all their positions went, the schedule keeps their shifts
    else:
        what = f"nie pracuje na stanowisku {position}" if position else "nie pracuje na tym stanowisku"
    message = f"{employee.name} {what} ({_slot_text(slot, problem)})."
    return Violation(Code.POSITION, message, employee=employee_id, slots=(slot.id,))


class _Checker:
    def __init__(self, problem: Problem, schedule: Schedule) -> None:
        self.p = problem
        self.hard: list[Violation] = []
        self.unscored: list[str] = []
        self.assignment: dict[str, str | None] = {}
        for slot_id, employee_id in schedule.items():
            if slot_id not in problem.slot_by_id:
                message = "Grafik zawiera zmianę, której nie ma w tym okresie."
                self.hard.append(Violation(Code.UNKNOWN_SLOT, message, slots=(slot_id,)))
                continue
            if employee_id is not None and employee_id not in problem.employee_by_id:
                self.hard.append(
                    Violation(
                        Code.UNKNOWN_EMPLOYEE,
                        f"Na zmianie {_slot_text(problem.slot_by_id[slot_id], problem)} jest osoba spoza tego lokalu.",
                        slots=(slot_id,),
                    )
                )
                continue
            self.assignment[slot_id] = employee_id

        self.slots_by_location: dict[str, list[Slot]] = defaultdict(list)
        for slot in problem.slots:
            self.slots_by_location[slot.location].append(slot)
        self.slots_of: dict[str, list[Slot]] = defaultdict(list)
        for slot in problem.slots:
            employee_id = self.assignment.get(slot.id)
            if employee_id is not None:
                self.slots_of[employee_id].append(slot)
        for slots in self.slots_of.values():
            slots.sort(key=lambda s: (s.start_utc, s.id))

        self.intervals_of: dict[str, list[_Interval]] = defaultdict(list)
        for employee_id, slots in self.slots_of.items():
            for slot in slots:
                self.intervals_of[employee_id].append(_Interval(slot.start_utc, slot.end_utc, slot.date, slot))
        for ext in problem.external_shifts:
            label = ext.label or f"{ext.date:%d.%m} {_hm(ext.start, problem)}–{_hm(ext.end, problem)}"
            self.intervals_of[ext.employee].append(_Interval(ext.start_utc, ext.end_utc, ext.date, None, label))
        for intervals in self.intervals_of.values():
            intervals.sort(key=lambda i: (i.start, i.end))
        self._weeks: dict[date, tuple[datetime, datetime]] = {}

    # ----------------------------------------------------------------- helpers

    def name(self, employee_id: str) -> str:
        return self.p.employee_by_id[employee_id].name

    def label(self, interval: _Interval) -> str:
        return interval.label if interval.slot is None else _slot_text(interval.slot, self.p)

    def week(self, monday: date) -> tuple[datetime, datetime]:
        """A week from Monday to Monday (local time) as instants."""
        if monday not in self._weeks:
            days = (monday, monday + timedelta(days=7))
            start, end = (local_datetime(day, time(0), self.p.tz).astimezone(UTC) for day in days)
            self._weeks[monday] = start, end
        return self._weeks[monday]

    def employees_of(self, location: str) -> list[Employee]:
        """Everyone who works in the location: as their main location or an extra one."""
        return [e for e in self.p.employees if e.works_in(location)]

    def hours_by_month(self, employee_id: str) -> dict[tuple[int, int], float]:
        result: dict[tuple[int, int], float] = defaultdict(float)
        for slot in self.slots_of.get(employee_id, ()):
            result[(slot.date.year, slot.date.month)] += slot.hours
        return result

    def gaps(self, employee_id: str) -> Iterable[tuple[_Interval, _Interval, timedelta]]:
        """Consecutive (earlier, later, rest between them) pairs with at least one shift from this schedule.
        Overlapping pairs are skipped here (they are an `overlap` violation)."""
        latest: _Interval | None = None
        for interval in self.intervals_of.get(employee_id, ()):
            if latest is not None:
                gap = interval.start - latest.end
                if gap >= timedelta(0) and (interval.slot is not None or latest.slot is not None):
                    yield latest, interval, gap
            if latest is None or interval.end > latest.end:
                latest = interval

    def is_frozen(self, slot: Slot) -> bool:
        # A pin on a day that has passed is the manager's correction of what really happened: it wins.
        return self.p.has_passed(slot) and slot.id in self.p.published and slot.id not in self.p.pinned

    def is_waived(self, violation: Violation) -> bool:
        """The manager forced a person onto one of the violation's slots, or left it empty all the same (for a problem
        about a person or a whole location without slots: any slot of that person / location). A waiver only keeps
        the saved schedule publishable: a later manual change that adds to such a problem is asked about again
        (`engine.explain.new_waived_violations`)."""
        if violation.code not in WAIVABLE:
            return False
        forced = {s: e for s, e in self.p.forced.items() if self.assignment.get(s) == e}
        if not forced:
            return False
        if violation.slots:
            return any(s in forced for s in violation.slots)
        if violation.employee is not None:
            return violation.employee in forced.values()
        return violation.location is None or any(self.p.slot_by_id[s].location == violation.location for s in forced)

    # ----------------------------------------------------------------- basic hard rules

    def check_basic(self) -> None:
        p = self.p
        for slot in p.slots:
            employee_id = self.assignment.get(slot.id)
            pinned = p.pinned.get(slot.id)
            if slot.id in p.pinned and employee_id != pinned:
                self.hard.append(
                    Violation(
                        Code.PINNED,
                        f"Zmiana {_slot_text(slot, p)} jest przypięta do: {self.name(pinned)}."
                        if pinned is not None
                        else f"Zmiana {_slot_text(slot, p)} jest przypięta jako pusta: ma zostać bez obsady.",
                        employee=pinned,
                        slots=(slot.id,),
                    )
                )
            if self.is_frozen(slot) and employee_id != p.published[slot.id]:
                self.hard.append(
                    Violation(
                        Code.FROZEN,
                        f"Zmiana {_slot_text(slot, p)} już minęła i nie można jej zmienić.",
                        slots=(slot.id,),
                    )
                )
            if employee_id is None:
                continue
            if (wrong := position_violation(p, slot, employee_id)) is not None:
                self.hard.append(wrong)
            if p.availability_for(employee_id, slot) == AvailabilityState.CANNOT:
                self.hard.append(
                    Violation(
                        Code.CANNOT,
                        f"{self.name(employee_id)} ma zaznaczone „nie mogę” ({_slot_text(slot, p)}).",
                        employee=employee_id,
                        slots=(slot.id,),
                    )
                )

    def check_experienced(self) -> None:
        """Staffing "of these, N experienced": the others may fill only the places that are left. An unfilled
        place is fine as long as it can still go to an experienced person."""
        p = self.p
        for slots in p.experienced_groups:
            need = sum(1 for s in slots if s.needs_experienced)
            others = [
                (s, e)
                for s in slots
                if (e := self.assignment.get(s.id)) and p.employee_by_id[e].level(s.position) != EXPERIENCED
            ]
            if len(others) <= len(slots) - need:
                continue
            position = p.position_names.get(slots[0].position, "tym stanowisku")
            wanted = "ma być doświadczona osoba" if need == 1 else f"potrzebne są doświadczone osoby: {need}"
            names = ", ".join(self.name(e) for _, e in others)
            self.hard.append(
                Violation(
                    Code.EXPERIENCE,
                    f"Na zmianie {_slot_text(slots[0], p)} na stanowisku {position} {wanted}, "
                    f"a miejsca zajmują: {names}.",
                    slots=tuple(s.id for s, _ in others),
                )
            )

    def check_overlaps(self) -> None:
        for employee_id, intervals in self.intervals_of.items():
            for i, first in enumerate(intervals):
                for second in intervals[i + 1 :]:
                    if second.start >= first.end:  # touching shifts (06–14, 14–22) do not overlap
                        break
                    if first.slot is None and second.slot is None:
                        continue
                    one, other = self.label(first), self.label(second)
                    both = f"ma dwie zmiany w tym samym czasie: {one} i {other}"
                    if one == other:  # two places of one shift
                        both = f"zajmuje już miejsce na tej samej zmianie: {one}"
                    self.hard.append(
                        Violation(
                            Code.OVERLAP,
                            f"{self.name(employee_id)} {both}.",
                            employee=employee_id,
                            slots=tuple(i.slot.id for i in (first, second) if i.slot is not None),
                        )
                    )

    def check_one_shift(self) -> None:
        p = self.p
        for entry in p.one_shift_days():
            own = [s for s in self.slots_of.get(entry.employee, ()) if s.date == entry.date]
            outside = sum(1 for e in p.external_shifts if e.employee == entry.employee and e.date == entry.date)
            if own and len(own) + outside > 1:
                self.hard.append(
                    Violation(
                        Code.ONE_SHIFT,
                        f"{self.name(entry.employee)} może {entry.date:%d.%m} pracować tylko na jednej zmianie "
                        "(dyspozycja „albo”), a ma ich więcej.",
                        employee=entry.employee,
                        slots=tuple(s.id for s in own),
                        excess=len(own) + outside - 1,
                    )
                )

    # ----------------------------------------------------------------- catalog rules

    def rule_one_shift_a_day(self, rule: RuleConfig) -> _Measured:
        """Each second shift of a day and each shift straight after a night. Days with more shifts by request (for a
        "no exceptions" rule: by the manager's) are not a breach. Degree: breaches / days worked."""
        instances, found = 0, []
        for employee in self.employees_of(rule.location):
            instances += len({s.date for s in self.slots_of.get(employee.id, ())})
            left = {
                day: shifts - 1 for day, shifts in self.p.wanted_shifts(employee.id, by_manager_only=rule.hard).items()
            }
            for earlier, later, gap in self.gaps(employee.id):
                if earlier.date == later.date:
                    if left.get(later.date, 0) > 0:
                        left[later.date] -= 1
                        continue
                    what = "ma dwie zmiany jednego dnia"
                elif gap < STRAIGHT_AFTER:
                    what = "ma zmianę zaraz po poprzedniej"
                else:
                    continue
                found.append(
                    Violation(
                        Code.RULE,
                        f"{employee.name} {what}: {self.label(earlier)} i {self.label(later)}.",
                        employee=employee.id,
                        slots=tuple(i.slot.id for i in (earlier, later) if i.slot is not None),
                        excess=1,
                    )
                )
        return _Measured(instances, _ratio(len(found), instances), tuple(found))

    def rule_min_rest_between_shifts(self, rule: RuleConfig) -> _Measured:
        need = timedelta(hours=float(rule.params["hours"]))
        instances, found = 0, []
        for employee in self.employees_of(rule.location):
            for earlier, later, gap in self.gaps(employee.id):
                instances += 1
                if gap < need:
                    found.append(
                        Violation(
                            Code.RULE,
                            f"{employee.name}: tylko {_hours_text(gap.total_seconds() / 3600)} przerwy między "
                            f"{self.label(earlier)} a {self.label(later)}.",
                            employee=employee.id,
                            slots=tuple(i.slot.id for i in (earlier, later) if i.slot is not None),
                            excess=(need - gap).total_seconds() / 3600,
                        )
                    )
        return _Measured(instances, _ratio(len(found), instances), tuple(found))

    def rule_max_consecutive_days(self, rule: RuleConfig) -> _Measured:
        limit = int(rule.params["days"])
        instances = violated = 0
        found = []
        for employee in self.employees_of(rule.location):
            own = self.slots_of.get(employee.id, ())
            own_days = {s.date for s in own}
            if not own_days:
                continue
            instances += len(own_days)
            runs: list[list[date]] = []
            for day in sorted(own_days | {i.date for i in self.intervals_of[employee.id]}):
                if runs and day == runs[-1][-1] + timedelta(days=1):
                    runs[-1].append(day)
                else:
                    runs.append([day])
            for run in runs:
                # The days over the limit may be elsewhere (another location, the next period): the run is too long
                # because of this schedule as long as a shift from here is one of its last days.
                over = sum(any(day - timedelta(days=k) in own_days for k in range(limit + 1)) for day in run[limit:])
                if not over:
                    continue
                violated += over
                found.append(
                    Violation(
                        Code.RULE,
                        f"{employee.name} pracuje więcej niż {limit} {'dzień' if limit == 1 else 'dni'} z rzędu "
                        f"(od {run[0]:%d.%m}).",
                        employee=employee.id,
                        excess=over,
                        counted=tuple(s.id for s in own if run[0] <= s.date <= run[-1]),
                    )
                )
        return _Measured(instances, _ratio(violated, instances), tuple(found))

    def _fairness(self, rule: RuleConfig, counted: Callable[[Slot], bool], what: str) -> _Measured:
        """Spread the counted slots evenly between people of each position; a difference of 1 is fine."""
        slots_by_position: dict[str, list[Slot]] = defaultdict(list)
        for slot in self.p.slots:
            if slot.location == rule.location and counted(slot):
                slots_by_position[slot.position].append(slot)
        days: dict[tuple[str, str | None], set[date]] = defaultdict(set)
        for position, slots in slots_by_position.items():
            for slot in slots:
                days[position, self.assignment.get(slot.id)].add(slot.date)
        weighted, total, found = 0.0, 0, []
        for position, slots in sorted(slots_by_position.items()):
            people = [
                e for e in self.employees_of(rule.location) if position in e.positions and self.slots_of.get(e.id)
            ]
            if len(people) < 2:
                continue
            loads = {e.id: len(days.get((position, e.id), ())) for e in people}
            high, low = max(loads.values()), min(loads.values())
            excess = max(0, high - low - 1)
            degree = excess / high if high else 0.0
            weighted += degree * len(slots)
            total += len(slots)
            if excess:
                name = self.p.position_names.get(position, "stanowisku")
                message = f"{what} na stanowisku {name} rozłożone nierówno: od {low} do {high}."
                found.append(Violation(Code.RULE, message, excess=excess))
        return _Measured(total, weighted / total if total else 0.0, tuple(found))

    def rule_fair_weekends(self, rule: RuleConfig) -> _Measured:
        return self._fairness(rule, lambda s: s.date.weekday() >= 5, "Weekendy")

    def rule_fair_closings(self, rule: RuleConfig) -> _Measured:
        return self._fairness(rule, lambda s: s.is_closing, "Zamknięcia")

    def _monthly_hours(self, rule: RuleConfig, attr: str) -> _Measured:
        instances, degree_sum, found = 0, 0.0, []
        people = self.employees_of(rule.location)
        if attr == "target_hours_month":
            # The target is pursued only in the main location: an extra location arranged first would take it all.
            people = [e for e in people if e.home_location == rule.location]
        for employee in people:
            by_month = self.p.max_hours(employee) if attr == "max_hours_month" else self.p.target_hours(employee)
            if by_month is None:
                continue
            instances += 1
            hours = self.hours_by_month(employee.id)
            # Hours in other locations (and periods) on the days of this period use up part of the limit here.
            elsewhere = {
                m: minutes / 60
                for m, minutes in self.p.minutes_elsewhere(employee.id, self.p.period_start, self.p.period_end).items()
            }
            expected = sum(by_month.values())
            total = sum(hours.values()) + sum(elsewhere.get(m, 0.0) for m in by_month)
            if attr == "max_hours_month":
                stretch = 1 + max_hours_tolerance(rule)
                over = {
                    m: max(0.0, hours.get(m, 0.0) - max(0.0, most * stretch - elsewhere.get(m, 0.0)) - _EPS)
                    for m, most in by_month.items()
                }
                excess = sum(over.values())
                degree = min(1.0, excess / expected) if expected else (1.0 if excess > _EPS else 0.0)
                if excess > _EPS:
                    found.append(
                        Violation(
                            Code.RULE,
                            f"{employee.name} ma {_hours_text(total)}, {_tolerance_text(rule)}więcej niż swoje "
                            f"maksimum ({_hours_text(expected)} w tym okresie).",
                            employee=employee.id,
                            excess=excess,
                            counted=tuple(
                                s.id for s in self.slots_of[employee.id] if over.get((s.date.year, s.date.month))
                            ),
                        )
                    )
            else:
                deviation = sum(
                    abs(hours.get(m, 0.0) - max(0.0, target - elsewhere.get(m, 0.0))) for m, target in by_month.items()
                )
                degree = min(1.0, deviation / expected) if expected else (1.0 if deviation > _EPS else 0.0)
                if degree > TARGET_HOURS_HARD_TOLERANCE + _EPS:
                    found.append(
                        Violation(
                            Code.RULE,
                            f"{employee.name} ma {_hours_text(total)}, a cel to {_hours_text(expected)} w tym okresie.",
                            employee=employee.id,
                            excess=deviation,
                        )
                    )
            degree_sum += degree
        return _Measured(instances, degree_sum / instances if instances else 0.0, tuple(found))

    def rule_target_hours(self, rule: RuleConfig) -> _Measured:
        return self._monthly_hours(rule, "target_hours_month")

    def rule_personal_max_hours(self, rule: RuleConfig) -> _Measured:
        return self._monthly_hours(rule, "max_hours_month")

    def rule_preferred_shift_type_for_position(self, rule: RuleConfig) -> _Measured:
        position, shift_type = rule.params.get("position"), rule.params.get("shift_type")
        if not position or not shift_type:
            return _Measured(0, 0.0, ())
        instances, found = 0, []
        for slot in self.p.slots:
            employee_id = self.assignment.get(slot.id)
            if slot.location != rule.location or slot.position != position or employee_id is None:
                continue
            if not slot.shift_type:
                continue
            instances += 1
            if slot.shift_type != shift_type:
                found.append(
                    Violation(
                        Code.RULE,
                        f"{self.name(employee_id)} ma inną porę niż ustalona dla stanowiska: "
                        f"{_slot_text(slot, self.p)}.",
                        employee=employee_id,
                        slots=(slot.id,),
                    )
                )
        return _Measured(instances, _ratio(len(found), instances), tuple(found))

    def rule_min_position_on_closing(self, rule: RuleConfig) -> _Measured:
        position = rule.params.get("position")
        if not position:
            return _Measured(0, 0.0, ())
        need = int(rule.params.get("count") or 1)
        closings: dict[tuple[date, str], list[Slot]] = defaultdict(list)
        for slot in self.p.slots:
            if slot.location == rule.location and slot.is_closing:
                closings[(slot.date, slot.shift_type)].append(slot)
        found = []
        for (_, _), slots in sorted(closings.items()):
            people = {self.assignment.get(s.id) for s in slots} - {None}
            have = sum(1 for e in people if position in self.p.employee_by_id[e].positions)
            if have < need:
                name = self.p.position_names.get(position, "wybranego stanowiska")
                lacks = "brakuje osoby" if need == 1 else f"jest {have} z {need} osób"
                found.append(
                    Violation(
                        Code.RULE,
                        f"Na zamknięciu {_slot_text(slots[0], self.p)} {lacks} ze stanowiska {name}.",
                        slots=tuple(s.id for s in slots),
                        excess=need - have,
                    )
                )
        return _Measured(len(closings), _ratio(len(found), len(closings)), tuple(found))

    def rule_experience_mix(self, rule: RuleConfig) -> _Measured:
        shifts = experience_shifts(self.p, rule)
        found = []
        for slots in shifts.values():
            levels = [self.p.employee_by_id[e].level(s.position) for s in slots if (e := self.assignment.get(s.id))]
            beginners, experienced = levels.count(BEGINNER), levels.count(EXPERIENCED)
            if beginners > experienced:
                who = "początkujący" if beginners == 1 else f"{beginners} początkujących"
                found.append(
                    Violation(
                        Code.RULE,
                        f"Na zmianie {_slot_text(slots[0], self.p)} jest {who}, a doświadczonych tylko {experienced}.",
                        slots=tuple(s.id for s in slots),
                        excess=beginners - experienced,
                    )
                )
        return _Measured(len(shifts), _ratio(len(found), len(shifts)), tuple(found))

    def _per_week(self, rule: RuleConfig, over: Callable[[str, date, list[Slot]], int], message: str) -> _Measured:
        """`over`: how far a week of a person goes over the rule (0 or less = kept)."""
        instances, found = 0, []
        for employee in self.employees_of(rule.location):
            weeks: dict[date, list[Slot]] = defaultdict(list)
            for slot in self.slots_of.get(employee.id, ()):
                weeks[_week_start(slot.date)].append(slot)
            for monday, slots in sorted(weeks.items()):
                instances += 1
                excess = over(employee.id, monday, slots)
                if excess > 0:
                    found.append(
                        Violation(
                            Code.RULE,
                            message.format(name=employee.name, week=f"{monday:%d.%m}"),
                            employee=employee.id,
                            slots=tuple(s.id for s in slots),
                            excess=excess,
                        )
                    )
        return _Measured(instances, _ratio(len(found), instances), tuple(found))

    def rule_same_shift_type_in_week(self, rule: RuleConfig) -> _Measured:
        return self._per_week(
            rule,
            lambda employee, monday, slots: len({s.shift_type for s in slots if s.shift_type}) - 1,
            "{name} ma w tygodniu od {week} różne pory zmian.",
        )

    def rule_max_shifts_per_week(self, rule: RuleConfig) -> _Measured:
        """Shifts elsewhere count too: a week cut by the period or shared with another location is still one week."""
        limit = int(rule.params["shifts"])
        elsewhere = Counter((e.employee, _week_start(e.date)) for e in self.p.external_shifts)
        return self._per_week(
            rule,
            lambda employee, monday, slots: len(slots) + elsewhere[employee, monday] - limit,
            f"{{name}} ma w tygodniu od {{week}} więcej niż {_shifts_text(limit)}.",
        )

    def rule_max_hours_per_day(self, rule: RuleConfig) -> _Measured:
        """Hours of all shifts starting on one calendar day (external ones too), on days with a shift from here."""
        limit = float(rule.params["max_hours"])
        instances, found = 0, []
        for employee in self.employees_of(rule.location):
            per_day: dict[date, list[_Interval]] = defaultdict(list)
            for interval in self.intervals_of.get(employee.id, ()):
                per_day[interval.date].append(interval)
            for day, intervals in sorted(per_day.items()):
                if all(i.slot is None for i in intervals):
                    continue
                instances += 1
                hours = sum((i.end - i.start).total_seconds() for i in intervals) / 3600
                if hours > limit + _EPS:
                    found.append(
                        Violation(
                            Code.RULE,
                            f"{employee.name} pracuje {day:%d.%m} {_hours_text(hours)}; "
                            f"najwyżej {_hours_text(limit)} w ciągu dnia.",
                            employee=employee.id,
                            slots=tuple(i.slot.id for i in intervals if i.slot is not None),
                            excess=hours - limit,
                        )
                    )
        return _Measured(instances, _ratio(len(found), instances), tuple(found))

    def rule_min_weekly_rest(self, rule: RuleConfig) -> _Measured:
        """The longest free stretch inside each Monday-to-Monday week (local time) with a shift from here."""
        need = timedelta(hours=float(rule.params["rest_hours"]))
        instances, found = 0, []
        for employee in self.employees_of(rule.location):
            own = self.slots_of.get(employee.id, ())
            for monday in sorted({_week_start(s.date) for s in own}):
                instances += 1
                window_start, window_end = self.week(monday)
                longest = timedelta(0)
                free_from = window_start
                for interval in self.intervals_of[employee.id]:
                    if interval.end <= window_start or interval.start >= window_end:
                        continue
                    longest = max(longest, interval.start - free_from)
                    free_from = max(free_from, interval.end)
                longest = max(longest, window_end - free_from)
                if longest < need:
                    sunday = monday + timedelta(days=6)
                    found.append(
                        Violation(
                            Code.RULE,
                            f"{employee.name} nie ma {_hours_text(need.total_seconds() / 3600)} wolnego w tygodniu "
                            f"{monday:%d.%m}–{sunday:%d.%m} (najdłużej {_hours_text(longest.total_seconds() / 3600)}).",
                            employee=employee.id,
                            slots=tuple(s.id for s in own if _week_start(s.date) == monday),
                            excess=(need - longest).total_seconds() / 3600,
                        )
                    )
        return _Measured(instances, _ratio(len(found), instances), tuple(found))

    def measure_rules(self) -> list[RuleMeasure]:
        measures = []
        for location in self.p.locations:
            for rule in self.p.rules_for(location):
                measured: _Measured = getattr(self, f"rule_{rule.code}")(rule)
                violations = tuple(replace(v, rule_code=rule.code, location=rule.location) for v in measured.violations)
                measures.append(
                    RuleMeasure(
                        location=rule.location,
                        code=rule.code,
                        rank=rule.rank,
                        hard=rule.hard,
                        instances=measured.instances,
                        degree=min(1.0, max(0.0, measured.degree)),
                        violations=violations,
                    )
                )
                if rule.hard:
                    self.hard.extend(violations)
        return measures

    # ----------------------------------------------------------------- employee requests

    def measure_requests(self) -> list[RequestMeasure]:
        p, weights = self.p, self.p.weights
        result: list[RequestMeasure] = []
        for employee_id, count in p.prefer_days.items():
            slots = self.slots_of.get(employee_id, ())
            worked_days = {s.date for s in slots}
            hits = {s.date for s in slots if p.availability_for(employee_id, s) == AvailabilityState.PREFER}
            possible = min(count, len(worked_days))
            result.append(
                RequestMeasure(
                    location=p.main_location(employee_id),
                    employee=employee_id,
                    kind=RequestKind.PREFER,
                    weight=weights.request_weight(RequestLevel.NICE_TO_HAVE),
                    degree=1 - len(hits) / possible if possible else 0.0,
                )
            )
        scored: list[tuple[Request, float]] = []
        for request in p.requests:
            degree = self.request_degree(request)
            if degree is None:
                self.unscored.append(request.id)
                continue
            scored.append((request, degree))
        levels: dict[str, list[RequestLevel]] = defaultdict(list)
        for request, _ in scored:
            if not request.by_manager:
                levels[request.employee].append(request.level)
        scales = weights.request_scales(levels)
        for request, degree in scored:
            if request.by_manager:
                weight = weights.rule_weight(request.rank)
            else:
                weight = weights.request_weight(request.level, request.manager_priority) * scales[request.employee]
            result.append(
                RequestMeasure(
                    location=p.request_location(request),
                    employee=request.employee,
                    kind=RequestKind.TEXT,
                    weight=weight,
                    degree=min(1.0, max(0.0, degree)),
                    request_id=request.id,
                    by_manager=request.by_manager,
                )
            )
        return result

    def external_days(self, employee_id: str) -> set[date]:
        """Days the person has a shift outside this problem (another location, a published neighbouring period)."""
        return {e.date for e in self.p.external_shifts if e.employee == employee_id}

    def worked_days(self, employee_id: str) -> set[date]:
        """Days with a shift here or outside this problem."""
        return {s.date for s in self.slots_of.get(employee_id, ())} | self.external_days(employee_id)

    def request_degree(self, request: Request) -> float | None:
        """0 = kept … 1 = fully broken; None = not something the schedule can keep (scored by nobody)."""
        own = self._covered(request)
        if request.type in (RequestType.AVOID_PERSON, RequestType.PREFER_PERSON) and request.same_day:
            return self._same_day_degree(request, own)
        if request.type in _EACH_SHIFT:
            judged = self._judged(request, own)
            if judged is None:
                return None
            wrong, counted = judged
            return len(wrong) / len(counted) if counted else 0.0
        match request.type:
            case RequestType.HOURS_LIMIT:
                if request.max_hours is None:
                    return None
                degrees = []
                for start, end, external_minutes in request.hour_windows(self.p):
                    hours = external_minutes / 60 + sum(s.hours for s in own if start <= s.date <= end)
                    if request.max_hours <= 0:
                        degrees.append(float(hours > _EPS))
                    else:
                        degrees.append(min(1.0, max(0.0, hours / request.max_hours - 1)))
                return sum(degrees) / len(degrees) if degrees else None
            case RequestType.SHIFTS_LIMIT:
                if request.max_shifts is None:
                    return None
                counted = [s for s in own if request.counts_slot(s)]
                degrees = []
                for start, end, elsewhere in request.shift_windows(self.p):
                    shifts = elsewhere + sum(1 for s in counted if start <= s.date <= end)
                    if request.max_shifts <= 0:
                        degrees.append(float(shifts > 0))
                    else:
                        degrees.append(min(1.0, max(0.0, shifts / request.max_shifts - 1)))
                return sum(degrees) / len(degrees) if degrees else None
            case RequestType.HOURS_TARGET:
                degrees = []
                for start, end, target, elsewhere in request.target_windows(self.p):
                    worked = [s for s in own if start <= s.date <= end]
                    minutes = elsewhere + sum(_slot_minutes(s) for s in worked)
                    off = target - minutes if request.at_least else abs(minutes - target)
                    degree = min(1.0, max(0, off) / target)
                    if request.preferred_dates:
                        misplaced = sum(_slot_minutes(s) for s in worked if s.date not in request.preferred_dates)
                        degree = (1 - PREFERRED_DAYS_SHARE) * degree + PREFERRED_DAYS_SHARE * min(
                            1.0, misplaced / target
                        )
                    degrees.append(degree)
                return sum(degrees) / len(degrees) if degrees else None
            case RequestType.DAYS_OFF:
                if not request.dates:
                    return None
                if request.min_days is None:
                    worked = {s.date for s in own}
                    return len(worked & request.dates) / len(request.dates)
                # "albo 24, albo 31 wolne": enough free days (no shift here or elsewhere) in each window.
                busy = self.worked_days(request.employee)
                degrees = [
                    max(0, need - sum(1 for d in days if d not in busy)) / need
                    for days, need in request.count_windows(self.p)
                ]
                return sum(degrees) / len(degrees) if degrees else None
            case RequestType.WANT_WORK:
                if not request.dates:
                    return None
                per_day: dict[date, int] = defaultdict(int)
                for s in own:
                    if request.shift_type is None or s.shift_type == request.shift_type:
                        per_day[s.date] += 1
                degrees = []
                for days, need in request.count_windows(self.p):
                    good = sum(1 for d in days if per_day.get(d, 0) >= request.shifts_per_day)
                    degrees.append(max(0, need - good) / need)
                return sum(degrees) / len(degrees) if degrees else None
            case RequestType.DAYS_IN_ROW:
                return self._days_in_row_degree(request)
            case RequestType.DAYS_OFF_IN_ROW:
                if not request.free_in_row:
                    return None
                busy = self.worked_days(request.employee)
                windows = request.days_off_windows(self.p)
                broken = sum(1 for days in windows if not _has_free_run(days, busy, request.free_in_row))
                return broken / len(windows) if windows else None
            case RequestType.REST_AFTER:
                return self._rest_after_degree(request, own)
            case RequestType.FREE_WEEKENDS:
                groups = request.weekend_groups(self.p)
                if not groups:
                    return None
                busy = self.worked_days(request.employee)
                degrees = []
                for saturdays, need in groups:
                    free = sum(1 for sat in saturdays if not busy.intersection(request.weekend_days(sat)))
                    degrees.append(max(0, need - free) / need)
                return sum(degrees) / len(degrees)
            case RequestType.SAME_SHIFT_TYPE:
                weeks: dict[date, set[str]] = defaultdict(set)
                for s in own:
                    if s.shift_type:
                        weeks[_week_start(s.date)].add(s.shift_type)
                if not weeks:
                    return 0.0
                return sum(1 for types in weeks.values() if len(types) > 1) / len(weeks)
            case _:
                return None

    def _covered(self, request: Request) -> list[Slot]:
        """The person's shifts on the days the request is about."""
        return [s for s in self.slots_of.get(request.employee, ()) if request.covers(s.date)]

    def _judged(self, request: Request, own: list[Slot]) -> tuple[list[Slot], list[Slot]] | None:
        """A request of `_EACH_SHIFT`: (the shifts that are not as asked, all the shifts it judges). None when it does
        not say enough to judge them."""
        match request.type:
            case RequestType.AVOID_PERSON | RequestType.PREFER_PERSON:
                if request.subject_employee is None:
                    return None
                avoid = request.type == RequestType.AVOID_PERSON
                counted = [s for s in own if request.counts_slot(s)]  # "nie razem na zamknięciu": that shift only
                theirs = self.slots_of.get(request.subject_employee, ())
                return [s for s in counted if any(s.matches_pair(o, avoid=avoid) for o in theirs) == avoid], counted
            case RequestType.SHIFT_TYPE if request.shift_type is not None:
                return [s for s in own if (s.shift_type == request.shift_type) == request.avoid], own
            case RequestType.POSITION if request.positions:
                return [s for s in own if (s.position in request.positions) == request.avoid], own
            case RequestType.LOCATION if request.locations:
                return [s for s in own if (s.location in request.locations) == request.avoid], own
            case RequestType.TIME_OF_DAY if request.from_time is not None or request.to_time is not None:
                return [s for s in own if request.wrong_hours(self.p, s)], own
            case RequestType.SHIFT_LENGTH if request.min_shift_hours:
                return [s for s in own if s.hours < request.min_shift_hours - _EPS], own
            case RequestType.NOT_ALONE:
                counted = [s for s in own if request.counts_slot(s)]
                return [s for s in counted if not self._someone_else_at(s, request.employee)], counted
        return None

    def _days_of(self, request: Request, employee_id: str) -> set[date]:
        """Days of the period with a shift, here or outside this problem, that the request is about."""
        days = self.worked_days(employee_id)
        return {d for d in days if self.p.period_start <= d <= self.p.period_end and request.covers(d)}

    def _same_day_degree(self, request: Request, own: list[Slot]) -> float | None:
        """avoid_person / prefer_person by whole days, in every location and outside this problem too."""
        if request.subject_employee is None:
            return None
        theirs = self._days_of(request, request.subject_employee)
        if request.type == RequestType.AVOID_PERSON:
            mine = {s.date for s in own}
            return len(mine & theirs) / len(mine) if mine else 0.0
        mine = self._days_of(request, request.employee)
        either = mine | theirs
        return len(mine ^ theirs) / len(either) if either else 0.0

    def _days_in_row_degree(self, request: Request) -> float | None:
        """The share of the person's days (with such a shift) on which the run of days in a row is too long."""
        if not request.max_in_row:
            return None
        counted = {s.date for s in self.slots_of.get(request.employee, ()) if request.counts_slot(s)}
        if not counted:
            return 0.0
        return len(self._days_too_many(request, counted)) / len(counted)

    def _days_too_many(self, request: Request, counted: set[date]) -> set[date]:
        """days_in_row: the days of `counted` past the limit in their run."""
        worked = set(counted)
        if request.any_shift:
            worked |= {d for d in self.external_days(request.employee) if request.covers(d)}
        broken, run, previous = set(), 0, None
        for day in sorted(worked):
            run = run + 1 if previous is not None and day == previous + timedelta(days=1) else 1
            previous = day
            if run > request.max_in_row and day in counted:
                broken.add(day)
        return broken

    def _rest_after_degree(self, request: Request, own: list[Slot]) -> float | None:
        """The share of the person's shifts of that kind followed by an unwelcome shift in the next days."""
        if request.any_shift:
            return None  # "after which shift" is the request itself
        first = [s for s in own if request.counts_slot(s)]
        if not first:
            return 0.0
        return len(self._followed(request, first)) / len(first)

    def _followed(self, request: Request, first: list[Slot]) -> list[tuple[Slot, list[Slot]]]:
        """rest_after: the shifts of `first` with an unwelcome shift in the next days, and those next shifts (none of
        them here when it is outside this problem)."""
        mine = self.slots_of.get(request.employee, ())
        outside = self.external_days(request.employee) if request.next_shift_type is None else set()
        result = []
        for slot in first:
            after = {slot.date + timedelta(days=k) for k in range(1, request.days_after + 1)}
            following = [s for s in mine if s.date in after and request.unwelcome_after(s)]
            if following or after & outside:
                result.append((slot, following))
        return result

    def shifts_against(self, request: Request) -> ShiftsAgainst:
        """Which shifts make `request_degree` of this request more than 0, by the same conditions. Nothing when it asks
        for something that is missing (more hours, a day at work) or when the degree is 0."""
        own = self._covered(request)
        together = False
        found: list[Slot] = []
        if request.type in (RequestType.AVOID_PERSON, RequestType.PREFER_PERSON) and request.same_day:
            if request.subject_employee is not None:
                theirs = self._days_of(request, request.subject_employee)
                found = [s for s in own if (s.date in theirs) == (request.type == RequestType.AVOID_PERSON)]
        elif request.type in _EACH_SHIFT:
            judged = self._judged(request, own)
            found = judged[0] if judged else []
        else:
            match request.type:
                case RequestType.HOURS_LIMIT if request.max_hours is not None:
                    together = request.max_hours > 0
                    for start, end, external_minutes in request.hour_windows(self.p):
                        inside = [s for s in own if start <= s.date <= end]
                        if external_minutes / 60 + sum(s.hours for s in inside) > request.max_hours + _EPS:
                            found += inside
                case RequestType.SHIFTS_LIMIT if request.max_shifts is not None:
                    together = request.max_shifts > 0
                    for start, end, elsewhere in request.shift_windows(self.p):
                        inside = [s for s in own if start <= s.date <= end and request.counts_slot(s)]
                        if elsewhere + len(inside) > request.max_shifts:
                            found += inside
                case RequestType.HOURS_TARGET if request.preferred_dates:
                    found = [s for s in own if s.date not in request.preferred_dates]
                case RequestType.DAYS_OFF if request.dates and request.min_days is None:
                    found = own
                case RequestType.DAYS_OFF if request.dates:
                    together = True
                    busy = self.worked_days(request.employee)
                    for days, need in request.count_windows(self.p):
                        if sum(1 for d in days if d not in busy) < need:
                            found += [s for s in own if s.date in days]
                case RequestType.DAYS_IN_ROW if request.max_in_row:
                    counted = [s for s in own if request.counts_slot(s)]
                    too_many = self._days_too_many(request, {s.date for s in counted})
                    found = [s for s in counted if s.date in too_many]
                case RequestType.DAYS_OFF_IN_ROW if request.free_in_row:
                    together = True
                    busy = self.worked_days(request.employee)
                    for days in request.days_off_windows(self.p):
                        if not _has_free_run(days, busy, request.free_in_row):
                            found += [s for s in own if s.date in days]
                case RequestType.REST_AFTER if not request.any_shift:
                    for slot, following in self._followed(request, [s for s in own if request.counts_slot(s)]):
                        found += [slot, *following]
                case RequestType.FREE_WEEKENDS:
                    together = True
                    mine = self.slots_of.get(request.employee, ())
                    busy = self.worked_days(request.employee)
                    for saturdays, need in request.weekend_groups(self.p):
                        weekends = [request.weekend_days(saturday) for saturday in saturdays]
                        taken = {day for days in weekends if busy.intersection(days) for day in days}
                        if sum(1 for days in weekends if not busy.intersection(days)) < need:
                            found += [s for s in mine if s.date in taken]
                case RequestType.SAME_SHIFT_TYPE:
                    together = True
                    weeks: dict[date, list[Slot]] = defaultdict(list)
                    for s in own:
                        if s.shift_type:
                            weeks[_week_start(s.date)].append(s)
                    for slots in weeks.values():
                        if len({s.shift_type for s in slots}) > 1:
                            found += slots
        ids = tuple(dict.fromkeys(s.id for s in sorted(found, key=lambda s: (s.start_utc, s.id))))
        return ShiftsAgainst(ids, together and bool(ids))

    def _someone_else_at(self, slot: Slot, employee_id: str) -> bool:
        """Someone other than the person works in the slot's location at an overlapping time."""
        return any(
            other.id != slot.id
            and self.assignment.get(other.id) not in (None, employee_id)
            and slot.matches_pair(other, avoid=True)
            for other in self.slots_by_location.get(slot.location, ())
        )

    # ----------------------------------------------------------------- everything

    def run(self) -> ValidationReport:
        self.check_basic()
        self.check_experienced()
        self.check_overlaps()
        self.check_one_shift()
        rules = self.measure_rules()
        requests = self.measure_requests()
        holes = tuple(s.id for s in self.p.slots if self.assignment.get(s.id) is None)
        published = self.p.published
        changes = tuple(
            s.id for s in self.p.slots if s.id in published and self.assignment.get(s.id) != published[s.id]
        )
        hours = {e.id: round(sum(s.hours for s in self.slots_of.get(e.id, ())), 4) for e in self.p.employees}
        waived = [v for v in self.hard if is_past(self.p, v) or (self.p.forced and self.is_waived(v))]
        return ValidationReport(
            hard=tuple(v for v in self.hard if v not in waived) if waived else tuple(self.hard),
            waived=tuple(waived),
            holes=holes,
            rules=tuple(rules),
            requests=tuple(requests),
            stability_changes=changes,
            hours=MappingProxyType(hours),
            unscored_requests=tuple(self.unscored),
        )


def is_past(problem: Problem, violation: Violation) -> bool:
    """Only about shifts that have passed. Who worked them cannot be arranged differently any more, so it is no
    reason to refuse a schedule for the days to come. The same goes for hours or days in a row that somebody has already
    worked, when the limit was lowered later."""
    about = violation.slots or violation.counted
    if violation.code not in WAIVABLE or not about:
        return False
    slots = [problem.slot_by_id[s] for s in about]
    if not all(problem.has_passed(s) for s in slots):
        return False
    next_week = _week_start(max(s.date for s in slots)) + timedelta(days=7)
    return violation.rule_code not in _WEEKLY_RULES or next_week <= problem.frozen_before


def validate(problem: Problem, schedule: Schedule) -> ValidationReport:
    """Check `schedule` against `problem`. Never raises for a bad schedule; every problem is in the report."""
    return _Checker(problem, schedule).run()


def shifts_against(problem: Problem, schedule: Schedule, request_ids: Iterable[str]) -> dict[str, ShiftsAgainst]:
    """request id -> the shifts of `schedule` that are against it. Apart from `validate`, which runs once per candidate
    of a shift: only the screen of a whole schedule asks."""
    checker, requests = _Checker(problem, schedule), {r.id: r for r in problem.requests}
    return {pk: checker.shifts_against(requests[pk]) for pk in request_ids}


def is_valid(problem: Problem, schedule: Schedule) -> bool:
    return validate(problem, schedule).ok


__all__ = [
    "FORCEABLE",
    "PREFERRED_DAYS_SHARE",
    "TARGET_HOURS_HARD_TOLERANCE",
    "WAIVABLE",
    "Code",
    "RequestKind",
    "RequestMeasure",
    "RuleMeasure",
    "ValidationReport",
    "Violation",
    "is_past",
    "is_valid",
    "position_violation",
    "validate",
]
