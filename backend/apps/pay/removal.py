"""Deleting rates and supplements. The screens and the assistant call these; each writes the deletion down, so it can be
restored for a day (`apps/deletions/rates.py`, docs/plan.md, section 87)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING

from django.db import transaction
from ninja.errors import HttpError

from apps.pay.models import PaySupplement, PersonalRate, PositionRate

if TYPE_CHECKING:
    from apps.deletions.models import Deletion


def delete_rate(step: PositionRate | PersonalRate, user, *, via: str = "screen") -> Deletion:
    """Remove one step of a position's rate or of a person's own rate (e.g. a mistake): the step before it counts
    again until the next one."""
    from apps.deletions.rates import take_rate

    with transaction.atomic():
        step = (
            type(step)
            .objects.for_company(step.company_id)
            .select_for_update(of=("self",))
            .select_related("position__location")
            .filter(pk=step.pk)
            .first()
        )
        if step is None:
            raise HttpError(404, "Nie znaleziono.")
        return take_rate(step, user, via)


def end_supplement(
    supplement: PaySupplement, user, end_from: date | None = None, *, via: str = "screen"
) -> Deletion | None:
    """No supplement from `end_from` on; shifts before keep it. Without a day, or when it would only start on that
    day or later, the supplement is deleted. None when nothing changed (it had ended before that day already)."""
    from apps.deletions.rates import take_supplement
    from apps.deletions.snapshot import Watch

    with transaction.atomic():
        # Two changes at the same moment wait for each other (`pay.api._locked_supplement`).
        supplement = (
            PaySupplement.objects.for_company(supplement.company_id)
            .select_for_update(of=("self",))
            .select_related("location")
            .filter(pk=supplement.pk)
            .first()
        )
        if supplement is None:
            raise HttpError(404, "Nie znaleziono.")
        if end_from is None or (supplement.valid_from is not None and end_from <= supplement.valid_from):
            return take_supplement(supplement, user, via)
        if supplement.valid_until is None or end_from <= supplement.valid_until:
            watch = Watch()
            watch.add([supplement], "valid_until")
            supplement.valid_until = end_from - timedelta(days=1)
            supplement.save(update_fields=["valid_until"])
            return take_supplement(supplement, user, via, watch)
    return None
