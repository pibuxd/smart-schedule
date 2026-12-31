"""Every kind of thing that can be restored: what the list calls it and how it comes back."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from apps.deletions import periods, rates, schedules
from apps.deletions.models import Deletion


@dataclass(frozen=True)
class Kind:
    # One line for the list "Usunięte". Built when the list is read, so a person's name is today's.
    title: Callable[[Deletion], str]
    # Puts it back in the caller's transaction, or raises `HttpError` 409 with the reason. Returns what did not come
    # back, as sentences.
    restore: Callable[[Deletion, object], list[str]]


KINDS: dict[str, Kind] = {
    schedules.KIND: Kind(schedules.title, schedules.restore),
    periods.KIND: Kind(periods.title, periods.restore),
    rates.POSITION_RATE: Kind(rates.rate_title, rates.restore_rate),
    rates.PERSONAL_RATE: Kind(rates.rate_title, rates.restore_rate),
    rates.SUPPLEMENT: Kind(rates.supplement_title, rates.restore_supplement),
}
