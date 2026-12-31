"""Deleted parts of a location's settings and bringing them back: a position, a kind of shift, a closed day, a spare
set of shifts (`apps/staffing/deleting.py` deletes them; docs/plan.md, section 88).

Each comes back with the staffing and the people it had. A row about something that is gone by now (a shift of the
staffing, a person of the position) stays out, and the answer says so.
"""

from __future__ import annotations

from ninja.errors import HttpError

from apps.deletions.models import Deletion
from apps.deletions.snapshot import Back, loaded, relink, set_back
from apps.deletions.words import day
from apps.staffing.models import (
    MAIN_SET,
    EmployeeProfile,
    LocationClosure,
    Position,
    PositionExperience,
    ShiftType,
    SpareStaffingRule,
    StaffingRule,
    works_in_q,
)
from apps.tenancy.models import Location

POSITION, SHIFT_TYPE, CLOSURE, SHIFT_SET = "position", "shift_type", "closure", "shift_set"

LOCATION_GONE = "Tego lokalu już nie ma, więc to nie wróci."
POSITION_TAKEN = "W tym lokalu jest już stanowisko o tej nazwie. Zmień jego nazwę albo je usuń, jeśli ma wrócić dawne."
SHIFT_TYPE_TAKEN = "W tym lokalu jest już zmiana o tej nazwie. Zmień jej nazwę albo ją usuń, jeśli ma wrócić dawna."
CLOSURE_TAKEN = "Ten dzień jest już na liście dni zamknięcia."
SET_TAKEN = "Ten zestaw zapasowy jest już znowu zapisany. Usuń go, jeśli ma wrócić dawny."
SET_EMPTY = "Zmian albo stanowisk tego zestawu już nie ma, więc zestaw nie wróci."
CHANGED = "To zmieniło się od usunięcia, więc nie wróci. Nowsze zostaje."
PARTLY = "Część obsady i powiązań nie wróciła, bo zmian, stanowisk albo osób, których dotyczyły, już tu nie ma."


def _location(deletion: Deletion) -> Location:
    """The same lock as deleting (`staffing.deleting._lock_location`)."""
    location = None
    if deletion.location_id:
        company = deletion.company_id
        location = Location.objects.for_company(company).select_for_update().filter(pk=deletion.location_id).first()
    if location is None:
        raise HttpError(409, LOCATION_GONE)
    return location


def _without_stale(back: Back, location: Location) -> bool:
    """Leave out rows about positions that are hidden by now and about people who no longer work in the location.
    True when anything was left out (also by `loaded`, for rows whose shift, position or person is gone)."""
    company = location.company_id
    hidden = set(
        Position.objects.for_company(company)
        .filter(location=location, removed_at__isnull=False)
        .values_list("pk", flat=True)
    )
    here = set(
        EmployeeProfile.objects.for_company(company)
        .filter(works_in_q(location), removed_at__isnull=True)
        .values_list("pk", flat=True)
    )
    through = EmployeeProfile.positions.through
    kept = []
    for row in back.rows:
        position = getattr(row, "position_id", None)
        person = getattr(row, "employee_id", None) if isinstance(row, PositionExperience) else None
        if isinstance(row, through):
            person = row.employeeprofile_id
        if (position in hidden and not isinstance(row, Position)) or (person is not None and person not in here):
            back.dropped[type(row)._meta.label_lower] += 1
        else:
            kept.append(row)
    back.rows = kept
    return bool(back.dropped)


# ------------------------------------------------------------------------------------------------- a position


def position_title(deletion: Deletion) -> str:
    return f"Stanowisko „{deletion.facts['name']}”"


def restore_position(deletion: Deletion, user) -> list[str]:
    payload, company = deletion.payload, deletion.company_id
    location = _location(deletion)
    live = Position.objects.for_company(company).filter(location=location, removed_at__isnull=True)
    if live.filter(name=deletion.facts["name"]).exists():
        raise HttpError(409, POSITION_TAKEN)
    back = loaded(payload["rows"], company, payload.get("emptied", ()))
    if payload["state"]["hidden"]:
        # It was only hidden, because saved schedules use it: it is shown again, unless somebody has touched it since.
        if set_back([c for c in payload["changed"] if c["model"] == "staffing.position"]):
            raise HttpError(409, CHANGED)
    elif not back.of(Position):
        raise HttpError(409, CHANGED)
    partly = _without_stale(back, location)
    back.insert()
    relink(payload["nulled"])
    set_back([c for c in payload["changed"] if c["model"] != "staffing.position"])
    return [PARTLY] if partly else []


# ------------------------------------------------------------------------------------------- a kind of shift


def shift_type_title(deletion: Deletion) -> str:
    return f"Zmiana „{deletion.facts['name']}” z obsadą"


def restore_shift_type(deletion: Deletion, user) -> list[str]:
    payload, company = deletion.payload, deletion.company_id
    location = _location(deletion)
    if ShiftType.objects.for_company(company).filter(location=location, name=deletion.facts["name"]).exists():
        raise HttpError(409, SHIFT_TYPE_TAKEN)
    back = loaded(payload["rows"], company, payload.get("emptied", ()))
    if not back.of(ShiftType):
        raise HttpError(409, CHANGED)
    partly = _without_stale(back, location)
    back.insert()
    # Saved shifts of this kind show its name again, where nobody has given them another one.
    relink(payload["nulled"])
    set_back(payload["changed"])
    return [PARTLY] if partly else []


# ---------------------------------------------------------------------------------------------- a closed day


def closure_title(deletion: Deletion) -> str:
    return f"Dzień zamknięcia {day(deletion.facts['date'])}"


def restore_closure(deletion: Deletion, user) -> list[str]:
    payload, company = deletion.payload, deletion.company_id
    location = _location(deletion)
    taken = LocationClosure.objects.for_company(company).filter(location=location, date=deletion.facts["date"])
    if taken.exists():
        raise HttpError(409, CLOSURE_TAKEN)
    back = loaded(payload["rows"], company)
    if not back.rows:
        raise HttpError(409, LOCATION_GONE)
    back.insert()
    return []


# ---------------------------------------------------------------------------------------- a spare set of shifts


def set_title(deletion: Deletion) -> str:
    return f"Zestaw zapasowy {deletion.facts['set'] - MAIN_SET}"


def restore_set(deletion: Deletion, user) -> list[str]:
    payload, company = deletion.payload, deletion.company_id
    location = _location(deletion)
    number = deletion.facts["set"]
    if SpareStaffingRule.objects.for_company(company).filter(location=location, staffing_set=number).exists():
        raise HttpError(409, SET_TAKEN)
    back = loaded(payload["rows"], company)
    partly = _without_stale(back, location)
    # A spare set means something only on a weekday that has a main one.
    open_days = set(
        StaffingRule.objects.for_company(company).filter(location=location).values_list("weekday", flat=True)
    )
    rows = [row for row in back.rows if row.weekday in open_days]
    partly = partly or len(rows) != len(back.rows)
    back.rows = rows
    if not back.rows:
        raise HttpError(409, SET_EMPTY)
    back.insert()
    return [PARTLY] if partly else []
