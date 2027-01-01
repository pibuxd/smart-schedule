"""How many hours of work a location needs on given days, counted from its staffing: also for a month nobody has
arranged yet ("ile godzin pracy potrzeba w lutym", docs/plan.md 89).

The same places the generator would make (`problem_builder._staffing_slots`, checked by a test): the weekday's
staffing, the dates that differ from it, no closed days. A weekday with spare sets of shifts counts with the main
one, which arranging prefers, or with the set the manager chose for the date; `may_take_spare` says where arranging
may still take another. Next to them, what the newest schedules of these days have."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, timedelta
from zoneinfo import ZoneInfo

from apps.scheduling.models import SchedulePeriod, ScheduleVersion, Shift
from apps.staffing.day_staffing import Calendar
from apps.tenancy.models import Location
from engine.problem import shift_bounds


@dataclass
class Sum:
    shifts: int = 0
    hours: float = 0

    def add(self, count: int, length: timedelta) -> None:
        self.shifts += count
        self.hours += count * length.total_seconds() / 3600


@dataclass
class Needed:
    total: Sum = field(default_factory=Sum)
    by_position: dict[str, Sum] = field(default_factory=lambda: defaultdict(Sum))
    by_shift: dict[str, Sum] = field(default_factory=lambda: defaultdict(Sum))
    closed: list[date] = field(default_factory=list)
    different: list[date] = field(default_factory=list)  # days whose staffing differs from the weekday's
    without_hours: set[str] = field(default_factory=set)  # flexible shifts nobody gave hours to: not in the sums
    # Days counted with the main set of shifts where arranging may take a spare one (docs/plan.md 83).
    may_take_spare: list[date] = field(default_factory=list)


@dataclass
class Arranged:
    """The newest schedule of a period, only its shifts on the days asked about."""

    start: date
    end: date
    published: bool
    staffed: Sum = field(default_factory=Sum)
    empty: Sum = field(default_factory=Sum)


def needed(location: Location, first: date, last: date) -> Needed:
    staffing = Calendar(location, first, last)
    result, tz = Needed(closed=sorted(staffing.closed)), ZoneInfo(location.timezone)
    for number in range((last - first).days + 1):
        day = first + timedelta(days=number)
        if day in staffing.closed:
            continue
        if staffing.differs(day):
            result.different.append(day)
        if staffing.arranging_chooses(day):
            result.may_take_spare.append(day)
        for (kind, position), cell in staffing.on(day).items():
            if not cell.count:
                continue
            name = staffing.shift_types[kind].name
            if cell.start is None or cell.end is None or cell.start == cell.end:
                result.without_hours.add(name)
                continue
            begins, ends = shift_bounds(day, cell.start, cell.end, tz)
            length = ends.astimezone(UTC) - begins.astimezone(UTC)
            for part in (result.total, result.by_position[staffing.positions[position].name], result.by_shift[name]):
                part.add(cell.count, length)
    return result


def arranged(location: Location, first: date, last: date) -> Iterable[Arranged]:
    """After "Usuń grafik" the period waits to be arranged again, so what is left of its schedule is not one."""
    periods = (
        SchedulePeriod.objects.for_company(location.company_id)
        .filter(location=location, start__lte=last, end__gte=first)
        .exclude(status=SchedulePeriod.Status.COLLECTING)
        .order_by("start")
    )
    for period in periods:
        versions = ScheduleVersion.objects.for_company(location.company_id).filter(period=period)
        newest = versions.order_by("-number").first()
        if newest is None:
            continue
        found = Arranged(
            max(period.start, first), min(period.end, last), newest.status == ScheduleVersion.Status.PUBLISHED
        )
        shifts = Shift.objects.for_company(location.company_id).filter(version=newest, date__range=(first, last))
        for start, end, person in shifts.values_list("start_at", "end_at", "assignment__employee"):
            (found.staffed if person else found.empty).add(1, end - start)
        yield found
