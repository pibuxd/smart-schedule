"""A rule's settings in plain words, for the assistant's plans and for "Historia zmian"."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from apps.rules.services import NUMBER_PARAMS
from apps.staffing.models import Position, ShiftType
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location


@dataclass
class Names:
    """The live positions and the shifts of one location: name -> id."""

    position: dict[str, str]
    shift_type: dict[str, str]

    @classmethod
    def of(cls, ctx: TenantContext, location: Location) -> Names:
        positions = ctx.qs(Position).filter(location=location, removed_at__isnull=True)
        shifts = ctx.qs(ShiftType).filter(location=location)
        return cls({p.name: str(p.pk) for p in positions}, {s.name: str(s.pk) for s in shifts})

    def label(self, param: str, value: Any) -> str | None:
        return next((name for name, pk in getattr(self, param).items() if pk == str(value)), None)


def settings(item, names: Names) -> dict[str, str]:
    said = {}
    for param, value in item.params.items():
        if param in NUMBER_PARAMS:
            said[NUMBER_PARAMS[param][2]] = str(value)
        elif param == "position":
            said["stanowisko"] = names.label(param, value) or "wszystkie"
        elif param == "shift_type":
            said["zmiana"] = names.label(param, value) or "nie wybrano"
    return said


def state(item, names: Names) -> str:
    """ "włączona (liczba dni: 5, bez wyjątków)", "wyłączona" """
    if not item.enabled:
        return "wyłączona"
    details = [f"{what}: {value}" for what, value in settings(item, names).items()]
    details += ["bez wyjątków"] if item.is_hard else []
    return f"włączona ({', '.join(details)})" if details else "włączona"


def signature(items: Iterable) -> list[list]:
    """What the generator would see: the rules that are on, in order, with their settings (JSON values)."""
    return [
        [i.code, bool(i.is_hard), {k: v if isinstance(v, int) or v is None else str(v) for k, v in i.params.items()}]
        for i in items
        if i.enabled
    ]
