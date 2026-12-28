"""Hours of a full-time job in Poland on given days (Kodeks pracy, art. 130; docs/plan.md, section 72).

The law counts 40 hours for each full week of the settlement period and 8 for each remaining day from Monday to Friday,
then takes 8 off for every public holiday that is not on a Sunday (one on a Saturday too). That is 8 hours for each day
from Monday to Friday, so the parts of a month add up to the month.
"""

from __future__ import annotations

from datetime import date, timedelta

from apps.core.holidays import polish_holidays

DAY_HOURS = 8


def full_time_hours(first: date, last: date) -> int:
    """Hours of a full-time job from `first` to `last` (inclusive)."""
    days = (first + timedelta(days=n) for n in range((last - first).days + 1))
    working = sum(day.weekday() < 5 for day in days)
    holidays = {day for year in range(first.year, last.year + 1) for day, _ in polish_holidays(year)}
    free = sum(first <= day <= last and day.weekday() != 6 for day in holidays)
    return DAY_HOURS * max(0, working - free)
