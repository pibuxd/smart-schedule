"""The scheduling task as plain data: what the solver, validator and scoring all work on. No Django.

The Django layer (`apps.scheduling`, stage 5) reads the database and builds one `Problem`. Everything in here is
immutable and identified by string ids (the database UUIDs as text), so the engine can be tested without a database.

Times: every slot carries timezone-aware start and end. Durations and gaps are always computed in UTC, so a shift
over a daylight-saving change has its real length (22:00–06:00 is 9 h on the last Sunday of October in Warsaw).
Dates (`Slot.date`, availability, weeks, months) are local calendar dates of the location; a shift belongs to the
date it starts on, also when it ends after midnight.
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from functools import cached_property
from types import MappingProxyType
from typing import Any
from zoneinfo import ZoneInfo

from engine.rules_catalog import RULES_BY_CODE, validate_params

DEFAULT_TIMEZONE = "Europe/Warsaw"


class ProblemError(ValueError):
    """The problem description is inconsistent (a bug in the code that built it, not a user mistake)."""


class AvailabilityState(StrEnum):
    CANNOT = "cannot"
    NEUTRAL = "neutral"  # a day without a mark ("mogę"); a row exists only to carry "only these hours"
    PREFER = "prefer"


class RequestType(StrEnum):
    """Text requests after interpretation (stage 10). Polish names in the spec: unikaj_osoby, preferuj_osobe, …"""

    AVOID_PERSON = "avoid_person"
    PREFER_PERSON = "prefer_person"
    SHIFT_TYPE = "shift_type"
    HOURS_LIMIT = "hours_limit"
    DAYS_OFF = "days_off"  # "wolę nie pracować w te dni" (soft; a hard "nie mogę" is marked in the calendar)
    # "chcę pracować": on at least `min_days` of `dates`, with at least `shifts_per_day` shifts on each such day
    # ("albo 12, albo 13 stycznia" = min_days 1; "21 stycznia dwie zmiany pod rząd" = shifts_per_day 2).
    WANT_WORK = "want_work"
    # "najwyżej trzy nocki w tygodniu": at most `max_shifts` shifts (of `shift_type`, if set) in each window.
    SHIFTS_LIMIT = "shifts_limit"
    # "w pierwszym tygodniu chcę wyrobić 30 godzin, najlepiej pod koniec tygodnia": about `target_hours` in each
    # window (same windows as hours_limit; fewer and more both count, or only fewer with `at_least`), preferably
    # on `preferred_dates`.
    HOURS_TARGET = "hours_target"
    # "w trzecim tygodniu stycznia nie chcę być sprzedawcą": for someone with several positions, not on (`avoid`) or
    # only on one of `positions` (ids; a person with the same position in several locations has one id per location).
    POSITION = "position"
    # Added 27.11.2026 (docs/plan.md section 50), all soft like the others:
    # "wolę zaczynać po 10" / "wolę nie pracować od 12 do 14": shifts inside (or, with `avoid`, clear of) the hours
    # `from_time`–`to_time` (either may be open).
    TIME_OF_DAY = "time_of_day"
    # "najwyżej 3 dni z rzędu", "nie więcej niż 2 nocki pod rząd": at most `max_in_row` days in a row with a shift
    # (of `shift_type`, or closing with `closing`).
    DAYS_IN_ROW = "days_in_row"
    # "2 dni wolne pod rząd w każdym tygodniu": a run of `free_in_row` free days in each window.
    DAYS_OFF_IN_ROW = "days_off_in_row"
    # "po nocce dzień wolny": after a shift of `shift_type` (or a closing one) no shift (of `next_shift_type`, if
    # set) on the next `days_after` days.
    REST_AFTER = "rest_after"
    # "wolę Rynek", "nie na Dworcowej": for someone working in several locations, only on (or, with `avoid`, not on)
    # one of `locations`.
    LOCATION = "location"
    # "jeden wolny weekend w miesiącu", "co drugi weekend wolny": at least `free_weekends` free weekends in the
    # period, or in every `of_weekends` weekends in a row.
    FREE_WEEKENDS = "free_weekends"
    # "obojętnie ranki czy popołudnia, byle cały tydzień tak samo": one shift type in each week.
    SAME_SHIFT_TYPE = "same_shift_type"
    # "nie chcę zmian krótszych niż 6 godzin": shifts of at least `min_shift_hours`.
    SHIFT_LENGTH = "shift_length"
    # "nie chcę być sam na zamknięciu": someone else in the location at the same time.
    NOT_ALONE = "not_alone"
    OTHER = "other"  # read by the manager, not scored


class RequestLevel(StrEnum):
    VERY_IMPORTANT = "bardzo_wazne"
    IMPORTANT = "wazne"
    NICE_TO_HAVE = "mile_widziane"


class ManagerPriority(StrEnum):
    LOWER = "lower"
    NORMAL = "normal"
    HIGHER = "higher"


def _freeze(mapping: Mapping[Any, Any] | None) -> Mapping[Any, Any]:
    return MappingProxyType(dict(mapping or {}))


def period_hours(by_month: Mapping[tuple[int, int], float] | None) -> float | None:
    """`Problem.target_hours` or `Problem.max_hours` of the whole period as one number to show."""
    return None if by_month is None else round(sum(by_month.values()), 1)


def local_datetime(day: date, at: time, tz: ZoneInfo) -> datetime:
    """`day` + `at` on the location's wall clock. A time skipped by DST (02:30 in spring) maps to the instant
    an hour later (03:30); a repeated time (02:30 in autumn) is its first occurrence."""
    naive = datetime.combine(day, at)
    aware = naive.replace(tzinfo=tz)
    # Round-trip through UTC to normalise a non-existent wall time to a real instant.
    return aware.astimezone(UTC).astimezone(tz)


def shift_bounds(day: date, start: time, end: time, tz: ZoneInfo | str = DEFAULT_TIMEZONE) -> tuple[datetime, datetime]:
    """Start and end of a shift that begins on `day`. End at or before start means the shift ends the next day."""
    zone = ZoneInfo(tz) if isinstance(tz, str) else tz
    end_day = day + timedelta(days=1) if end <= start else day
    return local_datetime(day, start, zone), local_datetime(end_day, end, zone)


def _require_aware(value: datetime, what: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ProblemError(f"{what} must be timezone-aware")


# Experience levels (EmployeeProfile.experience): only beginners and experienced people count in experience_mix.
BEGINNER, SKILLED, EXPERIENCED = 1, 2, 3


@dataclass(frozen=True)
class Employee:
    """`experience`: BEGINNER, SKILLED (default) or EXPERIENCED."""

    id: str
    name: str
    home_location: str
    positions: frozenset[str]
    max_hours_month: float | None = None  # personal maximum (soft rule personal_max_hours)
    target_hours_month: float | None = None  # soft rule target_hours
    # A target that follows the working time of a job (full, 3/4, half): the hours on the period's days in each month
    # (year, month). It replaces `target_hours_month`, which spreads evenly over the days of a month.
    target_hours_by_month: Mapping[tuple[int, int], float] | None = None
    # Experience level set by the manager (rule experience_mix); the employee never sees it.
    experience: int = SKILLED
    # Levels that differ from `experience` on single positions (position id -> level).
    experience_by_position: Mapping[str, int] = field(default_factory=dict)
    # False for someone switched off (or borrowed from another location) who only keeps the shifts they already
    # have in this problem (pins, past days): the generator gives them nothing new. The validator only words a
    # message with it.
    available: bool = True
    # Other locations where the person also works (the generator may put them there too); `home_location` is the
    # main one.
    extra_locations: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        object.__setattr__(self, "positions", frozenset(self.positions))
        object.__setattr__(self, "experience_by_position", _freeze(self.experience_by_position))
        object.__setattr__(self, "extra_locations", frozenset(self.extra_locations))
        if self.target_hours_by_month is not None:
            object.__setattr__(self, "target_hours_by_month", _freeze(self.target_hours_by_month))

    def works_in(self, location: str) -> bool:
        return location == self.home_location or location in self.extra_locations

    def level(self, position: str) -> int:
        """The experience level that counts when this person works `position`."""
        return self.experience_by_position.get(position, self.experience)


@dataclass(frozen=True)
class Slot:
    """One person needed on one shift: date × shift type × position × place number (`id` is the stable slot key).

    `shift_type` is empty for a shift the manager wrote with hours of its own, outside the location's settings (or when
    the type was deleted since): the rules about kinds of shift leave it alone."""

    id: str
    location: str
    date: date
    shift_type: str
    position: str
    start: datetime
    end: datetime
    shift_name: str = ""
    is_closing: bool = False
    # The staffing asks for an experienced person here. Counted per group (see `experienced_groups`): of the
    # slots of one location, day, shift type and position, as many people must be experienced as slots are marked.
    needs_experienced: bool = False
    # The day has several equivalent sets of shifts and this place belongs to set `staffing_set` (1 = the main one):
    # it is needed only when the day uses that set. 0 = always needed. Only the generator sees such slots; it picks
    # one set for each day and `Problem.with_sets` leaves the slots of that set.
    staffing_set: int = 0
    # The stable slot key when `id` differs from it (the same place in several sets of a day has several ids).
    place_key: str = ""
    # What chooses between the variants when it is not the whole day: a group of shifts whose hours move together
    # ("Ułóż z widełkami", `engine.flex`). Only the generator sees it, like `staffing_set`.
    choice: str = ""

    @property
    def set_key(self) -> tuple[str, date | str]:
        """What `staffing_set` is chosen for: the day of the location, or a group of shifts of it (`choice`)."""
        return (self.location, self.choice or self.date)

    @property
    def key(self) -> str:
        return self.place_key or self.id

    def matches_pair(self, other: Slot, *, avoid: bool) -> bool:
        if self.location != other.location:
            return False
        if avoid:
            return self.start_utc < other.end_utc and other.start_utc < self.end_utc
        return (self.date, self.shift_type, self.start_utc, self.end_utc) == (
            other.date,
            other.shift_type,
            other.start_utc,
            other.end_utc,
        )

    def __post_init__(self) -> None:
        _require_aware(self.start, f"Slot {self.id} start")
        _require_aware(self.end, f"Slot {self.id} end")
        if self.end_utc <= self.start_utc:
            raise ProblemError(f"Slot {self.id} ends before it starts")

    @cached_property
    def start_utc(self) -> datetime:
        return self.start.astimezone(UTC)

    @cached_property
    def end_utc(self) -> datetime:
        return self.end.astimezone(UTC)

    @cached_property
    def hours(self) -> float:
        return (self.end_utc - self.start_utc).total_seconds() / 3600


@dataclass(frozen=True)
class ExternalShift:
    """A shift the employee already has outside this problem (previous period, another location's published
    schedule). It is fixed: it only counts for overlaps, rest and hours in a day."""

    employee: str
    date: date
    start: datetime
    end: datetime
    label: str = ""

    def __post_init__(self) -> None:
        _require_aware(self.start, "External shift start")
        _require_aware(self.end, "External shift end")
        if self.end_utc <= self.start_utc:
            raise ProblemError("External shift ends before it starts")

    @property
    def start_utc(self) -> datetime:
        return self.start.astimezone(UTC)

    @property
    def end_utc(self) -> datetime:
        return self.end.astimezone(UTC)


@dataclass(frozen=True)
class Availability:
    """An employee's mark for one day. Without hours it covers every shift that starts that day.

    "cannot" is always the whole day (Piotr, 25.11.2026: no "nie mogę" in some hours; people mark the hours they
    can instead). "prefer" and "neutral" may have hours (`from_time`/`to_time`, either may be open) on that day's
    wall clock, meaning "I can only in these hours"; an end at or before the start means the next morning (e.g.
    22:00-06:00 for a night shift). A shift that fits inside the window gets that state, any other shift of that
    day counts as "cannot". No entry for a day means "neutral" (nothing submitted).

    A second window (`from_time_2`/`to_time_2`, both set) works the same way: "I can 6-10 or 16-22" fits a shift
    inside either window. `one_shift` ("albo") means at most one shift that day, in one of the windows; without it
    ("lub") the person may get a shift in each.
    """

    employee: str
    date: date
    state: AvailabilityState
    from_time: time | None = None
    to_time: time | None = None
    from_time_2: time | None = None
    to_time_2: time | None = None
    one_shift: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "state", AvailabilityState(self.state))
        if self.state == AvailabilityState.CANNOT and (self.has_hours or self.from_time_2 is not None):
            raise ProblemError("Cannot is marked for the whole day, without hours")
        if self.from_time is not None and self.from_time == self.to_time:
            raise ProblemError("Availability hours must not start and end at the same time")
        if (self.from_time_2 is None) != (self.to_time_2 is None) or (
            self.from_time_2 is not None and self.from_time_2 == self.to_time_2
        ):
            raise ProblemError("A second availability window needs a start and a different end")
        if self.from_time_2 is not None and self.from_time is None and self.to_time is None:
            raise ProblemError("A second availability window needs a first one")

    @property
    def has_hours(self) -> bool:
        return self.from_time is not None or self.to_time is not None


@dataclass(frozen=True)
class Request:
    """A text request after interpretation. Requests rejected by the manager are not passed in at all."""

    id: str
    employee: str
    type: RequestType
    level: RequestLevel = RequestLevel.IMPORTANT
    manager_priority: ManagerPriority = ManagerPriority.NORMAL
    dates: frozenset[date] = frozenset()  # empty = the whole period
    subject_employee: str | None = None  # avoid_person / prefer_person
    # shift_type; optional restriction for want_work, shifts_limit and avoid_person / prefer_person ("nie razem
    # na zamknięciu": only shifts of this type count)
    shift_type: str | None = None
    # shift_type / position / location / time_of_day: True = "not this one", False = "only this one"
    avoid: bool = False
    positions: frozenset[str] = frozenset()  # position: the position (its ids in every location of the person)
    locations: frozenset[str] = frozenset()  # location: the location ids
    # Only shifts that close the location count ("zamknięcia"), like `shift_type` (both may be set).
    closing: bool = False
    # avoid_person / prefer_person: whole days in any location instead of shifts ("nie w te same dni co Marek",
    # "te same dni wolne co Kasia").
    same_day: bool = False
    # time_of_day: the hours on the location's wall clock; an end at or before the start is the next morning.
    from_time: time | None = None
    to_time: time | None = None
    max_in_row: int | None = None  # days_in_row
    free_in_row: int | None = None  # days_off_in_row
    days_after: int = 1  # rest_after
    next_shift_type: str | None = None  # rest_after: only this shift is unwelcome after (None = any shift)
    free_weekends: int | None = None  # free_weekends
    of_weekends: int = 0  # free_weekends: in every this many weekends in a row (0 = in the period)
    # free_weekends: only this day of the weekend has to be free (5 = Saturday, 6 = Sunday: "co druga niedziela
    # wolna"); None = both days.
    weekend_day: int | None = None
    min_shift_hours: float | None = None  # shift_length
    max_hours: float | None = None  # hours_limit, over the dates of the request (or the whole period)
    max_shifts: int | None = None  # shifts_limit, in each window (same windows as hours_limit)
    target_hours: float | None = None  # hours_target, in each window (same windows as hours_limit)
    at_least: bool = False  # hours_target: "co najmniej 30 godzin", more hours are fine
    # hours_target: the days the hours should rather fall on ("najlepiej pod koniec tygodnia"); empty = any day.
    preferred_dates: frozenset[date] = frozenset()
    min_days: int | None = None  # want_work: how many of `dates` (None = all of them)
    shifts_per_day: int = 1  # want_work: shifts wanted on each of those days
    summary: str = ""
    # True for a manager's instruction about `employee` ("Ania nie z Kasią"). It counts with the manager's
    # rules, not with employee requests; `rank` is its place on the manager's list (1 = most important).
    by_manager: bool = False
    rank: int = 1
    weekly_hours: bool = False  # hours_limit / shifts_limit / hours_target counted in each week (Monday–Sunday)
    daily_hours: bool = False  # hours_limit / shifts_limit / hours_target counted on each day (wins over weekly)
    # A daily or weekly limit or target: days with one of their own ("najwyżej 3 zmiany w tygodniu, ale w ostatnim
    # nawet 6"), filled in by `with_exceptions`. A day or week with only such days is not counted here.
    excepted: frozenset[date] = frozenset()
    # The location the request belongs to (its period's, or the instruction's). None: a request for a month or a
    # lasting one, about the person wherever they work; it counts in their main location in this problem.
    location: str | None = None

    def windows(self, problem: Problem) -> list[tuple[date, date]]:
        """Inclusive bounds a limit is counted in: each day, each Monday–Sunday week, or the whole period; without
        the days and weeks that have a limit of their own (`excepted`)."""
        if self.daily_hours:
            result = []
            day = problem.period_start
            while day <= problem.period_end:
                if self.covers(day) and day not in self.excepted:
                    result.append((day, day))
                day += timedelta(days=1)
            return result
        if not self.weekly_hours:
            return [(problem.period_start, problem.period_end)]
        monday = problem.period_start - timedelta(days=problem.period_start.weekday())
        result = []
        while monday <= problem.period_end:
            sunday = monday + timedelta(days=6)
            if (not self.dates or any(monday <= day <= sunday for day in self.dates)) and not self._is_excepted(
                max(monday, problem.period_start), min(sunday, problem.period_end)
            ):
                result.append((monday, sunday))
            monday += timedelta(days=7)
        return result

    def _is_excepted(self, first: date, last: date) -> bool:
        days = {first + timedelta(days=n) for n in range((last - first).days + 1)}
        counted = {day for day in days if self.covers(day)}
        return bool(counted) and counted <= self.excepted

    def _makes_exception_to(self, other: Request) -> bool:
        """Whether this limit (target) takes the place of `other` on its days: the same person, who said it and what
        is counted, for fewer days. In a week also one number for those days together."""
        same = ("employee", "type", "by_manager", "shift_type", "closing")
        return (
            bool(self.dates)
            and (not other.dates or self.dates < other.dates)
            and all(getattr(self, name) == getattr(other, name) for name in same)
            and (not self.by_manager or self.location == other.location)
            and (self.daily_hours if other.daily_hours else other.weekly_hours and not self.daily_hours)
        )

    def _external(self, problem: Problem, first: date, last: date) -> list[ExternalShift]:
        return [
            shift
            for shift in problem.external_shifts
            if shift.employee == self.employee and first <= shift.date <= last and self.covers(shift.date)
        ]

    def hour_windows(self, problem: Problem) -> list[tuple[date, date, int]]:
        """Inclusive bounds and minutes already worked elsewhere (other locations, other periods) counted toward
        this limit."""

        def minutes(first: date, last: date) -> int:
            return sum(
                round((s.end_utc - s.start_utc).total_seconds() / 60) for s in self._external(problem, first, last)
            )

        return [(first, last, minutes(first, last)) for first, last in self.windows(problem)]

    def shift_windows(self, problem: Problem) -> list[tuple[date, date, int]]:
        """shifts_limit: inclusive bounds and shifts already worked elsewhere in them. Shift types belong to one
        location and shifts elsewhere do not say whether they close, so with a `shift_type` or `closing` shifts
        elsewhere never count."""
        return [
            (first, last, 0 if not self.any_shift else len(self._external(problem, first, last)))
            for first, last in self.windows(problem)
        ]

    def target_windows(self, problem: Problem) -> list[tuple[date, date, int, int]]:
        """hours_target: (first day, last day, target minutes, minutes already worked elsewhere) of each window.

        Only the window's days inside the period count: a week cut by the start or the end of the period gets the
        part of the target its days there carry (3 of 7 days: 3/7 of it), and shifts elsewhere count on those days
        only. Each period then keeps its own part of the week, also when the period next to it has no schedule."""
        result = []
        for first, last in self.windows(problem):
            days = [first + timedelta(days=n) for n in range((last - first).days + 1)]
            covered = [day for day in days if self.covers(day)]
            inside = [day for day in covered if problem.period_start <= day <= problem.period_end]
            if not inside or not self.target_hours or self.target_hours <= 0:
                continue
            target = round(self.target_hours * 60 * len(inside) / len(covered))
            start, end = inside[0], inside[-1]
            elsewhere = sum(
                round((s.end_utc - s.start_utc).total_seconds() / 60) for s in self._external(problem, start, end)
            )
            result.append((start, end, target, elsewhere))
        return result

    def counts_slot(self, slot: Slot) -> bool:
        """A shift this request is about: on its days and, when it names a shift type (or closing), of that type."""
        return (
            self.covers(slot.date)
            and (self.shift_type is None or slot.shift_type == self.shift_type)
            and (not self.closing or slot.is_closing)
        )

    def unwelcome_after(self, slot: Slot) -> bool:
        """rest_after: a shift that should not come in the days after (of `next_shift_type`, or any)."""
        return self.next_shift_type is None or slot.shift_type == self.next_shift_type

    @property
    def any_shift(self) -> bool:
        """Every shift counts (no shift type, not only closings): shifts outside the problem count too."""
        return self.shift_type is None and not self.closing

    def count_windows(self, problem: Problem) -> list[tuple[list[date], int]]:
        """want_work, and days_off with `min_days`: (the request's days in the window, how many of them are needed)
        for each window. Without a weekly window: one window of all the days, `wanted_days()` of them. In each week
        only the days inside the period count, and a week cut by the period needs its share of `min_days`
        (rounded; a window that needs none is left out)."""
        if not self.dates:
            return []
        if not self.weekly_hours:
            return [(sorted(self.dates), self.wanted_days())]
        result = []
        for first, last in self.windows(problem):
            covered = sorted(d for d in self.dates if first <= d <= last)
            inside = [d for d in covered if problem.period_start <= d <= problem.period_end]
            if not inside:
                continue
            wanted = min(self.min_days or len(covered), len(covered))
            need = min(len(inside), round(wanted * len(inside) / len(covered)))
            if need > 0:
                result.append((inside, need))
        return result

    def days_off_windows(self, problem: Problem) -> list[list[date]]:
        """days_off_in_row: the days of each window (the period, or each Monday–Sunday week) inside the period and on
        the request's days; windows shorter than the run asked for are left out."""
        if not self.weekly_hours:
            bounds = [(problem.period_start, problem.period_end)]
        else:
            monday = problem.period_start - timedelta(days=problem.period_start.weekday())
            bounds = []
            while monday <= problem.period_end:
                bounds.append((monday, monday + timedelta(days=6)))
                monday += timedelta(days=7)
        result = []
        for first, last in bounds:
            days = []
            day = max(first, problem.period_start)
            while day <= min(last, problem.period_end):
                if self.covers(day):
                    days.append(day)
                day += timedelta(days=1)
            if len(days) >= (self.free_in_row or 1):
                result.append(days)
        return result

    def weekend_days(self, saturday: date) -> list[date]:
        """free_weekends: the days of the weekend of this Saturday that have to be free."""
        days = [saturday, saturday + timedelta(days=1)]
        return days if self.weekend_day is None else [d for d in days if d.weekday() == self.weekend_day]

    def weekend_groups(self, problem: Problem) -> list[tuple[list[date], int]]:
        """free_weekends: (the Saturdays of a group of weekends, how many of them should be free). A weekend belongs
        to the period when its Saturday or Sunday does. With `of_weekends` = K: every K weekends in a row that
        include one of the period, the K − 1 weekends before the period too (known from shifts outside it)."""
        first = problem.period_start - timedelta(days=(problem.period_start.weekday() - 5) % 7)
        if self.weekend_days(first)[-1] < problem.period_start:
            first += timedelta(days=7)  # the Sunday before the period start is not in it
        inside = []
        saturday = first
        while self.weekend_days(saturday)[0] <= problem.period_end:
            inside.append(saturday)
            saturday += timedelta(days=7)
        wanted = self.free_weekends or 1
        if not inside:
            return []
        if self.of_weekends < 2:
            return [(inside, min(wanted, len(inside)))]
        size = self.of_weekends
        before = [inside[0] - timedelta(days=7 * k) for k in range(size - 1, 0, -1)]
        weekends = before + inside
        return [
            (weekends[i : i + size], min(wanted, size))
            for i in range(len(weekends) - size + 1)
            if weekends[i + size - 1] >= inside[0]
        ]

    def wrong_hours(self, problem: Problem, slot: Slot) -> bool:
        """time_of_day: the shift is not what the person asked for. Without `avoid` it starts before `from_time`
        or ends after `to_time` (the next morning when `to_time` is not after `from_time`); with `avoid` it
        overlaps those hours on its day, the day before or the day after."""
        if self.avoid:
            for offset in (-1, 0, 1):
                start, end = problem.window_on(slot.date + timedelta(days=offset), self.from_time, self.to_time)
                if slot.start_utc < end and start < slot.end_utc:
                    return True
            return False
        tz = problem.tz
        if self.from_time is not None and slot.start_utc < local_datetime(slot.date, self.from_time, tz):
            return True
        if self.to_time is not None:
            overnight = self.from_time is not None and self.to_time <= self.from_time
            last = local_datetime(slot.date + timedelta(days=1 if overnight else 0), self.to_time, tz)
            if slot.end_utc > last:
                return True
        return False

    def __post_init__(self) -> None:
        object.__setattr__(self, "type", RequestType(self.type))
        object.__setattr__(self, "level", RequestLevel(self.level))
        object.__setattr__(self, "manager_priority", ManagerPriority(self.manager_priority))
        object.__setattr__(self, "dates", frozenset(self.dates))
        object.__setattr__(self, "positions", frozenset(self.positions))
        object.__setattr__(self, "locations", frozenset(self.locations))
        object.__setattr__(self, "preferred_dates", frozenset(self.preferred_dates))

    def covers(self, day: date) -> bool:
        return not self.dates or day in self.dates

    def wanted_days(self) -> int:
        """want_work: how many of the request's days should be worked (at least 1, at most all of them)."""
        return max(1, min(self.min_days or len(self.dates), len(self.dates)))


COUNTED_TYPES = (RequestType.HOURS_LIMIT, RequestType.SHIFTS_LIMIT, RequestType.HOURS_TARGET)


def with_exceptions(requests: list[Request]) -> list[Request]:
    """The requests with `excepted` filled in: a number for one week stands instead of the general one there, whether
    it is higher or lower. Until 25.12.2026 both counted, so the lower one always won."""
    limits = [r for r in requests if r.type in COUNTED_TYPES]
    result = []
    for request in requests:
        days = [r.dates for r in limits if r._makes_exception_to(request)] if request.type in COUNTED_TYPES else []
        result.append(replace(request, excepted=frozenset().union(*days)) if days else request)
    return result


@dataclass(frozen=True)
class RuleConfig:
    """A catalog rule switched on for one location (group settings already resolved by the Django layer).

    `rank` is the place on the location's list (1 = most important); only the order matters.
    """

    code: str
    location: str
    rank: int
    hard: bool = False
    params: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.code not in RULES_BY_CODE:
            raise ProblemError(f"Unknown rule code: {self.code}")
        problems = validate_params(self.code, dict(self.params))
        if problems:
            raise ProblemError(f"Rule {self.code}: {', '.join(problems)}")
        merged = {**RULES_BY_CODE[self.code].params, **dict(self.params)}
        object.__setattr__(self, "params", _freeze(merged))


def default_level_weights() -> dict[str, float]:
    """Same defaults as `apps.rules.models.default_level_weights` (kept in sync by a test)."""
    return {
        "bardzo_wazne": 9.0,
        "wazne": 3.0,
        "mile_widziane": 1.0,
        "manager_higher": 2.0,
        "manager_lower": 0.5,
        # One person's text requests weigh at most this much together (one "bardzo ważne" plus one "ważne"):
        # someone who calls everything very important only spreads the same voice thinner.
        "employee_budget": 12.0,
    }


@dataclass(frozen=True)
class WeightProfile:
    manager_share: float = 0.8
    level_weights: Mapping[str, float] = field(default_factory=default_level_weights)
    rank_decay: float = 0.75
    # Cost of changing one published assignment, in points of the 0–100 combined score.
    stability_penalty: float = 5.0

    def __post_init__(self) -> None:
        object.__setattr__(self, "level_weights", _freeze({**default_level_weights(), **dict(self.level_weights)}))
        if not 0 <= self.manager_share <= 1:
            raise ProblemError("manager_share must be between 0 and 1")
        if not 0 < self.rank_decay <= 1:
            raise ProblemError("rank_decay must be in (0, 1]")

    def rule_weight(self, place: int) -> float:
        """Weight of the soft rule at `place` (1-based) among a location's soft rules."""
        return self.rank_decay ** (place - 1)

    def request_weight(self, level: RequestLevel, priority: ManagerPriority = ManagerPriority.NORMAL) -> float:
        weight = self.level_weights[str(level)]
        if priority == ManagerPriority.HIGHER:
            weight *= self.level_weights["manager_higher"]
        elif priority == ManagerPriority.LOWER:
            weight *= self.level_weights["manager_lower"]
        return weight

    def request_scales(self, levels_by_employee: Mapping[str, list[RequestLevel]]) -> dict[str, float]:
        """employee -> factor (0–1] that keeps the sum of their request weights within `employee_budget`."""
        budget = self.level_weights["employee_budget"]
        scales = {}
        for employee, levels in levels_by_employee.items():
            total = sum(self.level_weights[str(level)] for level in levels)
            scales[employee] = min(1.0, budget / total) if total > 0 and budget > 0 else 1.0
        return scales


@dataclass(frozen=True)
class Problem:
    """Everything needed to build or check the schedule of one period (one location or a whole group)."""

    period_start: date
    period_end: date  # inclusive
    employees: tuple[Employee, ...]
    slots: tuple[Slot, ...]
    availability: tuple[Availability, ...] = ()
    rules: tuple[RuleConfig, ...] = ()
    requests: tuple[Request, ...] = ()
    weights: WeightProfile = field(default_factory=WeightProfile)
    timezone: str = DEFAULT_TIMEZONE
    # slot id -> employee id that the manager pinned there, or None for a slot the manager keeps empty on purpose.
    pinned: Mapping[str, str | None] = field(default_factory=dict)
    # The published schedule being replaced (slot id -> employee id or None for a hole), for stability and freezing.
    published: Mapping[str, str | None] = field(default_factory=dict)
    # Slots dated before this day keep their published assignment (days that have passed), and so do the slots of
    # that day in `started` (their shifts have already begun).
    frozen_before: date | None = None
    started: frozenset[str] = frozenset()
    # slot id -> employee id the manager put there knowingly against a hard rule ("nie mogę", another shift at
    # that time, a "no exceptions" rule), or None where they left a hole knowingly (nobody responsible at closing).
    # While it stays so, the validator reports those problems as `waived` instead of `hard`, and the solver leaves
    # the slot alone when it is pinned or a day that passed.
    forced: Mapping[str, str | None] = field(default_factory=dict)
    external_shifts: tuple[ExternalShift, ...] = ()
    # Display names for messages (position id -> name); ids are used where a name is missing.
    position_names: Mapping[str, str] = field(default_factory=dict)
    # (location, day) -> the set of shifts to use there when it leaves no more holes than another (`Slot.staffing_set`);
    # days with several sets that are missing here prefer the lowest number, the main set.
    preferred_sets: Mapping[tuple[str, date], int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("employees", "slots", "availability", "rules", "requests", "external_shifts"):
            object.__setattr__(self, name, tuple(getattr(self, name)))
        object.__setattr__(self, "pinned", _freeze(self.pinned))
        object.__setattr__(self, "published", _freeze(self.published))
        object.__setattr__(self, "forced", _freeze(self.forced))
        object.__setattr__(self, "started", frozenset(self.started))
        object.__setattr__(self, "position_names", _freeze(self.position_names))
        object.__setattr__(self, "preferred_sets", _freeze(self.preferred_sets))
        self._check()

    def _check(self) -> None:
        if self.period_end < self.period_start:
            raise ProblemError("Period ends before it starts")
        ZoneInfo(self.timezone)
        if len(self.employee_by_id) != len(self.employees):
            raise ProblemError("Duplicate employee id")
        if len(self.slot_by_id) != len(self.slots):
            raise ProblemError("Duplicate slot id")
        for slot in self.slots:
            if not self.period_start <= slot.date <= self.period_end:
                raise ProblemError(f"Slot {slot.id} is outside the period")
        known = self.employee_by_id
        for item in (*self.availability, *self.external_shifts):
            if item.employee not in known:
                raise ProblemError(f"Unknown employee {item.employee}")
        if len({(a.employee, a.date) for a in self.availability}) != len(self.availability):
            raise ProblemError("More than one availability entry for an employee and day")
        for request in self.requests:
            if request.employee not in known:
                raise ProblemError(f"Request {request.id}: unknown employee")
            if request.subject_employee is not None and request.subject_employee not in known:
                raise ProblemError(f"Request {request.id}: unknown subject employee")
        if len({(r.location, r.code) for r in self.rules}) != len(self.rules):
            raise ProblemError("A rule is configured twice for one location")
        for slot_id, employee_id in self.pinned.items():
            if slot_id not in self.slot_by_id or (employee_id is not None and employee_id not in known):
                raise ProblemError(f"Pin on {slot_id} refers to an unknown slot or employee")
        for slot_id, employee_id in self.forced.items():
            if slot_id not in self.slot_by_id or (employee_id is not None and employee_id not in known):
                raise ProblemError(f"Forced assignment on {slot_id} refers to an unknown slot or employee")

        decided = {*self.pinned, *self.forced, *self.started}
        if any(s.staffing_set and s.id in decided for s in self.slots):
            raise ProblemError("A day with a decided shift cannot choose between sets of shifts")
        for day, number in self.preferred_sets.items():
            if number not in self.day_sets.get(day, ()):
                raise ProblemError(f"Preferred set {number} is not a set of {day}")

    @cached_property
    def day_sets(self) -> Mapping[tuple[str, date], tuple[int, ...]]:
        """(location, day) -> the numbers of the sets of shifts to choose from (only days with a choice)."""
        sets: dict[tuple[str, date], set[int]] = defaultdict(set)
        for slot in self.slots:
            if slot.staffing_set:
                sets[slot.set_key].add(slot.staffing_set)
        ordered = sorted(sets.items(), key=lambda item: (item[0][0], str(item[0][1])))
        return _freeze({day: tuple(sorted(numbers)) for day, numbers in ordered})

    def preferred_set(self, day: tuple[str, date]) -> int:
        return self.preferred_sets.get(day, self.day_sets[day][0])

    def with_sets(self, chosen: Mapping[tuple[str, date], int]) -> Problem:
        """The problem once every day uses one set of shifts (`chosen`, or the preferred one): what the validator, the
        scores and the saved schedule are about."""
        if not self.day_sets:
            return self
        used = {day: chosen.get(day, self.preferred_set(day)) for day in self.day_sets}
        slots = tuple(
            replace(s, id=s.key, place_key="", staffing_set=0, choice="") if s.staffing_set else s
            for s in self.slots
            if not s.staffing_set or used[s.set_key] == s.staffing_set
        )
        ids = {s.id for s in slots}
        published = {key: employee for key, employee in self.published.items() if key in ids}
        return replace(self, slots=slots, published=published, preferred_sets={})

    def with_hours(self, moved: Mapping[str, tuple[datetime, datetime]]) -> Problem:
        """The problem with other hours on some places (`SolveResult.moved`: slot id -> start and end)."""
        if not moved:
            return self
        slots = tuple(replace(s, start=moved[s.id][0], end=moved[s.id][1]) if s.id in moved else s for s in self.slots)
        return replace(self, slots=slots)

    @cached_property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @cached_property
    def employee_by_id(self) -> Mapping[str, Employee]:
        return _freeze({e.id: e for e in self.employees})

    @cached_property
    def slot_by_id(self) -> Mapping[str, Slot]:
        return _freeze({s.id: s for s in self.slots})

    @cached_property
    def availability_by_key(self) -> Mapping[tuple[str, date], Availability]:
        return _freeze({(a.employee, a.date): a for a in self.availability})

    @cached_property
    def slot_locations(self) -> frozenset[str]:
        return frozenset(s.location for s in self.slots)

    def main_location(self, employee_id: str) -> str:
        """Where a person's calendar marks and month requests count in this problem: their main location if it is
        here, else the first of their extra locations that is here, else their main location."""
        employee = self.employee_by_id[employee_id]
        here = self.slot_locations
        if employee.home_location in here:
            return employee.home_location
        return next((loc for loc in sorted(employee.extra_locations) if loc in here), employee.home_location)

    def wanted_shifts(self, employee_id: str, *, by_manager_only: bool = False) -> dict[date, int]:
        """Days on which the person (or the manager about them) asked for more than one shift -> how many."""
        result: dict[date, int] = {}
        for request in self.requests:
            if request.employee != employee_id or request.type != RequestType.WANT_WORK or request.shifts_per_day < 2:
                continue
            if by_manager_only and not request.by_manager:
                continue
            for day in request.dates:
                result[day] = max(result.get(day, 1), request.shifts_per_day)
        return result

    def request_location(self, request: Request) -> str:
        return request.location or self.main_location(request.employee)

    def minutes_elsewhere(self, employee_id: str, first: date, last: date) -> dict[tuple[int, int], int]:
        """Minutes of the person's shifts in other locations and periods (`external_shifts`), per calendar month,
        for shifts starting between `first` and `last`."""
        result: dict[tuple[int, int], int] = defaultdict(int)
        for shift in self.external_shifts:
            if shift.employee == employee_id and first <= shift.date <= last:
                result[(shift.date.year, shift.date.month)] += round(
                    (shift.end_utc - shift.start_utc).total_seconds() / 60
                )
        return result

    @cached_property
    def month_shares(self) -> Mapping[tuple[int, int], float]:
        """Part of each calendar month the period covers (1.0 for a whole month)."""
        covered: dict[tuple[int, int], int] = defaultdict(int)
        day = self.period_start
        while day <= self.period_end:
            covered[(day.year, day.month)] += 1
            day += timedelta(days=1)
        return _freeze({(y, m): n / calendar.monthrange(y, m)[1] for (y, m), n in covered.items()})

    def target_hours(self, employee: Employee) -> dict[tuple[int, int], float] | None:
        """The person's target on the days of this period, per calendar month (None: no target)."""
        if employee.target_hours_by_month is not None:
            return {month: employee.target_hours_by_month.get(month, 0.0) for month in self.month_shares}
        if employee.target_hours_month is None:
            return None
        return {month: employee.target_hours_month * share for month, share in self.month_shares.items()}

    def max_hours(self, employee: Employee) -> dict[tuple[int, int], float] | None:
        """The person's maximum on the days of this period, per calendar month (None: no maximum)."""
        if employee.max_hours_month is None:
            return None
        return {month: employee.max_hours_month * share for month, share in self.month_shares.items()}

    @cached_property
    def locations(self) -> tuple[str, ...]:
        return tuple(sorted({s.location for s in self.slots} | {e.home_location for e in self.employees}))

    def has_passed(self, slot: Slot) -> bool:
        """The day of this shift is over or the shift has started: who works it is a fact, not a plan."""
        return slot.id in self.started or (self.frozen_before is not None and slot.date < self.frozen_before)

    @cached_property
    def experienced_groups(self) -> tuple[tuple[Slot, ...], ...]:
        """Slots of one location, day, shift type and position where the staffing asks for experienced people."""
        groups: dict[tuple[str, date, str, str, int, str], list[Slot]] = {}
        for slot in self.slots:
            key = (slot.location, slot.date, slot.shift_type, slot.position, slot.staffing_set, slot.choice)
            groups.setdefault(key, []).append(slot)
        return tuple(tuple(g) for g in groups.values() if any(s.needs_experienced for s in g))

    def rules_for(self, location: str) -> tuple[RuleConfig, ...]:
        return tuple(sorted((r for r in self.rules if r.location == location), key=lambda r: r.rank))

    def availability_window(self, entry: Availability) -> tuple[datetime, datetime]:
        """The (first) covered window of an availability entry as real instants (UTC)."""
        return self._window(entry.date, entry.from_time, entry.to_time)

    def availability_windows(self, entry: Availability) -> list[tuple[datetime, datetime]]:
        """Every covered window of an entry (one or two) as real instants (UTC)."""
        windows = [self.availability_window(entry)]
        if entry.from_time_2 is not None:
            windows.append(self._window(entry.date, entry.from_time_2, entry.to_time_2))
        return windows

    def window_on(self, day: date, start_time: time | None, end_time: time | None) -> tuple[datetime, datetime]:
        """Hours of a day as real instants (UTC): None = from the start / to the end of the day; an end at or before
        the start is the next morning."""
        return self._window(day, start_time, end_time)

    def _window(self, day: date, start_time: time | None, end_time: time | None) -> tuple[datetime, datetime]:
        start = local_datetime(day, start_time or time(0), self.tz)
        if end_time is None:
            end = local_datetime(day + timedelta(days=1), time(0), self.tz)
        elif end_time <= (start_time or time(0)):  # ends the next morning
            end = local_datetime(day + timedelta(days=1), end_time, self.tz)
        else:
            end = local_datetime(day, end_time, self.tz)
        return start.astimezone(UTC), end.astimezone(UTC)

    @cached_property
    def prefer_days(self) -> Mapping[str, int]:
        """How many days of the period each person marked "chętnie" (only people with such days, by id)."""
        days: dict[str, int] = {}
        for entry in self.availability:
            if entry.state == AvailabilityState.PREFER and self.period_start <= entry.date <= self.period_end:
                days[entry.employee] = days.get(entry.employee, 0) + 1
        return _freeze(dict(sorted(days.items())))

    def one_shift_days(self) -> list[Availability]:
        """Entries marked "albo": at most one shift that day."""
        return [a for a in self.availability if a.one_shift and a.state != AvailabilityState.CANNOT]

    def availability_for(self, employee_id: str, slot: Slot) -> AvailabilityState:
        """The availability state that applies to `employee_id` working `slot` (NEUTRAL when none applies)."""
        entry = self.availability_by_key.get((employee_id, slot.date))
        if entry is None:
            return AvailabilityState.NEUTRAL
        if not entry.has_hours:
            return entry.state
        windows = self.availability_windows(entry)  # "prefer" / "neutral": cannot has no hours
        fits = any(start <= slot.start_utc and slot.end_utc <= end for start, end in windows)
        return entry.state if fits else AvailabilityState.CANNOT


Schedule = Mapping[str, str | None]
"""A schedule: slot id -> employee id, or None (or a missing key) for an unfilled slot."""
