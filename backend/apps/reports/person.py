"""Statistics of one person for their manager: the window that opens from "Pracownicy" (docs/plan.md, section 114).

What counts: published shifts that have ended, in the locations the asking manager runs, as in "Godziny". Hours and pay
come from the same functions as there (`worked_hours`, `PayRules`), so the two never disagree. Everything is counted
when asked for; nothing is saved, compared between people or read by the generator.
"""

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from django.db.models import Count, F, Min, Sum
from django.utils import timezone
from ninja import Schema
from ninja.errors import HttpError

from apps.core.names import by_surname
from apps.pay.services import Pay, PayRules
from apps.reports.counting import WeekHoursOut, published_shifts, rounded_days, staffed_assignments, weeks_between
from apps.scheduling.models import Assignment, AssignmentEvent, ScheduleVersion
from apps.staffing.models import EmployeeProfile, works_in_q
from apps.tenancy.context import TenantContext
from apps.worktime.services import local_time, worked_hours

# The days the statistics are about, today included.
STATS_DAYS = 90
# One shift says nothing about what is usual.
USUAL_FROM = 2


class PositionWorkedOut(Schema):
    name: str
    shifts: int
    hours: float


class UsualHoursOut(Schema):
    """The hours of a shift the person worked most often ("06:00"–"14:00")."""

    start_time: str
    end_time: str
    shifts: int


class CompanionOut(Schema):
    """Who was on a shift in the same place at the same time most often."""

    employee_id: UUID
    name: str
    shifts: int


class NextShiftOut(Schema):
    date: date
    start_time: str
    end_time: str
    location_name: str
    position_name: str


class PersonStatsOut(Schema):
    date_from: date
    date_to: date
    shifts: int
    hours: float
    # Of the hours: above the schedule (approved overtime) and below it (shorter shifts), both >= 0.
    longer: float
    shorter: float
    # Złoty before tax with the supplements, as in "Godziny"; None when no shift had a rate.
    pay: float | None
    supplements_pay: float | None
    # `pay` for one of the hours that have a rate.
    pay_per_hour: float | None
    unpriced_hours: float
    # Also worked these days in locations the asking manager does not run: nothing here counts them.
    elsewhere: bool
    # What the shifts were for, most hours first; a position of the same name in two locations is one.
    positions: list[PositionWorkedOut]
    # Every week of the 90 days; the first and the last one may be cut. They add up to `hours`.
    weeks: list[WeekHoursOut]
    # Shifts on Mondays, Tuesdays, …, Sundays.
    by_weekday: list[int]
    usual_hours: UsualHoursOut | None
    companion: CompanionOut | None
    # Weekends with a shift on Saturday or Sunday, of all since the person's first shift.
    weekends_worked: int
    weekends: int
    # Most days in a row with a shift.
    longest_streak: int
    # Shifts given to somebody else and taken over from somebody else ("Oddane zmiany").
    given_away: int
    taken_over: int
    # From the first shift ever, not only these 90 days.
    first_day: date | None
    all_shifts: int
    all_hours: float
    next_shift: NextShiftOut | None


def person_stats(ctx: TenantContext, profile: EmployeeProfile, now: datetime | None = None) -> PersonStatsOut:
    """The statistics of somebody who works in a location the asking manager runs; 403 for any other manager."""
    ctx.require_manager()
    locations = list(ctx.managed_locations())
    if profile.removed_at is not None:
        raise HttpError(404, "Nie znaleziono.")
    if not ctx.qs(EmployeeProfile).filter(works_in_q(locations), pk=profile.pk).exists():
        raise HttpError(403, "Statystyki widzi tylko kierownik lokalu, w którym ta osoba pracuje.")
    now = now or timezone.now()
    today = timezone.localdate(now)
    first, nxt = today - timedelta(days=STATS_DAYS - 1), today + timedelta(days=1)
    own = published_shifts(ctx, locations).filter(employee=profile)
    ended = own.filter(shift__end_at__lte=now)
    rows = list(staffed_assignments(ctx, locations, first, nxt).filter(employee=profile, shift__end_at__lte=now))
    worked, rules = worked_hours(rows), PayRules(rows)

    pay, seconds = Pay(), 0.0
    longer = shorter = 0  # minutes
    by_day: dict[date, float] = defaultdict(float)
    by_position: dict[str, list[float]] = defaultdict(list)
    weekdays, usual = Counter(), Counter()
    for row in rows:
        shift, counted = row.shift, worked[row.pk]
        rules.add(pay, row, counted)
        seconds += counted.seconds
        longer += max(counted.difference_minutes, 0)
        shorter += max(-counted.difference_minutes, 0)
        by_day[shift.date] += counted.seconds
        by_position[shift.position.name].append(counted.seconds)
        weekdays[shift.date.weekday()] += 1
        tz = ZoneInfo(shift.location.timezone)
        usual[(local_time(shift.start_at, tz), local_time(shift.end_at, tz))] += 1

    days = rounded_days(by_day)
    priced_seconds = seconds - pay.unpriced_seconds
    ever = ended.aggregate(
        first=Min("shift__date"), n=Count("pk"), length=Sum(F("shift__end_at") - F("shift__start_at"))
    )
    events = ctx.qs(AssignmentEvent).filter(
        reason=AssignmentEvent.Reason.OFFER, location__in=locations, at__gte=now - timedelta(days=STATS_DAYS)
    )
    positions = [
        PositionWorkedOut(name=name, shifts=len(each), hours=round(sum(each) / 3600, 2))
        for name, each in by_position.items()
    ]
    return PersonStatsOut(
        date_from=first,
        date_to=today,
        shifts=len(rows),
        hours=round(seconds / 3600, 2),
        longer=round(longer / 60, 2),
        shorter=round(shorter / 60, 2),
        pay=pay.amount,
        supplements_pay=pay.supplements,
        pay_per_hour=round(pay.amount * 3600 / priced_seconds, 2) if pay.amount is not None else None,
        unpriced_hours=pay.unpriced_hours,
        elsewhere=ctx.qs(Assignment)
        .filter(
            employee=profile,
            shift__version__status=ScheduleVersion.Status.PUBLISHED,
            shift__date__gte=first,
            shift__end_at__lte=now,
        )
        .exclude(shift__location__in=locations)
        .exists(),
        positions=sorted(positions, key=lambda p: (-p.hours, p.name)),
        weeks=[
            WeekHoursOut(start=start, end=end, hours=round(sum(h for d, h in days.items() if start <= d <= end), 2))
            for start, end in weeks_between(first, nxt)
        ],
        by_weekday=[weekdays[n] for n in range(7)],
        usual_hours=_usual_hours(usual),
        companion=_companion(ctx, locations, profile, rows),
        weekends_worked=len(_weekends(by_day)),
        weekends=len(_weekends(_days(max(first, ever["first"]), today))) if ever["first"] else 0,
        longest_streak=_longest_streak(by_day),
        given_away=events.filter(from_employee=profile).count(),
        taken_over=events.filter(to_employee=profile).count(),
        first_day=ever["first"],
        all_shifts=ever["n"],
        all_hours=round(ever["length"].total_seconds() / 3600, 2) if ever["length"] else 0,
        next_shift=_next_shift(own, now),
    )


def _days(first: date, last: date) -> list[date]:
    return [first + timedelta(days=n) for n in range((last - first).days + 1)]


def _weekends(days) -> set[date]:
    """The Saturdays of the weekends these days belong to."""
    return {day - timedelta(days=day.weekday() - 5) for day in days if day.weekday() >= 5}


def _longest_streak(days) -> int:
    longest = streak = 0
    before = None
    for day in sorted(days):
        streak = streak + 1 if before == day - timedelta(days=1) else 1
        longest, before = max(longest, streak), day
    return longest


def _usual_hours(usual: Counter) -> UsualHoursOut | None:
    """The most frequent hours; of equally frequent ones the earlier."""
    if not usual:
        return None
    (start, end), shifts = min(usual.items(), key=lambda item: (-item[1], item[0]))
    return UsualHoursOut(start_time=start, end_time=end, shifts=shifts) if shifts >= USUAL_FROM else None


def _companion(ctx: TenantContext, locations, profile: EmployeeProfile, rows: list[Assignment]) -> CompanionOut | None:
    """The person whose shifts met this person's most often in the same location; somebody who still works there."""
    if not rows:
        return None
    mine: dict[tuple, list] = defaultdict(list)
    for row in rows:
        mine[(row.shift.location_id, row.shift.date)].append(row.shift)
    dates = [row.shift.date for row in rows]
    others = (
        published_shifts(ctx, locations)
        .filter(shift__date__range=(min(dates), max(dates)), employee__removed_at__isnull=True)
        .exclude(employee=profile)
        .values_list("employee_id", "shift__location_id", "shift__date", "shift__start_at", "shift__end_at")
    )
    together: dict[UUID, set] = defaultdict(set)  # the person's own shifts, each counted once
    for employee_id, location_id, day, start_at, end_at in others:
        together[employee_id].update(
            shift.pk
            for shift in mine.get((location_id, day), ())
            if shift.start_at < end_at and start_at < shift.end_at
        )
    most = max((len(shifts) for shifts in together.values()), default=0)
    if most < USUAL_FROM:
        return None
    people = ctx.qs(EmployeeProfile).filter(pk__in=[pk for pk, shifts in together.items() if len(shifts) == most])
    person = min(people.select_related("membership__user"), key=lambda p: by_surname(p.membership.user))
    return CompanionOut(employee_id=person.pk, name=person.membership.user.full_name or "Bez imienia", shifts=most)


def _next_shift(own, now: datetime) -> NextShiftOut | None:
    row = (
        own.filter(shift__start_at__gt=now)
        .select_related("shift__location", "shift__position")
        .order_by("shift__start_at")
        .first()
    )
    if row is None:
        return None
    shift, tz = row.shift, ZoneInfo(row.shift.location.timezone)
    return NextShiftOut(
        date=shift.date,
        start_time=local_time(shift.start_at, tz),
        end_time=local_time(shift.end_at, tz),
        location_name=shift.location.name,
        position_name=shift.position.name,
    )
