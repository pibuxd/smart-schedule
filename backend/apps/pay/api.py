"""Rates and supplements for the manager (docs/plan.md, section 35): position rates and people's own rates on a
position, each from a day on, and supplements for hours at a time of day. Only the location's managers read or
change them; the pay itself is in "Mój grafik" and "Godziny" (`apps.pay.services`)."""

from datetime import date, time
from decimal import Decimal
from uuid import UUID

from django.db import transaction
from ninja import Router, Schema
from ninja.errors import HttpError
from ninja.responses import Status

from apps.core.schemas import DeletedOut, ErrorOut
from apps.history import pay as history
from apps.pay import rates, removal, supplements
from apps.pay.models import PaySupplement, PersonalRate, PositionRate
from apps.pay.rates import FIRST, NOT_THEIR_POSITION
from apps.staffing.models import EmployeeProfile, Position
from apps.tenancy.context import TenantContext, context_for
from apps.tenancy.models import Location

router = Router(tags=["pay"])


class RateIn(Schema):
    # Złoty an hour; null = no rate from that day (a position) or the position's rate again (a person).
    hourly_rate: float | None = None
    # The first day the rate counts; null = from the start (the first rate, for every shift).
    valid_from: date | None = None


class PersonalRateIn(RateIn):
    position_id: UUID


class RateStepOut(Schema):
    id: UUID
    valid_from: date | None
    hourly_rate: float | None


class PositionRatesOut(Schema):
    position_id: UUID
    name: str
    rates: list[RateStepOut]


class PersonalRateOut(RateStepOut):
    employee_id: UUID
    position_id: UUID


SupplementKind = supplements.SupplementKind
SupplementIn = supplements.SupplementIn
SupplementChangeIn = supplements.SupplementChangeIn


class SupplementOut(Schema):
    id: UUID
    name: str
    start_time: time
    end_time: time
    weekdays: list[int]
    kind: SupplementKind
    value: float
    all_positions: bool
    position_ids: list[UUID]
    valid_from: date | None
    valid_until: date | None


class PaySettingsOut(Schema):
    positions: list[PositionRatesOut]
    supplements: list[SupplementOut]


# ------------------------------------------------------------------------------------------------ helpers


def _manage(request, model, object_id) -> tuple[TenantContext, object, Location]:
    ctx, obj = context_for(request, model, object_id)
    location = obj if isinstance(obj, Location) else obj.location
    ctx.require_manager_of(location)
    return ctx, obj, location


def _money(value: Decimal | None) -> float | None:
    return float(value) if value is not None else None


_rate = rates.rate


def _step_out(step) -> RateStepOut:
    return RateStepOut(id=step.pk, valid_from=step.valid_from, hourly_rate=_money(step.hourly_rate))


def _position_rates_out(ctx: TenantContext, position: Position) -> PositionRatesOut:
    steps = ctx.qs(PositionRate).filter(position=position).order_by(FIRST)
    return PositionRatesOut(position_id=position.pk, name=position.name, rates=[_step_out(s) for s in steps])


def _personal_out(step: PersonalRate) -> PersonalRateOut:
    return PersonalRateOut(
        id=step.pk,
        employee_id=step.employee_id,
        position_id=step.position_id,
        valid_from=step.valid_from,
        hourly_rate=_money(step.hourly_rate),
    )


def _supplement_out(s: PaySupplement) -> SupplementOut:
    return SupplementOut(
        id=s.pk,
        name=s.name,
        start_time=s.start_time,
        end_time=s.end_time,
        weekdays=s.weekday_list(),
        kind=s.kind,
        value=float(s.value),
        all_positions=s.all_positions,
        position_ids=[] if s.all_positions else sorted((p.pk for p in s.positions.all()), key=str),
        valid_from=s.valid_from,
        valid_until=s.valid_until,
    )


def _live_position(ctx: TenantContext, position_id) -> Position:
    return ctx.get(Position, pk=position_id, removed_at__isnull=True)


# ------------------------------------------------------------------------------------------------ settings


@router.get("/locations/{location_id}/pay-settings", response={200: PaySettingsOut, 403: ErrorOut, 404: ErrorOut})
def pay_settings(request, location_id: UUID):
    """The location's positions with their rates by day, and its supplements (also ended ones, with dates)."""
    ctx, location, _ = _manage(request, Location, location_id)
    positions = list(ctx.qs(Position).filter(location=location, removed_at__isnull=True).order_by("name"))
    steps: dict = {p.pk: [] for p in positions}
    for step in ctx.qs(PositionRate).filter(position__in=positions).order_by("position_id", FIRST):
        steps[step.position_id].append(_step_out(step))
    supplements = ctx.qs(PaySupplement).filter(location=location).prefetch_related("positions")
    return PaySettingsOut(
        positions=[PositionRatesOut(position_id=p.pk, name=p.name, rates=steps[p.pk]) for p in positions],
        supplements=[_supplement_out(s) for s in supplements.order_by(FIRST, "start_time", "name")],
    )


# ------------------------------------------------------------------------------------------------ position rates


@router.post(
    "/positions/{position_id}/rates",
    response={200: PositionRatesOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut},
)
def set_position_rate(request, position_id: UUID, payload: RateIn):
    """The position's rate from `valid_from` on (a step on the same day is replaced). Shifts before that day keep
    the rate they had."""
    ctx, position, _ = _manage(request, Position, position_id)
    ctx.require_writable()
    if position.removed_at is not None:
        raise HttpError(404, "Nie znaleziono.")
    rates.set_position_rate(ctx, position, _rate(payload.hourly_rate), payload.valid_from)
    return _position_rates_out(ctx, position)


@router.delete("/position-rates/{rate_id}", response={200: DeletedOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut})
def delete_position_rate(request, rate_id: UUID):
    """Removes one step (e.g. a mistake): the step before it counts again until the next one. For 24 hours it can be
    restored (`POST /deletions/{id}/restore`)."""
    ctx, step = context_for(request, PositionRate, rate_id)
    ctx.require_manager_of(step.position.location)
    ctx.require_writable()
    with transaction.atomic(), history.tracked_rate(ctx, step.position, step.valid_from):
        deletion = removal.delete_rate(step, ctx.user)
    return DeletedOut(deletion_id=deletion.pk)


# ------------------------------------------------------------------------------------------------ own rates


@router.get(
    "/locations/{location_id}/personal-rates", response={200: list[PersonalRateOut], 403: ErrorOut, 404: ErrorOut}
)
def personal_rates(request, location_id: UUID):
    """People's own rates on this location's positions, by day."""
    ctx, location, _ = _manage(request, Location, location_id)
    steps = ctx.qs(PersonalRate).filter(position__location=location).order_by("employee_id", "position_id", FIRST)
    return [_personal_out(s) for s in steps]


@router.post(
    "/employees/{employee_id}/rates",
    response={200: list[PersonalRateOut], 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut},
)
def set_personal_rate(request, employee_id: UUID, payload: PersonalRateIn):
    """The person's own rate on one of their positions from `valid_from` on, e.g. a raise for a longer record.
    Returns the person's steps on that position."""
    ctx, profile = context_for(request, EmployeeProfile, employee_id)
    if profile.removed_at is not None:
        raise HttpError(404, "Nie znaleziono.")
    position = _live_position(ctx, payload.position_id)
    ctx.require_manager_of(position.location)
    ctx.require_writable()
    if not profile.positions.filter(pk=position.pk).exists():
        raise HttpError(400, NOT_THEIR_POSITION)
    rates.set_personal_rate(ctx, profile, position, _rate(payload.hourly_rate), payload.valid_from)
    steps = ctx.qs(PersonalRate).filter(employee=profile, position=position).order_by(FIRST)
    return [_personal_out(s) for s in steps]


@router.delete("/personal-rates/{rate_id}", response={200: DeletedOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut})
def delete_personal_rate(request, rate_id: UUID):
    """Removes one step of a person's own rate. For 24 hours it can be restored."""
    ctx, step = context_for(request, PersonalRate, rate_id)
    ctx.require_manager_of(step.position.location)
    ctx.require_writable()
    with transaction.atomic(), history.tracked_rate(ctx, step.position, step.valid_from, step.employee):
        deletion = removal.delete_rate(step, ctx.user)
    return DeletedOut(deletion_id=deletion.pk)


# ------------------------------------------------------------------------------------------------ supplements


@router.post(
    "/locations/{location_id}/supplements",
    response={201: SupplementOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut},
)
def create_supplement(request, location_id: UUID, payload: SupplementIn):
    """A new supplement, e.g. nights 22:00–06:00 +6 zł an hour, from `valid_from` (null = for every shift)."""
    ctx, location, _ = _manage(request, Location, location_id)
    ctx.require_writable()
    return Status(201, _supplement_out(supplements.create(ctx, location, payload)))


@router.patch(
    "/supplements/{supplement_id}",
    response={200: SupplementOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut},
)
def update_supplement(request, supplement_id: UUID, payload: SupplementChangeIn):
    """A new name changes in place. Other changes count from `change_from`: the supplement ends the day before and
    a new one starts with the changes, so earlier shifts keep what they had (unless it starts on that day or later,
    then it changes in place). Returns the supplement that counts from `change_from`."""
    ctx, supplement, location = _manage(request, PaySupplement, supplement_id)
    ctx.require_writable()
    return _supplement_out(supplements.update(ctx, supplement, location, payload))


@router.delete("/supplements/{supplement_id}", response={200: DeletedOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut})
def end_supplement(request, supplement_id: UUID, end_from: date | None = None):
    """No supplement from `end_from` on; shifts before keep it. Without a day, or when it would only start on that
    day or later, the supplement is deleted. For 24 hours either can be undone (`POST /deletions/{id}/restore`)."""
    ctx, supplement, location = _manage(request, PaySupplement, supplement_id)
    ctx.require_writable()
    deletion = supplements.end(ctx, supplement, location, end_from)
    return DeletedOut(deletion_id=deletion.pk if deletion else None)
