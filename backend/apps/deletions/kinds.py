"""Every kind of thing that can be restored: what the list calls it and how it comes back."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from apps.deletions import company, location_setup, people, periods, rates, schedules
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
    location_setup.POSITION: Kind(location_setup.position_title, location_setup.restore_position),
    location_setup.SHIFT_TYPE: Kind(location_setup.shift_type_title, location_setup.restore_shift_type),
    location_setup.CLOSURE: Kind(location_setup.closure_title, location_setup.restore_closure),
    location_setup.SHIFT_SET: Kind(location_setup.set_title, location_setup.restore_set),
    company.GROUP: Kind(company.group_title, company.restore_group),
    company.LOCATION: Kind(company.location_title, company.restore_location),
    people.PERSON: Kind(people.title, people.restore),
    people.MANAGER: Kind(people.title, people.restore),
}
