"""Schedule periods of a location: the checks of their dates and the only place that adds one ("Nowy okres grafiku",
and the same asked for in the manager's chat, docs/plan.md 80)."""

from __future__ import annotations

from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone
from ninja.errors import HttpError

from apps.scheduling.models import SchedulePeriod
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location, SchedulePeriodKind

MAX_PERIOD_DAYS = 62
# Periods are planned around today: a typo like year 0001 or 9999 would break date arithmetic everywhere.
PERIOD_PAST_DAYS = 366
PERIOD_FUTURE_DAYS = 2 * 366
DEADLINE_BEFORE_START_DAYS = 120


def check_dates(start: date, end: date) -> None:
    if end < start:
        raise HttpError(400, "Koniec okresu nie może być przed jego początkiem.")
    today = timezone.localdate()
    if start < today - timedelta(days=PERIOD_PAST_DAYS):
        raise HttpError(400, "Okres grafiku może zaczynać się najwcześniej rok temu. Sprawdź rok.")
    if end > today + timedelta(days=PERIOD_FUTURE_DAYS):
        raise HttpError(400, "Okres grafiku może kończyć się najpóźniej za dwa lata. Sprawdź rok.")
    if end - start >= timedelta(days=MAX_PERIOD_DAYS):
        raise HttpError(400, f"Okres grafiku może mieć najwyżej {MAX_PERIOD_DAYS} dni.")


def check_deadline(deadline: date, start: date) -> None:
    if deadline > start:
        raise HttpError(400, "Termin dyspozycji musi być najpóźniej w pierwszym dniu okresu.")
    if deadline < start - timedelta(days=DEADLINE_BEFORE_START_DAYS):
        raise HttpError(400, "Termin dyspozycji może być najwcześniej 120 dni przed początkiem okresu. Sprawdź rok.")


def add_period(ctx: TenantContext, location: Location, start: date, end: date, deadline: date | None) -> SchedulePeriod:
    """`deadline` None: the location's usual number of days before the period."""
    check_dates(start, end)
    if deadline is not None:
        check_deadline(deadline, start)
    with transaction.atomic():
        Location.objects.for_company(ctx.company).select_for_update().get(pk=location.pk)
        if ctx.qs(SchedulePeriod).filter(location=location, start__lte=end, end__gte=start).exists():
            raise HttpError(409, "Ten lokal ma już okres grafiku obejmujący część tych dni.")
        return SchedulePeriod.objects.for_company(ctx.company).create(
            company=ctx.company,
            location=location,
            start=start,
            end=end,
            availability_deadline=deadline,
            deadline_set_at=timezone.now(),
        )


def move_deadline(period: SchedulePeriod, deadline: date) -> None:
    check_deadline(deadline, period.start)
    if period.availability_deadline != deadline:
        period.availability_deadline = deadline
        period.deadline_set_at = timezone.now()
        period.save(update_fields=["availability_deadline", "deadline_set_at"])


def next_dates(location: Location, today: date) -> tuple[date, date]:
    """The period after the location's last one, a month or a week long as the location is set up; the same dates as
    the form "Nowy okres grafiku" starts with (`nextPeriodDates` in the frontend)."""
    last = SchedulePeriod.objects.for_company(location.company_id).filter(location=location).order_by("-end").first()
    start = (last.end if last else today) + timedelta(days=1)
    if location.schedule_period == SchedulePeriodKind.WEEK:
        if last is None:
            start += timedelta(days=(7 - start.weekday()) % 7)
        return start, start + timedelta(days=6)
    if last is None:
        start = month_end(start) + timedelta(days=1)
    return start, month_end(start)


def month_end(day: date) -> date:
    return (day.replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1)
