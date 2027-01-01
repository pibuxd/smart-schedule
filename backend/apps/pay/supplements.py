"""Saving supplements to the rates, for the screens (`pay.api`) and for an accepted plan of the assistant
(`assistant.supplements`): one way in, so both leave the same trace in "Historia zmian" (docs/plan.md 35, 91 and 93)."""

from __future__ import annotations

from datetime import date, time, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from django.db import transaction
from django.db.models import Q
from ninja import Field, Schema
from ninja.errors import HttpError

from apps.history import pay as history
from apps.pay import removal
from apps.pay.models import PaySupplement
from apps.pay.rates import GROSZ, MAX_AMOUNT, amount
from apps.staffing.models import Position
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location

if TYPE_CHECKING:
    from apps.deletions.models import Deletion

BAD_AMOUNT = "Dodatek to kwota w złotych większa od zera, np. 6,00."
BAD_PERCENT = "Dodatek w procentach to liczba od 1 do 1000, np. 20."
NO_DAY = "Podaj, od którego dnia liczy się zmiana dodatku."
ENDS_BEFORE = "Ten dodatek kończy się przed tym dniem."

SupplementKind = Literal["amount", "percent"]


class SupplementIn(Schema):
    name: str = Field(min_length=1, max_length=60)
    start_time: time
    # At or before `start_time` = past midnight; the same time = the whole day.
    end_time: time
    weekdays: list[int]  # 0 = Monday … 6 = Sunday
    kind: SupplementKind = "amount"
    # Złoty an hour (`amount`) or percent of the shift's rate (`percent`).
    value: float
    all_positions: bool = True
    position_ids: list[UUID] = Field(default_factory=list)
    # Only when adding: the first day it counts; null = for every shift.
    valid_from: date | None = None


class SupplementChangeIn(SupplementIn):
    # A new amount, hours, days or positions count from this day; the supplement keeps the old ones before it.
    change_from: date | None = None


def values(ctx: TenantContext, location: Location, payload: SupplementIn, now: PaySupplement | None = None) -> dict:
    """Checked values of a supplement; `now`: the one being changed."""
    name = payload.name.strip()
    if not name:
        raise HttpError(400, "Podaj nazwę dodatku.")
    days = set(payload.weekdays)
    if not days or not days <= set(range(7)):
        raise HttpError(400, "Wybierz co najmniej jeden dzień tygodnia.")
    if payload.kind == PaySupplement.Kind.PERCENT:
        value = amount(payload.value, Decimal(1), Decimal(1000), BAD_PERCENT)
    else:
        value = amount(payload.value, GROSZ, MAX_AMOUNT, BAD_AMOUNT)
    positions: list = []
    if not payload.all_positions:
        wanted = set(payload.position_ids)
        allowed = Q(removed_at__isnull=True)
        if now is not None:  # a position removed since then: shifts arranged earlier keep it, so its supplement too
            allowed |= Q(pk__in=now.positions.values("pk"))
        positions = list(ctx.qs(Position).filter(allowed, location=location, pk__in=wanted))
        if not wanted:
            raise HttpError(400, "Wybierz stanowiska, których dotyczy dodatek.")
        if len(positions) != len(wanted):
            raise HttpError(400, "Dodatek może dotyczyć tylko stanowisk tego lokalu.")
    return {
        "name": name,
        "start_time": payload.start_time.replace(second=0, microsecond=0),
        "end_time": payload.end_time.replace(second=0, microsecond=0),
        "weekdays": sum(1 << day for day in days),
        "kind": payload.kind,
        "value": value,
        "all_positions": payload.all_positions,
        "positions": positions,
    }


def _pay_terms(values: dict) -> tuple:
    """What changes the pay (everything but the name)."""
    positions = frozenset(p.pk for p in values["positions"])
    return (values["start_time"], values["end_time"], values["weekdays"], values["kind"], values["value"],
            values["all_positions"], positions)  # fmt: skip


def _locked_supplement(ctx: TenantContext, supplement: PaySupplement) -> PaySupplement:
    """The supplement as it is now, locked: two changes at the same moment wait for each other, so the second one
    sees the end the first one set instead of starting a second supplement for the same days (paid twice)."""
    locked = ctx.qs(PaySupplement).select_for_update().filter(pk=supplement.pk).first()
    if locked is None:
        raise HttpError(404, "Nie znaleziono.")
    return locked


def _save_supplement(supplement: PaySupplement, values: dict) -> PaySupplement:
    for field, value in values.items():
        if field != "positions":
            setattr(supplement, field, value)
    supplement.save()
    supplement.positions.set(values["positions"])
    return supplement


def create(ctx: TenantContext, location: Location, payload: SupplementIn) -> PaySupplement:
    """A new supplement from `payload.valid_from` (None = for every shift). The caller has checked who may."""
    checked = values(ctx, location, payload)
    with transaction.atomic():
        supplement = PaySupplement(company=ctx.company, location=location, valid_from=payload.valid_from)
        _save_supplement(supplement, checked)
        terms = history.terms(supplement)
        history.supplement(ctx, location, supplement.name, supplement.valid_from, ("Dodatek", "", terms))
    return supplement


def update(
    ctx: TenantContext, supplement: PaySupplement, location: Location, payload: SupplementChangeIn
) -> PaySupplement:
    """A new name changes in place. Other changes count from `change_from`: the supplement ends the day before and
    a new one starts with the changes, so earlier shifts keep what they had (unless it starts on that day or later,
    then it changes in place). Returns the supplement that counts from `change_from`."""
    checked = values(ctx, location, payload, supplement)
    day = payload.change_from
    with transaction.atomic():
        supplement = _locked_supplement(ctx, supplement)
        now = {
            "start_time": supplement.start_time,
            "end_time": supplement.end_time,
            "weekdays": supplement.weekdays,
            "kind": supplement.kind,
            "value": supplement.value,
            "all_positions": supplement.all_positions,
            "positions": [] if supplement.all_positions else list(supplement.positions.all()),
        }
        name, terms = supplement.name, history.terms(supplement)
        if _pay_terms(checked) == _pay_terms(now):
            supplement.name = checked["name"]
            supplement.save(update_fields=["name"])
            history.supplement(ctx, location, supplement.name, None, ("Nazwa", name, supplement.name))
            return supplement
        if day is None:
            raise HttpError(400, NO_DAY)
        if supplement.valid_until is not None and day > supplement.valid_until:
            raise HttpError(400, ENDS_BEFORE)
        if supplement.valid_from is not None and day <= supplement.valid_from:
            changed = supplement
        else:
            until = supplement.valid_until
            supplement.valid_until = day - timedelta(days=1)
            supplement.save(update_fields=["valid_until"])
            changed = PaySupplement(company=ctx.company, location=location, valid_from=day, valid_until=until)
        _save_supplement(changed, checked)
        lines = ("Nazwa", name, changed.name), ("Dodatek", terms, history.terms(changed))
        history.supplement(ctx, location, changed.name, changed.valid_from, *lines)
        return changed


def end(
    ctx: TenantContext, supplement: PaySupplement, location: Location, end_from: date | None, *, via: str = "screen"
) -> Deletion | None:
    """No supplement from `end_from` on; shifts before keep it. Without a day, or when it would only start on that
    day or later, the supplement is deleted. Either can be restored for a day (`pay.removal`, docs/plan.md 87): the
    `Deletion` to offer "Cofnij" with, or None when nothing changed (it had ended before that day already)."""
    with transaction.atomic():
        supplement = _locked_supplement(ctx, supplement)
        name, terms, since = supplement.name, history.terms(supplement), supplement.valid_from
        deletion = removal.end_supplement(supplement, ctx.user, end_from, via=via)
        if deletion is not None:
            # `ended_from` is the last day it now counts; without it the whole supplement is gone.
            ended = deletion.facts.get("ended_from") is not None
            words = ("Dodatek", terms, "zakończony" if ended else "usunięty")
            history.supplement(ctx, location, name, end_from if ended else since, words)
    return deletion
