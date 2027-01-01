"""Saving a rate from a day on, for the screens (`pay.api`) and for an accepted plan of the assistant
(`assistant.rates`): one way in, so both leave the same trace in "Historia zmian" (docs/plan.md 35, 91 and 93)."""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import F
from ninja.errors import HttpError

from apps.history import pay as history
from apps.pay.models import PersonalRate, PositionRate
from apps.staffing.models import EmployeeProfile, Position
from apps.tenancy.context import TenantContext

GROSZ = Decimal("0.01")
MAX_AMOUNT = Decimal(10_000)
BAD_RATE = "Stawka za godzinę to kwota w złotych większa od zera, np. 31,40."
NOT_THEIR_POSITION = "Własną stawkę można ustawić tylko na stanowisku, na którym ta osoba pracuje."
FIRST = F("valid_from").asc(nulls_first=True)


def amount(value: float | Decimal | None, low: Decimal, high: Decimal, message: str) -> Decimal | None:
    """The amount to the grosz, or 400 with `message` outside `low`–`high`."""
    if value is None:
        return None
    exact = Decimal(str(value))
    if not exact.is_finite() or exact > high:
        raise HttpError(400, message)
    exact = exact.quantize(GROSZ, rounding=ROUND_HALF_UP)
    if exact < low:
        raise HttpError(400, message)
    return exact


def rate(value: float | Decimal | None) -> Decimal | None:
    return amount(value, GROSZ, MAX_AMOUNT, BAD_RATE)


def set_position_rate(ctx: TenantContext, position: Position, value: Decimal | None, since: date | None) -> None:
    """The position's rate from `since` on (None = from the start); a step on the same day is replaced, and no amount
    means no rate from that day. The caller has checked who may and the amount (`rate`)."""
    with transaction.atomic(), history.tracked_rate(ctx, position, since):
        ctx.qs(PositionRate).update_or_create(position=position, valid_from=since, defaults={"hourly_rate": value})


def set_personal_rate(
    ctx: TenantContext, profile: EmployeeProfile, position: Position, value: Decimal | None, since: date | None
) -> None:
    """The person's own rate on one of their positions from `since` on; no amount means the position's rate again."""
    if not profile.positions.filter(pk=position.pk).exists():
        raise HttpError(400, NOT_THEIR_POSITION)
    with transaction.atomic(), history.tracked_rate(ctx, position, since, profile):
        ctx.qs(PersonalRate).update_or_create(
            employee=profile, position=position, valid_from=since, defaults={"hourly_rate": value}
        )
