"""Deleting parts of a location's settings: a position, a kind of shift, a closed day, a spare set of shifts.

Each can be restored for a day (docs/plan.md, section 96). The screens and the assistant call the same function, and it
returns the `Deletion` that the list "Usunięte" shows.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.db import transaction
from django.utils import timezone
from ninja.errors import HttpError

from apps.rules.models import RuleSetting
from apps.staffing.models import (
    EmployeeProfile,
    LocationClosure,
    Position,
    PositionExperience,
    ShiftType,
    SpareStaffingRule,
    StaffingException,
    StaffingRule,
)
from apps.tenancy.models import Location

if TYPE_CHECKING:
    from apps.deletions.models import Deletion
    from apps.deletions.snapshot import Taking

SCREEN = "screen"


def _lock_location(company_id, location_id) -> Location:
    """Serializes deleting and restoring a location's settings, and saving its rules, which keep references to
    positions and shifts in JSON."""
    location = Location.objects.for_company(company_id).select_for_update().filter(pk=location_id).first()
    if location is None:
        raise HttpError(404, "Nie znaleziono.")
    return location


def _leave_rules(obj: Position | ShiftType, param: str, taking: Taking) -> None:
    """A rule that is switched on and names the thing stops the deletion; one that is off forgets it."""
    references = RuleSetting.objects.for_company(obj.company_id).filter(
        location_id=obj.location_id, **{f"params__{param}": str(obj.pk)}
    )
    if references.filter(enabled=True).exists():
        what = "tego stanowiska" if param == "position" else "tej zmiany"
        raise HttpError(409, f"Najpierw zmień lub wyłącz zasadę lokalu, która używa {what}.")
    rules = list(references)
    taking.changing(rules, "params")
    for rule in rules:
        del rule.params[param]
        rule.save(update_fields=["params"])


@transaction.atomic
def delete_position(position: Position, user, *, via: str = SCREEN) -> Deletion:
    """Also removes its staffing and takes it from people. A position that a saved schedule uses is kept hidden
    (old schedules still show its name), so the manager can always get rid of it."""
    from apps.deletions import location_setup as kept
    from apps.deletions import services
    from apps.deletions.snapshot import Taking
    from apps.scheduling.models import Shift

    company = position.company_id
    location = _lock_location(company, position.location_id)
    position = Position.objects.for_company(company).filter(pk=position.pk, removed_at__isnull=True).first()
    if position is None:
        raise HttpError(404, "Nie znaleziono.")
    taking = Taking()
    _leave_rules(position, "position", taking)
    # A deleted schedule that can still come back (docs/plan.md, section 87) uses it like a saved one.
    in_schedules = Shift.objects.for_company(company).filter(position=position).exists() or services.holds(
        company, position.pk
    )
    if not in_schedules:
        taking.take([position])
        position.delete()
    else:
        with_it = [
            StaffingRule.objects.for_company(company).filter(position=position),
            SpareStaffingRule.objects.for_company(company).filter(position=position),
            StaffingException.objects.for_company(company).filter(position=position),
            PositionExperience.objects.for_company(company).filter(position=position),
        ]
        taking.take(*with_it, EmployeeProfile.positions.through.objects.filter(position=position))
        for rows in with_it:
            rows.delete()
        position.employees.clear()
        taking.changing([position], "removed_at")
        position.removed_at = timezone.now()
        position.save(update_fields=["removed_at"])
    return services.record(
        kind=kept.POSITION,
        company_id=company,
        location=location,
        user=user,
        via=via,
        facts={"name": position.name},
        payload=taking.payload(position=position.pk, hidden=in_schedules),
    )


@transaction.atomic
def delete_shift_type(shift_type: ShiftType, user, *, via: str = SCREEN) -> Deletion:
    """Removes its staffing too. Saved schedules keep their shifts (with the hours copied)."""
    from apps.deletions import location_setup as kept
    from apps.deletions import services
    from apps.deletions.snapshot import Taking

    company = shift_type.company_id
    location = _lock_location(company, shift_type.location_id)
    shift_type = ShiftType.objects.for_company(company).filter(pk=shift_type.pk).first()
    if shift_type is None:
        raise HttpError(404, "Nie znaleziono.")
    taking = Taking()
    _leave_rules(shift_type, "shift_type", taking)
    taking.take([shift_type])
    pk = shift_type.pk
    shift_type.delete()
    return services.record(
        kind=kept.SHIFT_TYPE,
        company_id=company,
        location=location,
        user=user,
        via=via,
        facts={"name": shift_type.name},
        payload=taking.payload(shift_type=pk),
    )


@transaction.atomic
def delete_closure(closure: LocationClosure, user, *, via: str = SCREEN) -> Deletion:
    from apps.deletions import location_setup as kept
    from apps.deletions import services
    from apps.deletions.snapshot import Taking

    company = closure.company_id
    location = _lock_location(company, closure.location_id)
    closure = LocationClosure.objects.for_company(company).filter(pk=closure.pk).first()
    if closure is None:
        raise HttpError(404, "Nie znaleziono.")
    taking = Taking()
    taking.take([closure])
    day = closure.date
    closure.delete()
    return services.record(
        kind=kept.CLOSURE,
        company_id=company,
        location=location,
        user=user,
        via=via,
        facts={"date": day},
        payload=taking.payload(),
    )


class SpareSets:
    """Saving the weekly staffing writes the spare sets again from what the screen sent. Made right before that
    (it holds what they were), and `removed` right after writes down each set that is no longer there: "Usuń ten
    zestaw" and "Zapisz obsadę"."""

    def __init__(self, location: Location) -> None:
        from apps.deletions.snapshot import Taking

        self.location = location
        self.rows = SpareStaffingRule.objects.for_company(location.company_id).filter(location=location)
        self.before = sorted(set(self.rows.values_list("staffing_set", flat=True)))
        self.taking = Taking()
        self.taking.take(self.rows)

    def removed(self, user, *, via: str = SCREEN) -> list[Deletion]:
        from apps.deletions import location_setup as kept
        from apps.deletions import services

        left = set(self.rows.values_list("staffing_set", flat=True))
        copied = self.taking.gone().rows
        result = []
        for number in self.before:
            if number in left:
                continue
            rows = [row for row in copied if row["fields"]["staffing_set"] == number]
            result.append(
                services.record(
                    kind=kept.SHIFT_SET,
                    company_id=self.location.company_id,
                    location=self.location,
                    user=user,
                    via=via,
                    facts={"set": number},
                    payload={"rows": rows, "nulled": [], "changed": [], "made": [], "state": {"set": number}},
                )
            )
        return result
