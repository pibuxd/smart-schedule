"""A person's target of hours that follows the size of their job (`EmployeeProfile.target_fte`).

A full-time job has a different number of hours each month, so the target is worked out for the days it is needed for
and never saved (docs/plan.md, section 72). It is only a target: the limits of the Labour Code are not here.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from itertools import pairwise

from apps.core.working_time import DAY_HOURS, full_time_hours, working_days
from apps.staffing.models import EmployeeProfile

Month = tuple[int, int]


def job_hours(fte: int, first: date, last: date) -> float:
    """Hours of a job of `fte` percent of full time from `first` to `last` (inclusive)."""
    return full_time_hours(first, last) * fte / 100


def hours_missing(planned: float, *, job: float | None, target: float | None) -> float:
    """Hours short of what the person should have on some days (0: enough, or nothing to compare with).

    The hours of a job come first, not lowered by the person's own maximum: this is what the employer owes a person
    employed for that part of full time (Kodeks pracy, art. 130; docs/plan.md, section 81). Without a job: the target.
    """
    due = job if job is not None else target
    return 0.0 if due is None else round(max(0.0, due - planned), 2)


def month_days(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def job_hours_by_month(fte: int, start: date, end: date) -> dict[Month, float]:
    """`job_hours` from `start` to `end` split into calendar months; the parts always add up to it.

    A holiday on a Saturday can start a month that has no working day in the period (1 May 2027 in the week from
    26 April). Its day off is then taken from the month before it, or from the next one when there is none before.
    """
    days: dict[Month, int] = {}
    day = start
    while day <= end:
        until = min(month_days(day.year, day.month)[1], end)
        days[day.year, day.month] = working_days(day, until)
        day = until + timedelta(days=1)
    months = list(days)
    for order in (months[::-1], months):
        for month, neighbour in pairwise(order):
            if days[month] < 0:
                days[neighbour] += days[month]
                days[month] = 0
    return {month: DAY_HOURS * max(0, n) * fte / 100 for month, n in days.items()}


def target_by_month(profile: EmployeeProfile, start: date, end: date) -> dict[Month, float] | None:
    """The target on the days from `start` to `end` in each calendar month; None: it does not follow a job, or these
    days have no working day. The person's own maximum comes first: a target above it could never be met."""
    if profile.target_fte is None:
        return None
    result = job_hours_by_month(profile.target_fte, start, end)
    if profile.max_hours_month is not None:
        for month, hours in result.items():
            first, last = month_days(*month)
            covered = (min(last, end) - max(first, start)).days + 1
            result[month] = min(hours, profile.max_hours_month * covered / last.day)
    return result if any(result.values()) else None
