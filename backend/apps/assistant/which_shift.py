"""Which shift the manager means when they change somebody's hours without naming the day ("dopisz Ewie pół godziny, bo
została dłużej", docs/plan.md 89): the app shows the person's last shifts and asks. The model used to pick one."""

from __future__ import annotations

import re
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.assistant import readings, tools
from apps.tenancy.models import Location

RECENT_DAYS = 14
MAX_SHOWN = 5
# Words that say which day it was, besides a weekday and a date.
_DAY = re.compile(
    r"\b(?:dziś|dzisiaj|dzisiejsz\w+|(?:przed)?wczoraj\w*|jutr\w+|pojutrze|teraz|właśnie|zaraz|temu"
    rf"|ostatni\w*|poprzedni\w*|weekend\w*|sylwest\w+|wigili\w+|świ[ęą]t\w*"
    rf"|\d{{1,2}}(?:-?(?:go|ego|tego))?\s+(?:{'|'.join(tools._MONTHS)}))\b|\b(?:pon|wt|śr|czw|pt|sob|niedz|nd)\b\.?",
    re.I,
)


def names_a_day(text: str) -> bool:
    return bool(_DAY.search(text) or tools._days(text) or readings._written_weekdays(text))


def is_known(day: date, text: str, said: str) -> bool:
    """The day comes from the message, or from what this chat was about before (`said`): not a guess."""
    if names_a_day(text):
        return True
    words = {f"{day.day}.{day.month}", f"{day.day}.{day.month}.{day.year}", day.isoformat()}
    return bool(words & tools._days(said)) or f"{day.day} {tools._MONTHS[day.month - 1]}" in said.casefold()


def recent(location: Location, employee: str, now=None) -> list:
    """The person's shifts here that have started in the last days, the latest first."""
    from apps.scheduling.models import Assignment, ScheduleVersion

    now = now or timezone.now()
    today = now.astimezone(ZoneInfo(location.timezone)).date()
    return list(
        Assignment.objects.for_company(location.company_id)
        .filter(
            employee_id=employee,
            shift__location=location,
            shift__version__status=ScheduleVersion.Status.PUBLISHED,
            shift__date__gte=today - timedelta(days=RECENT_DAYS),
            shift__start_at__lte=now,
        )
        .select_related("shift__version", "shift__location", "shift__position", "employee__membership__user")
        .order_by("-shift__start_at", "pk")
    )


def question(asked: list[list]) -> str:
    """`asked`: for each person their recent shifts (`recent`)."""
    if len(asked) == 1 and len(asked[0]) == 1:
        return f"Czy chodzi o tę zmianę: {_full_name(asked[0][0])}, {_shifts(asked[0])}?"
    people = [f"{_full_name(rows[0])}: {_shifts(rows[:MAX_SHOWN])}." for rows in asked]
    return f"Której zmiany to dotyczy? Napisz dzień. Ostatnie zmiany: {' '.join(people)}"


def _full_name(assignment) -> str:
    return assignment.employee.membership.user.full_name


def _shifts(rows: list) -> str:
    from apps.assistant.services import _short_day
    from apps.worktime import services as worktime

    now = worktime.worked_hours(rows)
    words = []
    for row in rows:
        tz = ZoneInfo(row.shift.location.timezone)
        start, end = (worktime.local_time(at, tz) for at in (now[row.pk].start_at, now[row.pk].end_at))
        words.append(f"{_short_day(row.shift.date)}, {start}–{end}")
    return "; ".join(words)
