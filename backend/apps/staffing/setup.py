"""What a location still lacks before its first schedule, for many locations at once: the first four of the five steps
on the manager's screens (the fifth is its first period) and in the Grafikomat team's panel (docs/plan.md 111)."""

from collections.abc import Iterable
from typing import Literal
from uuid import UUID

from apps.staffing.models import EmployeeProfile, Position, ShiftType, StaffingRule

SetupStep = Literal["positions", "shift_types", "staffing", "employees"]
# In the order to do them.
STEPS: tuple[SetupStep, ...] = ("positions", "shift_types", "staffing", "employees")


def staffed_locations(location_ids: Iterable[UUID]) -> set[UUID]:
    """Locations among these where at least one active person works (main or extra location)."""
    ids = list(location_ids)
    active = EmployeeProfile.objects.filter(is_active=True)
    home = active.filter(home_location_id__in=ids).values_list("home_location_id", flat=True)
    extra = EmployeeProfile.extra_locations.through.objects.filter(
        location_id__in=ids, employeeprofile__is_active=True
    ).values_list("location_id", flat=True)
    return {*home, *extra}


def missing_steps(location_ids: Iterable[UUID]) -> dict[UUID, list[SetupStep]]:
    """For each location, the steps it still lacks (empty: ready to collect availability)."""
    ids = list(location_ids)
    if not ids:
        return {}
    done: dict[SetupStep, set[UUID]] = {
        "positions": set(
            Position.objects.filter(location_id__in=ids, removed_at__isnull=True).values_list("location_id", flat=True)
        ),
        "shift_types": set(ShiftType.objects.filter(location_id__in=ids).values_list("location_id", flat=True)),
        "staffing": set(StaffingRule.objects.filter(location_id__in=ids).values_list("location_id", flat=True)),
        "employees": staffed_locations(ids),
    }
    return {location_id: [step for step in STEPS if location_id not in done[step]] for location_id in ids}
