"""What was deleted and restored, for "Historia zmian" (docs/plan.md 91). "Usunięte" keeps its entries for a
year and only while something can come back; here the record stays as long as the company's other changes.

Rates and supplements are left out: `history/pay.py` writes those as changes of the rate."""

from __future__ import annotations

from apps.deletions import people, rates
from apps.deletions.models import Deletion
from apps.history.services import change, record
from apps.staffing.models import EmployeeProfile

OF_PAY = (rates.POSITION_RATE, rates.PERSONAL_RATE, rates.SUPPLEMENT)
ROLE = "Rola w lokalu"
MANAGER, EMPLOYEE = "kierownik", "pracownik"


def _record(kind: str, row: Deletion, user, employee: EmployeeProfile | None) -> None:
    if row.kind in OF_PAY:
        return
    changes = []
    if row.kind == people.MANAGER:
        stays = EMPLOYEE if row.facts["left"] == "role" and employee is not None else ""
        before, after = (MANAGER, stays) if kind == "deleted" else (stays, MANAGER)
        changes = [change(ROLE, before, after)]
    record(
        kind,
        company_id=row.company_id,
        user=user,
        location=row.location,
        employee=employee,
        facts={"deleted": row.kind, **row.facts},
        changes=changes,
    )


def deleted(row: Deletion) -> None:
    """In the transaction of the deletion, right after its entry in "Usunięte"."""
    _record("deleted", row, row.deleted_by, row.employee)


def restored(row: Deletion, user, profile_id=None) -> None:
    """In the transaction that put the thing back. `profile_id`: the person who came back, when it was a person."""
    profiles = EmployeeProfile.objects.for_company(row.company_id)
    _record("restored", row, user, profiles.filter(pk=profile_id).first() if profile_id else row.employee)


def promoted(profile: EmployeeProfile, location, user) -> None:
    """Somebody who works in the location runs it from now on."""
    record(
        "manager_role",
        company_id=location.company_id,
        user=user,
        location=location,
        employee=profile,
        changes=[change(ROLE, EMPLOYEE, MANAGER)],
    )
