"""Location settings for the manager: positions, shifts and their hours, staffing per weekday with date
exceptions, and the location's employees (positions, hours, switched off)."""

import hashlib
import json
from datetime import date, time, timedelta
from typing import Literal
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.utils import timezone
from ninja import Field, Router, Schema
from ninja.errors import HttpError
from ninja.responses import Status

from apps.accounts.models import bank_account_ending, normalize_bank_account
from apps.core.names import by_surname, polish_order
from apps.core.schemas import ErrorOut
from apps.deletions import services as deletions
from apps.notifications.services import notify
from apps.rules.models import RuleSetting
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion, Shift
from apps.staffing import day_staffing, needed, removal
from apps.staffing.models import (
    MAIN_SET,
    MAX_SETS,
    DaySetChoice,
    EmployeeProfile,
    LocationClosure,
    Position,
    PositionExperience,
    ShiftType,
    SpareStaffingRule,
    StaffingException,
    StaffingRule,
    Weekday,
    works_in_q,
)
from apps.staffing.personal_data import PersonalData
from apps.staffing.targets import job_hours, month_days
from apps.tenancy import invitations
from apps.tenancy.context import TenantContext, context_for
from apps.tenancy.models import Invitation, InvitationStatus, Location, Membership, Role

router = Router(tags=["staffing"])

TOO_MANY_EXPERIENCED = "Doświadczonych nie może być więcej niż wszystkich osób na zmianie."

NEEDED_DAYS = 366

ShiftKind = Literal["fixed", "flexible"]
# 1 = początkujący, 2 = samodzielny, 3 = doświadczony. Only managers see it (never in employee endpoints).
ExperienceLevel = Literal[1, 2, 3]
# Percent of a full-time job (`JobSize`): the target of hours that is counted for each month by itself.
TargetFte = Literal[50, 75, 100]


class PositionIn(Schema):
    name: str = Field(min_length=1, max_length=100)


class PositionOut(Schema):
    id: UUID
    name: str
    employees: int


class ShiftTypeIn(Schema):
    name: str = Field(min_length=1, max_length=100)
    kind: ShiftKind = "fixed"
    # Fixed shifts need both; an end before the start means the shift ends the next morning.
    start_time: time | None = None
    end_time: time | None = None
    is_closing: bool = False


class ShiftTypeOut(Schema):
    id: UUID
    name: str
    kind: ShiftKind
    start_time: time | None
    end_time: time | None
    is_closing: bool


class StaffingCellIn(Schema):
    weekday: int = Field(ge=0, le=6)  # 0 = Monday
    shift_type_id: UUID
    position_id: UUID
    count: int = Field(ge=0, le=50)
    # How many of `count` must be experienced on this position.
    experienced: int = Field(0, ge=0, le=50)
    # Only for shifts with flexible hours.
    start_time: time | None = None
    end_time: time | None = None


class SpareStaffingCellIn(StaffingCellIn):
    # 2-5: a whole other set of shifts for that weekday, used on dates when it leaves fewer places empty.
    staffing_set: int = Field(ge=MAIN_SET + 1, le=MAX_SETS)


class StaffingIn(Schema):
    cells: list[StaffingCellIn] = Field(max_length=2000)  # the main set of shifts
    # The spare sets of shifts; left out = they stay as they are (a tab opened before they existed).
    spare: list[SpareStaffingCellIn] | None = Field(None, max_length=8000)


class StaffingCellOut(Schema):
    weekday: int
    shift_type_id: UUID
    position_id: UUID
    count: int
    experienced: int
    start_time: time | None
    end_time: time | None


class SpareStaffingCellOut(StaffingCellOut):
    staffing_set: int


class DayCellIn(Schema):
    shift_type_id: UUID
    position_id: UUID
    count: int = Field(ge=0, le=day_staffing.MAX_PEOPLE)  # 0 = nobody on that date
    experienced: int = Field(0, ge=0, le=50)
    # Other hours on that date only (required for a flexible shift that has none on that weekday).
    start_time: time | None = None
    end_time: time | None = None


class DayStaffingIn(Schema):
    """What one date needs. A shift and position left out goes back to the weekday's usual staffing."""

    cells: list[DayCellIn] = Field(max_length=500)
    note: str = Field("", max_length=200)
    # The set of shifts to use on this date whatever arranging would choose: 1 = the main one, 2-5 = a spare one (the
    # date then has no staffing of its own), 0 = arranging chooses again. Left out = the choice stays as it is.
    day_set: int | None = Field(None, ge=0, le=MAX_SETS)


class DaySetOut(Schema):
    date: date
    staffing_set: int


class StaffingExceptionOut(Schema):
    id: UUID
    date: date
    shift_type_id: UUID
    position_id: UUID
    count: int
    experienced: int
    start_time: time | None
    end_time: time | None
    note: str


class ClosureIn(Schema):
    date: date
    note: str = Field("", max_length=200)


class ClosureOut(Schema):
    id: UUID
    date: date
    note: str
    in_draft: bool = Field(
        False, description="An unpublished draft still has people on this day; arrange again to clear it."
    )
    in_published: bool = Field(False, description="The published schedule still has people on this day.")


class ArrangedOut(Schema):
    start: date
    end: date


class LocationSetupOut(Schema):
    positions: list[PositionOut]
    shift_types: list[ShiftTypeOut]
    staffing: list[StaffingCellOut]  # the main set of shifts of every weekday
    spare_staffing: list[SpareStaffingCellOut]  # other sets, for weekdays that have them
    exceptions: list[StaffingExceptionOut]
    day_sets: list[DaySetOut]  # dates with a set of shifts chosen by the manager
    closures: list[ClosureOut]
    # Periods (not over yet) that already have a schedule: staffing changed there works after arranging again.
    arranged: list[ArrangedOut]


class NeededSumOut(Schema):
    name: str
    shifts: int
    hours: float


class NeededArrangedOut(Schema):
    start: date
    end: date
    published: bool
    staffed_hours: float
    unstaffed_hours: float
    unstaffed_shifts: int


class NeededHoursOut(Schema):
    location_name: str
    date_from: date
    date_to: date
    # Everything the staffing asks for on these days, closed days left out.
    shifts: int
    hours: float
    by_position: list[NeededSumOut]
    by_shift: list[NeededSumOut]
    closed_days: list[date]
    # Days whose staffing was set in the calendar and differs from the weekday's.
    other_staffing_days: list[date]
    # Shifts with free hours that have none in the staffing: they are not in the sums.
    shifts_without_hours: list[str]
    # How many of these days have a spare set of shifts that arranging may take instead of the main one, which the
    # sums count: the arranged hours may then differ.
    days_with_spare_sets: int = 0
    # Schedules that already exist on these days (the newest version of each period).
    schedules: list[NeededArrangedOut]


class PositionLevel(Schema):
    position_id: UUID
    experience: ExperienceLevel


class EmployeeOut(Schema):
    revision: str
    id: UUID
    first_name: str
    last_name: str
    phone: str
    # For pay transfers (as written, any bank; "" when not given): the person enters it in "Twoje dane"; never shown to
    # other employees.
    bank_account: str = ""
    # The person also has an account in another company, so only they change their name and bank account number.
    other_company: bool = False
    # Whether this manager may change the name and the bank account number: the person themselves, whoever runs their
    # main location, and only the owner for a manager or an owner. (`other_company` stops everybody.)
    can_change_account: bool = True
    # The number may still be corrected: the person has not accepted any invitation and never worked here before.
    can_change_phone: bool = False
    position_ids: list[UUID]
    experience: ExperienceLevel
    # The level on each of the person's positions (the default `experience` unless set otherwise).
    position_experience: list[PositionLevel]
    max_hours_month: int | None
    # At most one of the two is set: the same number every month, or the hours of such a job (`GET /job-hours`).
    target_hours_month: int | None
    target_fte: TargetFte | None = None
    is_active: bool
    # True for the owner or a manager who also works shifts.
    is_manager: bool
    # The owner runs every location already, so there is nothing to promote them to and no role to take away.
    is_owner: bool = False
    # In a location's list: whether I may remove the person from it, and switch them off the schedule when it is their
    # main one (managers and the owner: only the owner may).
    can_remove: bool = True
    # Shifts from today on in drafts not published yet: switching the person off leaves them to be moved.
    draft_shifts: int = 0
    # The person's main location. In the list of another location the person works there as an extra location
    # (`is_home` false); `position_ids` are then their positions in the listed location only.
    home_location_id: UUID | None = None
    home_location_name: str = ""
    is_home: bool = True
    # Shifts from today on in published schedules: removing the person empties the ones that have not started.
    published_shifts: int = 0
    # The person's other locations (main and extra, without the listed one): removing them from the listed location
    # keeps them there.
    other_location_names: list[str] = Field(default_factory=list)
    # The person has not accepted any invitation of this company yet, so they cannot log in to it. Everything here can
    # be changed already, the phone number too.
    invited: bool = False
    # Their unanswered invitation to the listed location (also of someone who already works in another location).
    invitation_id: UUID | None = None


class EmployeeIn(Schema):
    revision: str | None = Field(None, max_length=64)
    # The name belongs to the person's account: changed only when the account is in this company alone.
    first_name: str | None = Field(None, max_length=80)
    last_name: str | None = Field(None, max_length=80)
    # Also on the account, with the same rules as the name (`EmployeeOut.can_change_account`); "" removes it. The person
    # gets a notification.
    bank_account: str | None = Field(None, max_length=200)
    # Only until the person accepts the invitation (to correct a typo). Then the number is their login, so only the
    # superadmin changes it (docs/spec.md, "Zmiana numeru telefonu").
    phone: str | None = Field(None, max_length=32)
    position_ids: list[UUID] | None = None
    experience: ExperienceLevel | None = None
    # Levels for single positions; replaces what was set before. A position left out gets the default level.
    position_experience: list[PositionLevel] | None = None
    # Send null to clear a limit.
    max_hours_month: int | None = Field(None, ge=1, le=400)
    target_hours_month: int | None = Field(None, ge=1, le=400)
    # A new target of either kind replaces the other one.
    target_fte: TargetFte | None = None
    is_active: bool | None = None
    # The location whose list the manager edits the person in: positions and their levels change only there.
    # Left out: the person's main location.
    location_id: UUID | None = None


# --------------------------------------------------------------------------------------------- helpers


def _manage(request, model, object_id) -> tuple[TenantContext, object, Location]:
    """Context for a location-owned object; only the location's managers may touch it."""
    ctx, obj = context_for(request, model, object_id)
    location = obj if isinstance(obj, Location) else obj.location
    ctx.require_manager_of(location)
    return ctx, obj, location


def _change(request, model, object_id):
    ctx, obj, location = _manage(request, model, object_id)
    ctx.require_writable()
    if isinstance(obj, Position) and obj.removed_at is not None:
        raise HttpError(404, "Nie znaleziono.")
    return ctx, obj, location


def _positions(ctx: TenantContext, location: Location):
    """The location's positions without the removed ones (those live on only in old schedules)."""
    return ctx.qs(Position).filter(location=location, removed_at__isnull=True)


def _position_out(position: Position, counts: dict) -> PositionOut:
    return PositionOut(id=position.pk, name=position.name, employees=counts.get(position.pk, 0))


def _shift_type_out(st: ShiftType) -> ShiftTypeOut:
    return ShiftTypeOut(
        id=st.pk, name=st.name, kind=st.kind, start_time=st.start_time, end_time=st.end_time, is_closing=st.is_closing
    )


def _exception_out(exc: StaffingException) -> StaffingExceptionOut:
    return StaffingExceptionOut(
        id=exc.pk,
        date=exc.date,
        shift_type_id=exc.shift_type_id,
        position_id=exc.position_id,
        count=exc.count,
        experienced=exc.experienced,
        start_time=exc.start_time,
        end_time=exc.end_time,
        note=exc.note,
    )


def _staffing_fields(rule: StaffingRule | SpareStaffingRule) -> dict:
    return {
        "weekday": rule.weekday,
        "shift_type_id": rule.shift_type_id,
        "position_id": rule.position_id,
        "count": rule.count,
        "experienced": rule.experienced,
        "start_time": rule.start_time,
        "end_time": rule.end_time,
    }


def _setup_out(ctx: TenantContext, location: Location) -> LocationSetupOut:
    positions = list(_positions(ctx, location).order_by("name"))
    counts: dict = {}
    links = EmployeeProfile.positions.through.objects.filter(  # tenant-ok: links of this location's positions
        position__in=positions, employeeprofile__is_active=True
    )
    for position_id in links.values_list("position_id", flat=True):
        counts[position_id] = counts.get(position_id, 0) + 1
    return LocationSetupOut(
        positions=[_position_out(p, counts) for p in positions],
        shift_types=[_shift_type_out(s) for s in ctx.qs(ShiftType).filter(location=location).order_by("start_time")],
        staffing=[
            StaffingCellOut(**_staffing_fields(r))
            for r in ctx.qs(StaffingRule).filter(location=location).order_by("weekday")
        ],
        spare_staffing=[
            SpareStaffingCellOut(staffing_set=r.staffing_set, **_staffing_fields(r))
            # A version without spare sets hides a position and leaves its rows here (rollback, docs/plan.md 83).
            for r in ctx.qs(SpareStaffingRule)
            .filter(location=location, position__removed_at__isnull=True)
            .order_by("weekday")
        ],
        exceptions=[
            _exception_out(e) for e in ctx.qs(StaffingException).filter(location=location).order_by("date", "pk")
        ],
        day_sets=[
            DaySetOut(date=day, staffing_set=number)
            for day, number in ctx.qs(DaySetChoice)
            .filter(location=location, date__gte=timezone.localdate())
            .order_by("date")
            .values_list("date", "staffing_set")
        ],
        closures=_closures_out(ctx, location),
        arranged=[
            ArrangedOut(start=start, end=end)
            for start, end in ctx.qs(SchedulePeriod)
            .filter(
                location=location,
                end__gte=timezone.localdate(),
                versions__status__in=[ScheduleVersion.Status.DRAFT, ScheduleVersion.Status.PUBLISHED],
            )
            .exclude(status=SchedulePeriod.Status.COLLECTING)
            .values_list("start", "end")
            .distinct()
            .order_by("start")
        ],
    )


@router.get(
    "/locations/{location_id}/needed-hours", response={200: NeededHoursOut, 400: ErrorOut, 403: ErrorOut, 404: ErrorOut}
)
def needed_hours(request, location_id: UUID, date_from: date, date_to: date):
    """Hours of work the location's staffing asks for on these days, also before there is a schedule."""
    _, location, _ = _manage(request, Location, location_id)
    if not 0 <= (date_to - date_from).days < NEEDED_DAYS:
        raise HttpError(400, "Podaj dni od najwcześniejszego do najpóźniejszego, najwyżej rok naraz.")
    found = needed.needed(location, date_from, date_to)

    def sums(parts: dict[str, needed.Sum]) -> list[NeededSumOut]:
        rows = [NeededSumOut(name=name, shifts=s.shifts, hours=round(s.hours, 2)) for name, s in parts.items()]
        return sorted(rows, key=lambda row: (-row.hours, polish_order(row.name)))

    return NeededHoursOut(
        location_name=location.name,
        date_from=date_from,
        date_to=date_to,
        shifts=found.total.shifts,
        hours=round(found.total.hours, 2),
        by_position=sums(found.by_position),
        by_shift=sums(found.by_shift),
        closed_days=found.closed,
        other_staffing_days=found.different,
        shifts_without_hours=sorted(found.without_hours, key=polish_order),
        days_with_spare_sets=len(found.may_take_spare),
        schedules=[
            NeededArrangedOut(
                start=s.start,
                end=s.end,
                published=s.published,
                staffed_hours=round(s.staffed.hours, 2),
                unstaffed_hours=round(s.empty.hours, 2),
                unstaffed_shifts=s.empty.shifts,
            )
            for s in needed.arranged(location, date_from, date_to)
        ],
    )


def _check_hours(start: time | None, end: time | None, required: bool, what: str) -> None:
    if (start is None) != (end is None):
        raise HttpError(400, f"{what}: podaj godzinę początku i końca albo żadnej.")
    if required and start is None:
        raise HttpError(400, f"{what}: podaj godziny zmiany.")
    if start is not None and start == end:
        raise HttpError(400, f"{what}: początek i koniec nie mogą być o tej samej godzinie.")


def _unique(save, message: str):
    try:
        with transaction.atomic():
            return save()
    except IntegrityError as exc:
        raise HttpError(409, message) from exc


# --------------------------------------------------------------------------------------------- setup


@router.get("/locations/{location_id}/setup", response={200: LocationSetupOut, 403: ErrorOut, 404: ErrorOut})
def location_setup(request, location_id: UUID):
    """Everything the location settings screen shows."""
    ctx, location, _ = _manage(request, Location, location_id)
    return _setup_out(ctx, location)


@router.post(
    "/locations/{location_id}/positions",
    response={201: PositionOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def create_position(request, location_id: UUID, payload: PositionIn):
    ctx, location, _ = _change(request, Location, location_id)
    name = payload.name.strip()
    if not name:
        raise HttpError(400, "Podaj nazwę stanowiska.")
    position = _unique(
        lambda: Position.objects.for_company(ctx.company).create(company=ctx.company, location=location, name=name),
        "Takie stanowisko już jest w tym lokalu.",
    )
    return Status(201, _position_out(position, {}))


@router.patch(
    "/positions/{position_id}",
    response={200: PositionOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def update_position(request, position_id: UUID, payload: PositionIn):
    _, position, _ = _change(request, Position, position_id)
    name = payload.name.strip()
    if not name:
        raise HttpError(400, "Podaj nazwę stanowiska.")
    position.name = name
    _unique(lambda: position.save(update_fields=["name"]), "Takie stanowisko już jest w tym lokalu.")
    return _position_out(position, {})


def _check_rule_references(ctx: TenantContext, obj: Position | ShiftType, param: str) -> None:
    # Serialize against saving the location's rules, which store these references in JSON.
    ctx.qs(Location).select_for_update().get(pk=obj.location_id)
    references = ctx.qs(RuleSetting).filter(location_id=obj.location_id, **{f"params__{param}": str(obj.pk)})
    if references.filter(enabled=True).exists():
        what = "tego stanowiska" if param == "position" else "tej zmiany"
        raise HttpError(409, f"Najpierw zmień lub wyłącz zasadę lokalu, która używa {what}.")
    for rule in references:
        del rule.params[param]
        rule.save(update_fields=["params"])


@router.delete(
    "/positions/{position_id}", response={204: None, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut}
)
def delete_position(request, position_id: UUID):
    """Also removes its staffing and takes it from people. A position that a saved schedule uses is kept hidden
    (old schedules still show its name), so the manager can always get rid of it."""
    ctx, position, _ = _change(request, Position, position_id)
    with transaction.atomic():
        _check_rule_references(ctx, position, "position")
        # A deleted schedule that can still come back (docs/plan.md, section 87) uses it like a saved one.
        in_schedules = ctx.qs(Shift).filter(position=position).exists() or deletions.holds(ctx.company.pk, position.pk)
        if not in_schedules:
            position.delete()
        else:
            ctx.qs(StaffingRule).filter(position=position).delete()
            ctx.qs(SpareStaffingRule).filter(position=position).delete()
            ctx.qs(StaffingException).filter(position=position).delete()
            ctx.qs(PositionExperience).filter(position=position).delete()
            position.employees.clear()
            position.removed_at = timezone.now()
            position.save(update_fields=["removed_at"])
    return Status(204, None)


def _apply_shift_type(st: ShiftType, payload: ShiftTypeIn) -> None:
    name = payload.name.strip()
    if not name:
        raise HttpError(400, "Podaj nazwę zmiany.")
    fixed = payload.kind == ShiftType.Kind.FIXED
    _check_hours(payload.start_time, payload.end_time, fixed, f"Zmiana „{name}”")
    st.name, st.kind, st.is_closing = name, payload.kind, payload.is_closing
    st.start_time, st.end_time = payload.start_time, payload.end_time


@router.post(
    "/locations/{location_id}/shift-types",
    response={201: ShiftTypeOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def create_shift_type(request, location_id: UUID, payload: ShiftTypeIn):
    ctx, location, _ = _change(request, Location, location_id)
    st = ShiftType(company=ctx.company, location=location)
    _apply_shift_type(st, payload)
    _unique(st.save, "Zmiana o tej nazwie już jest w tym lokalu.")
    return Status(201, _shift_type_out(st))


@router.patch(
    "/shift-types/{shift_type_id}",
    response={200: ShiftTypeOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def update_shift_type(request, shift_type_id: UUID, payload: ShiftTypeIn):
    """New hours apply to schedules arranged from now on; saved schedules keep the hours they had."""
    _, st, _ = _change(request, ShiftType, shift_type_id)
    _apply_shift_type(st, payload)
    _unique(st.save, "Zmiana o tej nazwie już jest w tym lokalu.")
    return _shift_type_out(st)


@router.delete(
    "/shift-types/{shift_type_id}", response={204: None, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut}
)
def delete_shift_type(request, shift_type_id: UUID):
    """Removes its staffing too. Saved schedules keep their shifts (with the hours copied)."""
    ctx, st, _ = _change(request, ShiftType, shift_type_id)
    with transaction.atomic():
        _check_rule_references(ctx, st, "shift_type")
        st.delete()
    return Status(204, None)


@router.put(
    "/locations/{location_id}/staffing",
    response={200: LocationSetupOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut},
)
def save_staffing(request, location_id: UUID, payload: StaffingIn):
    """The whole weekly table at once: how many people of each position every shift needs on each weekday, and the spare
    sets of shifts. Cells with 0 (or left out) mean nobody."""
    ctx, location, _ = _change(request, Location, location_id)
    shift_types = {st.pk: st for st in ctx.qs(ShiftType).filter(location=location)}
    positions = {p.pk: p for p in _positions(ctx, location)}
    rows: dict[tuple, StaffingRule | SpareStaffingRule] = {}
    for cell in [*payload.cells, *(payload.spare or [])]:
        number, model, which = MAIN_SET, StaffingRule, {}
        if isinstance(cell, SpareStaffingCellIn):
            number, model, which = cell.staffing_set, SpareStaffingRule, {"staffing_set": cell.staffing_set}
        st, position = shift_types.get(cell.shift_type_id), positions.get(cell.position_id)
        if st is None or position is None:
            raise HttpError(400, "Obsada może dotyczyć tylko zmian i stanowisk tego lokalu.")
        if not cell.count:
            continue
        if cell.experienced > cell.count:
            raise HttpError(400, TOO_MANY_EXPERIENCED)
        flexible = st.kind == ShiftType.Kind.FLEXIBLE
        start, end = (cell.start_time, cell.end_time) if flexible else (None, None)
        _check_hours(start, end, False, f"Zmiana „{st.name}”")
        rows[(number, cell.weekday, st.pk, position.pk)] = model(
            company=ctx.company,
            location=location,
            weekday=cell.weekday,
            shift_type=st,
            position=position,
            count=cell.count,
            experienced=cell.experienced,
            start_time=start,
            end_time=end,
            **which,
        )
    main_days = {weekday for number, weekday, *_ in rows if number == MAIN_SET}
    for number, weekday, *_ in rows:
        if weekday not in main_days:
            raise HttpError(
                400,
                f"{Weekday(weekday).label.capitalize()} ma zestaw zapasowy {number - 1}, ale główny jest pusty. "
                "Uzupełnij główny zestaw tego dnia albo wyłącz zapasowy.",
            )
    with transaction.atomic():
        ctx.qs(StaffingRule).filter(location=location).delete()
        if payload.spare is not None:
            ctx.qs(SpareStaffingRule).filter(location=location).delete()
        for row in rows.values():
            row.save()
    return _setup_out(ctx, location)


@router.put(
    "/locations/{location_id}/staffing-days/{day}",
    response={200: LocationSetupOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut},
)
def save_day_staffing(request, location_id: UUID, day: date, payload: DayStaffingIn):
    """Staffing of one date (e.g. Christmas Eve), set from the calendar. It replaces the weekday's staffing for the
    shifts and positions that differ; everything left out, or equal to the usual, follows the weekday again."""
    ctx, location, _ = _change(request, Location, location_id)
    if abs((day - timezone.localdate()).days) > 2 * 366:
        raise HttpError(400, "Obsadę można ustawić na dzień najwyżej dwa lata od dziś. Sprawdź rok.")
    shift_types = {st.pk: st for st in ctx.qs(ShiftType).filter(location=location)}
    positions = {p.pk: p for p in ctx.qs(Position).filter(location=location)}
    cells = {}
    for cell in payload.cells:
        st, position = shift_types.get(cell.shift_type_id), positions.get(cell.position_id)
        if st is None or position is None:
            raise HttpError(400, "Obsada może dotyczyć tylko zmian i stanowisk tego lokalu.")
        if cell.experienced > cell.count:
            raise HttpError(400, TOO_MANY_EXPERIENCED)
        _check_hours(cell.start_time, cell.end_time, False, f"Zmiana „{st.name}”")
        cells[(st.pk, position.pk)] = cell
    note = payload.note.strip()
    spare = payload.day_set is not None and payload.day_set > MAIN_SET
    if spare:
        if payload.day_set not in day_staffing.weekly_sets(ctx.company.pk, location.pk)[day.weekday()]:
            raise HttpError(400, "Tego zestawu zapasowego nie ma w tym dniu tygodnia. Wybierz inny zestaw.")
        cells = {}  # a spare set is used whole: other numbers for the date would be changes of the main one
    with transaction.atomic():
        removal.lock_company(ctx.company.pk)  # an accepted plan of the assistant compares and saves under it
        if payload.day_set is not None:
            day_staffing.choose_day_set(location, day, payload.day_set or None)
        for exc in ctx.qs(StaffingException).filter(location=location, date=day):
            if (exc.shift_type_id, exc.position_id) not in cells:
                exc.delete()
        for (st_id, position_id), cell in cells.items():
            st, position = shift_types[st_id], positions[position_id]
            day_staffing.save_day_cell(
                location,
                day,
                st,
                position,
                count=cell.count,
                experienced=cell.experienced,
                start=cell.start_time,
                end=cell.end_time,
                note=note,
            )
            if cell.count and None in day_staffing.day_hours(location, day, st, position):
                raise HttpError(400, f"Zmiana „{st.name}” ma dowolne godziny. Podaj, od której do której.")
    return _setup_out(ctx, location)


@router.post(
    "/locations/{location_id}/closures",
    response={201: ClosureOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def create_closure(request, location_id: UUID, payload: ClosureIn):
    """A day the location is closed: the generator schedules nobody there that day."""
    ctx, location, _ = _change(request, Location, location_id)
    if abs((payload.date - timezone.localdate()).days) > 2 * 366:
        raise HttpError(400, "Dzień zamknięcia może być najwyżej dwa lata od dziś. Sprawdź rok.")
    with transaction.atomic():
        removal.lock_company(ctx.company.pk)
        closure = day_staffing.close(location, payload.date, payload.note)
    return Status(201, _closures_out(ctx, location, [closure])[0])


@router.delete("/closures/{closure_id}", response={204: None, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut})
def delete_closure(request, closure_id: UUID):
    ctx, closure, _ = _change(request, LocationClosure, closure_id)
    with transaction.atomic():
        removal.lock_company(ctx.company.pk)
        closure.delete()
    return Status(204, None)


# --------------------------------------------------------------------------------------------- employees


def _employee_out(
    profile: EmployeeProfile,
    position_ids: list,
    levels: dict | None = None,
    location: Location | None = None,
    here: set | None = None,
    other_company: bool | None = None,
    waiting: dict[str, UUID] | None = None,
    *,
    personal: PersonalData,
) -> EmployeeOut:
    """`position_ids`: all of the person's positions (the revision covers them all). With `location`, only that
    location's positions are shown. `waiting`: `_waiting_invitations` of the listed location. `personal`: whose name and
    bank account number the manager who asks may change."""
    levels = levels or {}
    user = profile.membership.user
    if other_company is None:
        other_company = user.memberships.exclude(company_id=profile.company_id).exists()  # tenant-ok: only exists
    # Include settings stored on the account and position links as well as the profile row.
    snapshot = (
        user.first_name,
        user.last_name,
        user.bank_account,
        user.shown_phone,
        profile.experience,
        profile.is_active,
        profile.max_hours_month,
        profile.target_hours_month,
        profile.target_fte,
        sorted((str(pid), levels.get(pid, profile.experience)) for pid in position_ids),
    )
    home = profile.home_location
    if location is not None:
        if here is None:
            positions = Position.objects.for_company(profile.company_id).filter(
                location=location, removed_at__isnull=True
            )
            here = set(positions.values_list("pk", flat=True))
        position_ids = [pid for pid in position_ids if pid in here]
    listed = location or home
    others = sorted(loc.name for loc in [home, *profile.extra_locations.all()] if loc.pk != listed.pk)
    if waiting is None:
        waiting = _waiting_invitations(listed, user.shown_phone)
    return EmployeeOut(
        home_location_id=home.pk,
        home_location_name=home.name,
        is_home=location is None or location.pk == home.pk,
        other_location_names=others,
        revision=hashlib.sha256(json.dumps(snapshot).encode()).hexdigest(),
        id=profile.pk,
        first_name=user.first_name,
        last_name=user.last_name,
        phone=user.shown_phone,
        invited=bool(user.invited_phone),
        invitation_id=waiting.get(user.shown_phone),
        bank_account=user.bank_account,
        other_company=other_company,
        can_change_account=personal.why_not_change(profile) is None,
        can_change_phone=personal.manages_main_location(profile) and invitations.number_can_change(profile),
        position_ids=position_ids,
        experience=profile.experience,
        position_experience=[
            PositionLevel(position_id=pid, experience=levels.get(pid, profile.experience)) for pid in position_ids
        ],
        max_hours_month=profile.max_hours_month,
        target_hours_month=profile.target_hours_month,
        target_fte=profile.target_fte,
        is_active=profile.is_active,
        is_manager=profile.membership.is_manager,
        is_owner=profile.membership.role == Role.OWNER,
    )


def _waiting_invitations(location: Location, phone: str | None = None) -> dict[str, UUID]:
    """Phone number -> its unanswered invitation to work in the location."""
    rows = Invitation.objects.for_company(location.company_id).filter(
        location=location, role=Role.EMPLOYEE, status=InvitationStatus.PENDING
    )
    if phone is not None:
        rows = rows.filter(phone_e164=phone)
    return dict(rows.values_list("phone_e164", "pk"))


def _position_ids(profiles) -> dict:
    result: dict = {p.pk: [] for p in profiles}
    links = EmployeeProfile.positions.through.objects.filter(  # tenant-ok: links of profiles read via ctx
        employeeprofile_id__in=list(result)
    ).order_by("position__name")
    for profile_id, position_id in links.values_list("employeeprofile_id", "position_id"):
        result[profile_id].append(position_id)
    return result


def _position_levels(profiles) -> dict:
    """profile id -> {position id -> level set for that position}."""
    result: dict = {p.pk: {} for p in profiles}
    rows = PositionExperience.objects.filter(employee_id__in=list(result))  # tenant-ok: profiles read via ctx
    for profile_id, position_id, level in rows.values_list("employee_id", "position_id", "level"):
        result[profile_id][position_id] = level
    return result


JOB_HOURS_MONTHS = 12


class JobHoursOut(Schema):
    year: int
    month: int
    full: float
    three_quarters: float
    half: float


@router.get("/job-hours", response=list[JobHoursOut])
def job_hours_by_month(request):
    """Hours of a full, 3/4 and 1/2 job in this month and the next ones: working days without public holidays, the same
    for everyone (docs/plan.md, section 72)."""
    rows = []
    first, last = month_days(timezone.localdate().year, timezone.localdate().month)
    for _ in range(JOB_HOURS_MONTHS):
        full, three_quarters, half = (job_hours(fte, first, last) for fte in (100, 75, 50))
        rows.append(
            JobHoursOut(year=first.year, month=first.month, full=full, three_quarters=three_quarters, half=half)
        )
        following = last + timedelta(days=1)
        first, last = month_days(following.year, following.month)
    return rows


@router.get("/locations/{location_id}/employees", response={200: list[EmployeeOut], 403: ErrorOut, 404: ErrorOut})
def location_employees(request, location_id: UUID):
    """People who work in this location (as their main location or an extra one): active first, then switched
    off; by surname."""
    ctx, location, _ = _manage(request, Location, location_id)
    profiles = list(
        ctx.qs(EmployeeProfile)
        .filter(works_in_q(location), removed_at__isnull=True)
        .select_related("membership__user", "home_location")
        .prefetch_related("extra_locations", "membership__locations")
        .order_by("pk")
    )
    profiles.sort(key=lambda p: (not p.is_active, by_surname(p.membership.user)))
    positions = _position_ids(profiles)
    levels = _position_levels(profiles)
    drafts = _upcoming_shifts(ctx, profiles, ScheduleVersion.Status.DRAFT)
    published = _upcoming_shifts(ctx, profiles, ScheduleVersion.Status.PUBLISHED)
    here = set(_positions(ctx, location).values_list("pk", flat=True))
    users = [p.membership.user_id for p in profiles]
    elsewhere = set(
        Membership.objects.filter(user_id__in=users)  # tenant-ok: only whether these people have another company
        .exclude(company=ctx.company)
        .values_list("user_id", flat=True)
    )
    waiting = _waiting_invitations(location)
    personal = PersonalData(ctx, profiles)
    return [
        _employee_out(
            p,
            positions[p.pk],
            levels[p.pk],
            location,
            here,
            p.membership.user_id in elsewhere,
            waiting,
            personal=personal,
        ).model_copy(
            update={
                "draft_shifts": drafts.get(p.pk, 0),
                "published_shifts": published.get(p.pk, 0),
                "can_remove": removal.may_remove(
                    ctx.membership, p.membership, location, waiting=p.membership.user.shown_phone in waiting
                ),
            }
        )
        for p in profiles
    ]


def _closures_out(ctx: TenantContext, location: Location, closures=None) -> list[ClosureOut]:
    """Closed days, each saying whether a draft or the published schedule still has someone working that day.
    Past days are frozen (arranging again keeps them), so they never get the warning."""
    if closures is None:
        closures = list(ctx.qs(LocationClosure).filter(location=location).order_by("date"))
    worked = set(
        ctx.qs(Assignment)
        .filter(
            shift__location=location,
            shift__date__in=[c.date for c in closures],
            shift__date__gte=timezone.localdate(),
            shift__version__status__in=[ScheduleVersion.Status.DRAFT, ScheduleVersion.Status.PUBLISHED],
            employee__isnull=False,
        )
        .values_list("shift__date", "shift__version__status")
        .distinct()
    )
    return [
        ClosureOut(
            id=c.pk,
            date=c.date,
            note=c.note,
            in_draft=(c.date, ScheduleVersion.Status.DRAFT) in worked,
            in_published=(c.date, ScheduleVersion.Status.PUBLISHED) in worked,
        )
        for c in closures
    ]


def _upcoming_shifts(ctx: TenantContext, profiles, status: str) -> dict:
    """profile id -> number of shifts from today on in drafts (not yet published) or in published schedules."""
    rows = (
        ctx.qs(Assignment)
        .filter(
            employee__in=profiles,
            shift__version__status=status,
            shift__date__gte=timezone.localdate(),
        )
        .values("employee")
        .annotate(n=Count("pk"))
        .order_by()
    )
    return {row["employee"]: row["n"] for row in rows}


def _person_in_list(ctx: TenantContext, profile_id: UUID, location: Location | None = None) -> EmployeeOut:
    """One person as they are now, for the manager who asks."""
    profile = ctx.qs(EmployeeProfile).select_related("membership__user", "home_location").get(pk=profile_id)
    return _employee_out(
        profile,
        _position_ids([profile])[profile.pk],
        _position_levels([profile])[profile.pk],
        location,
        personal=PersonalData(ctx, [profile]),
    )


@router.post(
    "/locations/{location_id}/employees/me",
    response={200: EmployeeOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def add_myself_as_employee(request, location_id: UUID):
    """A manager who also works shifts adds themselves to the schedule of a location they manage, with every
    position of the location (they can stand in for anyone; positions can be narrowed afterwards)."""
    ctx, location, _ = _change(request, Location, location_id)
    if ctx.is_support:
        raise HttpError(403, "Konto zespołu Grafikomatu nie pracuje na zmianach, więc nie dopiszesz go do grafiku.")
    with transaction.atomic():
        removal.lock_company(ctx.company.pk)
        profile = ctx.qs(EmployeeProfile).select_related("home_location").filter(membership=ctx.membership).first()
        if profile is None:
            profile = EmployeeProfile.objects.for_company(ctx.company).create(
                company=ctx.company, membership=ctx.membership, home_location=location
            )
            profile.positions.set(_positions(ctx, location))
        elif profile.removed_at is not None:
            removal.restore_employee(profile, location)
            profile.positions.set(_positions(ctx, location))
        elif not profile.works_in(location):
            # Working in another location already: this one becomes an extra location (docs/plan.md, section 27).
            profile.extra_locations.add(location)
            profile.positions.add(*_positions(ctx, location))
        elif profile.is_active:
            raise HttpError(409, "Jesteś już na liście pracowników tego lokalu.")
        else:
            profile.is_active = True
            profile.save(update_fields=["is_active"])
        # An invitation of their own number to this location has nothing left to ask.
        ctx.qs(Invitation).filter(
            location=location, phone_e164=ctx.user.phone_e164, role=Role.EMPLOYEE, status=InvitationStatus.PENDING
        ).update(status=InvitationStatus.ACCEPTED, decided_at=timezone.now())
    return _person_in_list(ctx, profile.pk, location)


def _changed_account(ctx: TenantContext, profile: EmployeeProfile, payload: EmployeeIn):
    """The person's account with the new name and bank account number applied (not saved) and the names of the
    changed fields, or None when nothing changes.

    Not every manager of the person may do it (`PersonalData.why_not_change`). The account is shared by every company
    the person works for, so nothing changes when the person also has another company."""
    user = profile.membership.user
    first = payload.first_name.strip() if payload.first_name is not None else user.first_name
    last = payload.last_name.strip() if payload.last_name is not None else user.last_name
    account = user.bank_account
    if payload.bank_account is not None:
        try:
            account = normalize_bank_account(payload.bank_account)
        except ValidationError as exc:
            raise HttpError(400, exc.messages[0]) from exc
    new = {"first_name": first, "last_name": last, "bank_account": account}
    changed = [name for name, value in new.items() if value != getattr(user, name)]
    if not changed:
        return None
    PersonalData(ctx, [profile]).require_change(profile)
    if not first and {"first_name", "last_name"} & set(changed):
        raise HttpError(400, "Wpisz imię.")
    if user.memberships.exclude(company=ctx.company).exists():  # tenant-ok: only checks other companies exist
        what = "imię"
        if "bank_account" in changed:
            what = "numer konta" if changed == ["bank_account"] else "imię i numer konta"
        raise HttpError(409, f"Ta osoba ma konto także w innej firmie, więc {what} może zmienić tylko ona sama.")
    for name in changed:
        setattr(user, name, new[name])
    return user, changed


@router.patch(
    "/employees/{employee_id}",
    response={200: EmployeeOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
@transaction.atomic
def update_employee(request, employee_id: UUID, payload: EmployeeIn):
    """Name, positions, experience level, monthly maximum and target, or switching the person off
    (history stays). The same for a person who has not accepted the invitation yet, and then also the phone number."""
    ctx, profile = context_for(request, EmployeeProfile, employee_id)
    if payload.phone is not None or payload.is_active is not None:
        # Another manager may be inviting the new number, or the owner making this person a manager, right now.
        removal.lock_company(ctx.company.pk)
    profile = removal.lock_person(profile)
    location = profile.home_location
    if payload.location_id is not None and payload.location_id != location.pk:
        location = ctx.get(Location, pk=payload.location_id)
        if not profile.works_in(location):
            raise HttpError(404, "Ta osoba nie pracuje w tym lokalu.")
    ctx.require_manager_of(location)
    ctx.require_writable()
    if profile.removed_at is not None:
        raise HttpError(404, "Nie znaleziono.")
    if payload.revision is not None and _person_in_list(ctx, profile.pk).revision != payload.revision:
        raise HttpError(409, "Ktoś zmienił dane tej osoby. Zamknij formularz i otwórz go ponownie.")
    sent = set(payload.model_fields_set)
    if payload.target_fte is not None and payload.target_hours_month is not None:
        raise HttpError(400, "Wybierz etat albo wpisz własny cel godzin, nie oba naraz.")
    if payload.target_fte is not None:
        sent.add("target_hours_month")  # cleared: the job replaces the number
    elif payload.target_hours_month is not None:
        sent.add("target_fte")
    # Experience, monthly hours and switching off are shared by all the person's locations: only the manager of
    # the main location changes them (the other locations' schedules depend on them too).
    shared = {
        "experience": payload.experience if payload.experience is not None else profile.experience,
        "max_hours_month": payload.max_hours_month,
        "target_hours_month": payload.target_hours_month,
        "target_fte": payload.target_fte,
        "is_active": payload.is_active if payload.is_active is not None else profile.is_active,
    }
    changed = {f for f, value in shared.items() if f in sent and value != getattr(profile, f)}
    if changed and location.pk != profile.home_location_id:
        raise HttpError(
            409,
            "Doświadczenie, godziny i wyłączenie z grafiku ustawia kierownik lokalu głównego tej osoby "
            f"({profile.home_location.name}).",
        )
    if "is_active" in changed:
        waiting = bool(_waiting_invitations(location, profile.membership.user.shown_phone))
        if not removal.may_remove(ctx.membership, profile.membership, location, waiting=waiting):
            raise HttpError(403, removal.ONLY_THE_OWNER_SWITCHES)
    if payload.phone is not None:
        if location.pk != profile.home_location_id:
            raise HttpError(409, f"Numer poprawia kierownik lokalu głównego tej osoby ({profile.home_location.name}).")
        invitations.change_invited_phone(ctx, profile, payload.phone)
    for field_name in changed:
        setattr(profile, field_name, shared[field_name])
    if (
        profile.max_hours_month is not None
        and profile.target_hours_month is not None
        and profile.target_hours_month > profile.max_hours_month
    ):
        raise HttpError(400, "Cel godzin nie może być większy niż maksimum.")
    account = _changed_account(ctx, profile, payload)
    with transaction.atomic():
        if account is not None:
            user, fields = account
            user.save(update_fields=fields)
            if user.invited_phone:
                # The invitation shows the same name until the person answers it.
                ctx.qs(Invitation).filter(phone_e164=user.invited_phone, status=InvitationStatus.PENDING).update(
                    first_name=user.first_name, last_name=user.last_name
                )
            if "bank_account" in fields and user.pk != request.user.pk:
                # Someone else changed where the person's pay goes: they should know (only the last digits).
                notify(
                    ctx.company.pk, [user.pk], "bank_account_set", {"ending": bank_account_ending(user.bank_account)}
                )
        profile.save()
        here = set(_positions(ctx, location).values_list("pk", flat=True))
        if "position_ids" in sent and payload.position_ids is not None:
            # Only this location's positions change; the person keeps their positions in other locations.
            positions = list(_positions(ctx, location).filter(pk__in=payload.position_ids))
            if len(positions) != len(set(payload.position_ids)):
                raise HttpError(400, "Wybierz stanowiska z lokalu tej osoby.")
            elsewhere = list(profile.positions.exclude(location=location))
            profile.positions.set([*elsewhere, *positions])
        own = set(profile.positions.values_list("pk", flat=True))
        if "position_experience" in sent and payload.position_experience is not None:
            wanted = {item.position_id: item.experience for item in payload.position_experience}
            if not set(wanted) <= own & here:
                raise HttpError(400, "Stopień można ustawić tylko na stanowisku, na którym ta osoba pracuje.")
            ctx.qs(PositionExperience).filter(employee=profile, position__location=location).delete()
            for position_id, level in wanted.items():
                if level != profile.experience:  # only what differs from the default is kept
                    PositionExperience(employee=profile, position_id=position_id, level=level).save()
        # A level equal to the (possibly new) default, or for a position just taken away, is not kept.
        stale = ctx.qs(PositionExperience).filter(employee=profile)
        stale.exclude(position_id__in=own).delete()
        stale.filter(level=profile.experience).delete()
    return _person_in_list(ctx, profile.pk, location)


@router.delete(
    "/employees/{employee_id}", response={204: None, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut}
)
def remove_employee(request, employee_id: UUID, location_id: UUID | None = None):
    """Remove the person from a location (`location_id`, by default their main one). From their only location
    it is for good: past shifts and their hours stay, shifts ahead become empty places; a plain employee loses
    access to the company and can come back only through a new invitation. From one of several locations only that
    location goes; the person keeps working in the others (docs/plan.md, section 27). Managers and the owner are
    removed only by the owner (section 84)."""
    ctx, profile = context_for(request, EmployeeProfile, employee_id)
    location = ctx.get(Location, pk=location_id) if location_id else profile.home_location
    ctx.require_manager_of(location)
    ctx.require_writable()
    removal.remove_from_location(profile, location, ctx.user)
    return Status(204, None)
