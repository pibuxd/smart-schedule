"""Staffing of one date: how it differs from the weekday's usual staffing.

A `StaffingException` row is kept only while the date really differs (people, experienced, or hours); setting a
date back to the usual numbers removes the row. Both the calendar in the location's settings and adding or
removing a place in the schedule editor write through here, so they always show the same thing.

A weekday may have several sets of shifts (`SpareStaffingRule`, docs/plan.md section 83). Exceptions are always
differences from the main set, and a date that has any uses only that: the main set with its changes, no spare ones.
The manager may also choose the set of a date (`DaySetChoice`); arranging then does not choose there."""

from collections import Counter, defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, time
from typing import NamedTuple
from uuid import UUID

from django.db import IntegrityError, transaction
from ninja.errors import HttpError

from apps.staffing.models import (
    MAIN_SET,
    DaySetChoice,
    LocationClosure,
    Position,
    ShiftType,
    SpareStaffingRule,
    StaffingException,
    StaffingRule,
)
from apps.tenancy.models import Location

MAX_PEOPLE = 50  # of one position on one shift
CLOSED_ALREADY = "Ten dzień jest już na liście dni zamknięcia."
Key = tuple[UUID, UUID]  # shift, position


@dataclass(frozen=True)
class Cell:
    """What one date needs of a position on a shift. No hours = a flexible shift nobody gave hours to."""

    count: int
    experienced: int
    start: time | None
    end: time | None


class Calendar:
    """The staffing of a location's dates as the calendar in its settings shows it, read at once.

    A date with staffing of its own is the main set of shifts with those changes; a date the manager chose a spare
    set for is that whole set; any other date is the main set, although arranging may take a spare one there
    (`arranging_chooses`)."""

    def __init__(self, location: Location, first: date, last: date) -> None:
        def of(model):
            return model.objects.for_company(location.company_id).filter(location=location)

        self.shift_types = {st.pk: st for st in of(ShiftType)}
        self.positions = {p.pk: p for p in of(Position).filter(removed_at__isnull=True)}
        self.closed = set(of(LocationClosure).filter(date__range=(first, last)).values_list("date", flat=True))
        self._weekly = self._rows(of(StaffingRule), "weekday")
        self._dated = self._rows(of(StaffingException).filter(date__range=(first, last)), "date")
        self._sets = weekly_sets(location.company_id, location.pk)
        # A number the weekday no longer has means nothing, as in arranging.
        self._chosen = {
            day: number
            for day, number in chosen_sets(location.company_id, location.pk, first, last).items()
            if number in self._sets[day.weekday()]
        }

    def _rows(self, rows, day_field: str) -> dict[object, dict[Key, Cell]]:
        result: dict[object, dict[Key, Cell]] = defaultdict(dict)
        for day, kind, position, *cell in rows.values_list(
            day_field, "shift_type_id", "position_id", "count", "experienced", "start_time", "end_time"
        ):
            if position in self.positions:
                result[day][kind, position] = Cell(*cell)
        return result

    def usual(self, day: date) -> dict[Key, Cell]:
        """The weekday's staffing."""
        return {key: self._with_hours(key, cell) for key, cell in self._weekly.get(day.weekday(), {}).items()}

    def spare(self, day: date) -> int | None:
        """The spare set of shifts the manager chose for this date: it comes whole, without the date's own numbers."""
        number = self._chosen.get(day, MAIN_SET)
        return number if number != MAIN_SET and day not in self._dated else None

    def arranging_chooses(self, day: date) -> bool:
        """The weekday has spare sets and nothing settles this date: arranging may take another than the main one."""
        return len(self._sets[day.weekday()]) > 1 and day not in self._dated and day not in self._chosen

    def on(self, day: date) -> dict[Key, Cell]:
        """What this date needs. It may change only the number of people: then the usual hours stay."""
        if number := self.spare(day):
            chosen = self._sets[day.weekday()][number]
            return {key: Cell(need.count, need.experienced, need.start, need.end) for key, need in chosen.items()}
        cells = self.usual(day)
        for key, cell in self._dated.get(day, {}).items():
            if cell.start is None and key in cells:
                cell = Cell(cell.count, cell.experienced, cells[key].start, cells[key].end)
            cells[key] = self._with_hours(key, cell)
        return cells

    def differs(self, day: date) -> bool:
        return day in self._dated

    def nobody(self, key: Key) -> Cell:
        return self._with_hours(key, Cell(0, 0, None, None))

    def _with_hours(self, key: Key, cell: Cell) -> Cell:
        kind = self.shift_types[key[0]]
        return Cell(cell.count, cell.experienced, cell.start or kind.start_time, cell.end or kind.end_time)


def close(location: Location, day: date, note: str = "") -> LocationClosure:
    """The location is closed that day: arranging puts nobody there. 409 when it already is."""
    closure = LocationClosure(company_id=location.company_id, location=location, date=day, note=note.strip())
    try:
        with transaction.atomic():
            closure.save()
    except IntegrityError as exc:
        raise HttpError(409, CLOSED_ALREADY) from exc
    return closure


class Need(NamedTuple):
    """What one shift and position needs; the hours are the shift type's when the staffing has none of its own."""

    count: int
    experienced: int
    start: time | None
    end: time | None


class Place(NamedTuple):
    """One place of a saved schedule, to tell which set of shifts its day follows."""

    slot_key: str
    shift_type_id: UUID
    position_id: UUID
    start: time
    end: time


# (shift type id, position id) -> what it needs
DaySet = dict[tuple[UUID, UUID], Need]


def weekly_sets(company_id, location_id) -> dict[int, dict[int, DaySet]]:
    """Weekday -> number of the set -> its staffing. The main set is always there (empty when nobody works that day).
    A spare set is left out where it says nothing: the same as an earlier one, or on a day without the main set."""
    read: dict[int, dict[int, DaySet]] = defaultdict(dict)
    rows = [
        (getattr(rule, "staffing_set", MAIN_SET), rule)
        for model, order in ((StaffingRule, ["pk"]), (SpareStaffingRule, ["staffing_set", "pk"]))
        for rule in model.objects.for_company(company_id)
        .filter(location=location_id, position__removed_at__isnull=True)
        .select_related("shift_type")
        .order_by(*order)
    ]
    for number, rule in rows:
        own = rule.start_time is not None
        need = Need(
            rule.count,
            rule.experienced,
            rule.start_time if own else rule.shift_type.start_time,
            rule.end_time if own else rule.shift_type.end_time,
        )
        read[rule.weekday].setdefault(number, {})[(rule.shift_type_id, rule.position_id)] = need
    result: dict[int, dict[int, DaySet]] = {}
    for weekday in range(7):
        sets = {MAIN_SET: read[weekday].get(MAIN_SET, {})}
        seen = [_open(sets[MAIN_SET])]
        for number, cells in read[weekday].items():
            if number != MAIN_SET and seen[0] and _open(cells) and _open(cells) not in seen:
                sets[number] = _open(cells)
                seen.append(sets[number])
        result[weekday] = sets
    return result


def chosen_sets(company_id, location_id, start: date, end: date) -> dict[date, int]:
    """Dates for which the manager chose the set of shifts (`DaySetChoice`). A number the weekday no longer has means
    nothing; whoever reads this checks it against `weekly_sets`."""
    rows = DaySetChoice.objects.for_company(company_id).filter(location=location_id, date__range=(start, end))
    return dict(rows.values_list("date", "staffing_set"))


def choose_day_set(location: Location, day: date, number: int | None) -> None:
    """The set of shifts to use on this date from now on; None = arranging chooses again."""
    rows = DaySetChoice.objects.for_company(location.company_id).filter(location=location, date=day)
    if number is None:
        rows.delete()
    elif not rows.update(staffing_set=number):
        DaySetChoice.objects.create(company_id=location.company_id, location=location, date=day, staffing_set=number)


def _open(cells: DaySet) -> DaySet:
    return {key: need for key, need in cells.items() if need.count}


def closest_set(sets: dict[int, DaySet], places: Collection[Place], keep: Collection[str] = ()) -> int:
    """Which of the day's sets of shifts a saved schedule follows: the one that has the places in `keep` (slot keys)
    and otherwise differs least from `places`. Read from the schedule instead of remembered in it, so it stays
    true when the manager swaps or changes the sets later."""
    if len(sets) == 1 or not places:
        return MAIN_SET
    have = Counter((p.shift_type_id, p.position_id, p.start, p.end) for p in places)

    def difference(number: int) -> tuple[int, int, int]:
        cells = sets[number]
        lost = 0
        for place in places:
            need = cells.get((place.shift_type_id, place.position_id))
            place_number = int(place.slot_key.rsplit("/", 1)[1])
            lost += place.slot_key in keep and (need is None or place_number > need.count)
        needs = Counter({(*key, need.start, need.end): need.count for key, need in cells.items()})
        return lost, ((have - needs) + (needs - have)).total(), number

    return min(sets, key=difference)


def _usual(
    location: Location, day: date, shift_type: ShiftType, position: Position, used: int = MAIN_SET
) -> StaffingRule | SpareStaffingRule | None:
    cell = {"location": location, "weekday": day.weekday(), "shift_type": shift_type, "position": position}
    if used == MAIN_SET:
        return StaffingRule.objects.for_company(location.company_id).filter(**cell).first()
    return SpareStaffingRule.objects.for_company(location.company_id).filter(staffing_set=used, **cell).first()


def has_exceptions(location: Location, day: date) -> bool:
    return StaffingException.objects.for_company(location.company_id).filter(location=location, date=day).exists()


def fix_day_set(location: Location, day: date, used: int) -> None:
    """The date follows the spare set `used` and the manager is about to change its staffing by hand: write down the
    whole set as the date's own staffing, so that arranging again starts from the shifts the manager saw."""
    if used == MAIN_SET or has_exceptions(location, day):
        return
    sets = weekly_sets(location.company_id, location.pk)[day.weekday()]
    main, chosen = sets[MAIN_SET], sets[used]
    company = location.company_id
    kinds = ShiftType.objects.for_company(company).filter(location=location).in_bulk()
    positions = Position.objects.for_company(company).filter(location=location).in_bulk()
    for st, position in {**main, **chosen}:
        need = chosen.get((st, position), Need(0, 0, None, None))
        save_day_cell(
            location,
            day,
            kinds[st],
            positions[position],
            count=need.count,
            experienced=need.experienced,
            start=need.start,
            end=need.end,
        )


def _exception(location: Location, day: date, shift_type: ShiftType, position: Position) -> StaffingException | None:
    return (
        StaffingException.objects.for_company(location.company_id)
        .filter(location=location, date=day, shift_type=shift_type, position=position)
        .first()
    )


def day_hours(
    location: Location, day: date, shift_type: ShiftType, position: Position, used: int = MAIN_SET
) -> tuple[time | None, time | None]:
    """The hours this shift has on this date: the date's own, else the weekday's (of the set of shifts `used` that
    day), else the shift type's."""
    for row in (_exception(location, day, shift_type, position), _usual(location, day, shift_type, position, used)):
        if row is not None and row.start_time is not None:
            return row.start_time, row.end_time
    return shift_type.start_time, shift_type.end_time


def day_experienced(location: Location, day: date, shift_type: ShiftType, position: Position) -> int:
    """How many people of this shift and position must be experienced on this date."""
    for row in (_exception(location, day, shift_type, position), _usual(location, day, shift_type, position)):
        if row is not None:
            return row.experienced
    return 0


def save_day_cell(
    location: Location,
    day: date,
    shift_type: ShiftType,
    position: Position,
    *,
    count: int,
    experienced: int,
    start: time | None = None,
    end: time | None = None,
    note: str = "",
) -> None:
    """Set what this date needs for one shift and position. Equal to the weekday's usual = no exception kept."""
    rule = _usual(location, day, shift_type, position)
    usual_count, usual_experienced = (rule.count, rule.experienced) if rule else (0, 0)
    usual_start = (rule.start_time if rule else None) or shift_type.start_time
    usual_end = (rule.end_time if rule else None) or shift_type.end_time
    if count == 0 or (start, end) == (usual_start, usual_end):
        start = end = None  # nothing to keep: nobody works, or the hours are the usual ones
    rows = StaffingException.objects.for_company(location.company_id).filter(
        location=location, date=day, shift_type=shift_type, position=position
    )
    if (count, experienced) == (usual_count, usual_experienced) and start is None:
        rows.delete()
        return
    values = {"count": count, "experienced": experienced, "start_time": start, "end_time": end, "note": note}
    if not rows.update(**values):
        StaffingException.objects.create(
            company_id=location.company_id,
            location=location,
            date=day,
            shift_type=shift_type,
            position=position,
            **values,
        )


def set_day_count(location: Location, day: date, shift_type: ShiftType, position: Position, count: int) -> None:
    """Change only the number of people on this date; hours, the note and the experienced quota stay (capped)."""
    exception = _exception(location, day, shift_type, position)
    base = exception or _usual(location, day, shift_type, position)
    save_day_cell(
        location,
        day,
        shift_type,
        position,
        count=count,
        experienced=min(base.experienced if base else 0, count),
        start=exception.start_time if exception else None,
        end=exception.end_time if exception else None,
        note=exception.note if exception else "",
    )
