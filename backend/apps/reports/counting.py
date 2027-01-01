"""What the reports have in common: which shifts count, the weeks of a range of days, and hours that add up."""

from datetime import date, timedelta

from django.db.models import QuerySet
from ninja import Schema

from apps.scheduling.models import Assignment, ScheduleVersion
from apps.tenancy.context import TenantContext


class WeekHoursOut(Schema):
    """A week from Monday to Sunday, or the part of it inside the days of the report."""

    start: date
    end: date
    # Hours of everybody in the report (of one person in their statistics).
    hours: float


def published_shifts(ctx: TenantContext, locations) -> QuerySet[Assignment]:
    """Shifts with a person in the published schedules of these locations."""
    return ctx.qs(Assignment).filter(
        employee__isnull=False,
        shift__version__status=ScheduleVersion.Status.PUBLISHED,
        shift__location__in=locations,
    )


def staffed_assignments(ctx: TenantContext, locations, first: date, nxt: date) -> QuerySet[Assignment]:
    """The same from `first` to the day before `nxt`, with what the hours and the pay are read from."""
    return (
        published_shifts(ctx, locations)
        .filter(shift__date__gte=first, shift__date__lt=nxt)
        .select_related(
            "shift__version",
            "shift__position",
            "shift__location",
            "employee__membership__user",
            "employee__home_location",
        )
    )


def weeks_between(first: date, nxt: date) -> list[tuple[date, date]]:
    """Weeks from Monday to Sunday between `first` and the day before `nxt`, cut to these days."""
    result, start = [], first
    while start < nxt:
        end = min(start + timedelta(days=6 - start.weekday()), nxt - timedelta(days=1))
        result.append((start, end))
        start = end + timedelta(days=1)
    return result


def rounded_days(seconds: dict[date, float]) -> dict[date, float]:
    """Hours of each day that add up to the person's total, rounded once: three days of 7 h 20 min are 22.00 h, so they
    read 7.33, 7.34 and 7.33. Each day is the step of the rounded running sum, at most 0.01 h from its own hours."""
    result, running, before = {}, 0.0, 0.0
    for day in sorted(seconds):
        running += seconds[day]
        now = round(running / 3600, 2)
        result[day] = round(now - before, 2)
        before = now
    return result
