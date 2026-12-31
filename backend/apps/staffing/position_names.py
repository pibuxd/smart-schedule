"""Adding and renaming a position, for the screen (`staffing.api`) and for an accepted plan of the assistant
(`assistant.positions`, docs/plan.md 93): one way in."""

from __future__ import annotations

from django.db import IntegrityError, transaction
from ninja.errors import HttpError

from apps.staffing.models import Position
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location

NO_NAME = "Podaj nazwę stanowiska."
TAKEN = "Takie stanowisko już jest w tym lokalu."
MAX_NAME = 100


def _name(value: str) -> str:
    name = value.strip()
    if not name:
        raise HttpError(400, NO_NAME)
    return name


def _unique(save):
    try:
        with transaction.atomic():
            return save()
    except IntegrityError as exc:
        raise HttpError(409, TAKEN) from exc


def add(ctx: TenantContext, location: Location, name: str) -> Position:
    name = _name(name)
    return _unique(
        lambda: Position.objects.for_company(ctx.company).create(company=ctx.company, location=location, name=name)
    )


def rename(position: Position, name: str) -> Position:
    position.name = _name(name)
    _unique(lambda: position.save(update_fields=["name"]))
    return position
