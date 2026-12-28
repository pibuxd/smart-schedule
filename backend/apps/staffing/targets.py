"""A person's target of hours that follows the size of their job (`EmployeeProfile.target_fte`).

A full-time job has a different number of hours each month, so the target is worked out for the days it is needed for
and never saved (docs/plan.md, section 72). It is only a target: the limits of the Labour Code are not here.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta

from apps.core.working_time import full_time_hours
from apps.staffing.models import EmployeeProfile

Month = tuple[int, int]


def job_hours(fte: int, first: date, last: date) -> float:
    """Hours of a job of `fte` percent of full time from `first` to `last` (inclusive)."""
    return full_time_hours(first, last) * fte / 100


def month_days(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def target_by_month(profile: EmployeeProfile, start: date, end: date) -> dict[Month, float] | None:
    """The target on the days from `start` to `end` in each calendar month; None: it does not follow a job, or these
    days have no working day. The person's own maximum comes first: a target above it could never be met."""
    if profile.target_fte is None:
        return None
    result: dict[Month, float] = {}
    day = start
    while day <= end:
        last = month_days(day.year, day.month)[1]
        until = min(last, end)
        hours = job_hours(profile.target_fte, day, until)
        if profile.max_hours_month is not None:
            hours = min(hours, profile.max_hours_month * ((until - day).days + 1) / last.day)
        result[day.year, day.month] = hours
        day = until + timedelta(days=1)
    return result if any(result.values()) else None
