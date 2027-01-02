"""The schedule on the manager's screen as a file: any version, a draft too.

"Pobierz CSV" (`schedule_csv`) is a plain list, one shift in a row, for another program or a table of one's own.
"Pobierz do Excela" (`schedule_workbook`) has two sheets, made from the same `VersionOut` the screen shows, so the file
never says anything else than the grid:
- "Grafik": days in rows, shifts in columns, one person in a cell (the same columns as `schedule-grid.ts`),
- "Osoby": people in rows, days in columns, the hours of their shifts, and how many shifts and hours they have.

The hours are the schedule's. Approved overtime and shorter shifts belong to "Godziny" and its CSV."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from apps.core.csv_file import csv_file
from apps.core.names import polish_order
from apps.core.xlsx import Cell, Sheet, Style, workbook

if TYPE_CHECKING:
    from apps.scheduling.api import VersionOut, VersionShiftOut

WEEKDAYS = ("pon.", "wt.", "śr.", "czw.", "pt.", "sob.", "niedz.")
NOBODY = "Bez obsady"
OWN_HOURS = ("Inne godziny", None)  # the last column: shifts the manager added by hand (docs/plan.md 75)
WEEKEND, HEADING, MISSING = "F0F2F4", "DCE4F7", "FBE3E1"

TITLE = Style(bold=True, size=14)
NOTE = Style(color="4B5563")
HEAD = Style(bold=True, fill=HEADING, framed=True, wrap=True)
HEAD_CENTER = Style(bold=True, fill=HEADING, framed=True, wrap=True, align="center")
HEAD_ROWS = 4  # the title, what version it is, an empty row and the headings: always in view

STATUS = {
    "draft": "Szkic, wersja {number}. Pracownicy jeszcze go nie widzą.",
    "published": "Opublikowany grafik, wersja {number}.",
    "superseded": "Starsza wersja {number}, nie jest już aktualna.",
}


def file_name(data: VersionOut, extension: str = "xlsx") -> str:
    location = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", data.location_name).strip()
    draft = {"draft": " szkic", "superseded": f" starsza wersja {data.number}"}.get(data.status, "")
    return f"Grafik {location} {data.period.start} do {data.period.end}{draft}.{extension}"


def schedule_workbook(data: VersionOut, now: datetime, *, company: str = "", address: str = "") -> bytes:
    """`now` in the local time: the file says when it was made, because the schedule may change later. `company` and
    `address` (of the site) go to the foot of every printed page: the sheet on the wall then says whose it is and where
    the current one is, also to people who have not opened Grafikomat yet."""
    days = [data.period.start + timedelta(days=n) for n in range((data.period.end - data.period.start).days + 1)]
    top = [
        [Cell(f"{data.location_name}: grafik {_period(data)}", TITLE)],
        [Cell(_about(data, now), NOTE)],
        [],
    ]
    sheets = [_days_sheet(data, days, top), _people_sheet(data, days, top)]
    for sheet in sheets:
        sheet.footer = (
            ", ".join(dict.fromkeys(filter(None, (company, data.location_name)))),
            f"Grafikomat: aktualny grafik i Twoje zmiany na {address}" if address else "Grafikomat",
        )
    return workbook(sheets)


CSV_HEADER = ("Data", "Dzień", "Od", "Do", "Godziny", "Zmiana", "Stanowisko", "Osoba")


def schedule_csv(data: VersionOut) -> str:
    """One shift in a row, by day and hour; a shift nobody has is in the list too."""
    shifts = sorted(
        data.shifts,
        key=lambda s: (s.date, s.start_time, s.end_time, polish_order(s.position_name), polish_order(s.employee_name)),
    )
    return csv_file(
        [
            CSV_HEADER,
            *(
                [
                    shift.date.isoformat(),
                    WEEKDAYS[shift.date.weekday()],
                    shift.start_time,
                    shift.end_time,
                    Decimal(f"{shift.hours:.2f}"),
                    shift.shift_type_name or (OWN_HOURS[0] if shift.own_hours else ""),
                    shift.position_name,
                    shift.employee_name if shift.employee_id else NOBODY,
                ]
                for shift in shifts
            ),
        ]
    )


def _period(data: VersionOut) -> str:
    start, end = data.period.start, data.period.end
    year = f".{start.year}" if start.year != end.year else ""
    return f"{_day(start)}{year}–{_day(end)}.{end.year}"


def _about(data: VersionOut, now: datetime) -> str:
    holes = sum(1 for shift in data.shifts if not shift.employee_id)
    return " ".join(
        [
            STATUS[data.status].format(number=data.number),
            f"Zmiany bez obsady: {holes} z {len(data.shifts)}.",
            f"Stan z {now.day}.{now:%m.%Y}, {now.hour}:{now:%M}.",
        ]
    )


def _day(day: date) -> str:
    return f"{day.day}.{day:%m}"


def _hours(start: str, end: str) -> str:
    return f"{_clock(start)}–{_clock(end)}"


def _clock(time: str) -> str:
    """ "06:00" -> "6:00" """
    return time.removeprefix("0")


def _short_hours(start: str, end: str) -> str:
    """ "06:00", "14:30" -> "6–14:30": thirty-one of them stand side by side."""
    return f"{_clock(start).removesuffix(':00')}–{'24' if end == '00:00' else _clock(end).removesuffix(':00')}"


def _column(shift: VersionShiftOut) -> tuple:
    """As `columnKey` on the screen: a shift whose type was deleted later keeps a column of its position."""
    if shift.own_hours and not shift.shift_type_id:
        return OWN_HOURS
    return shift.shift_type_name, shift.position_id


def _days_sheet(data: VersionOut, days: list[date], top: list[list[Cell | None]]) -> Sheet:
    columns: dict[tuple, list[VersionShiftOut]] = defaultdict(list)
    for shift in data.shifts:
        columns[_column(shift)].append(shift)
    # The usual hours of a column stand in its heading; a shift with other hours says its own.
    usual = {
        key: min(Counter((s.start_time, s.end_time) for s in shifts).items(), key=lambda item: (-item[1], item[0]))[0]
        for key, shifts in columns.items()
    }
    keys = sorted(
        columns,
        key=lambda key: (
            key == OWN_HOURS,
            *usual[key],
            polish_order(key[0]),
            polish_order(columns[key][0].position_name),
        ),
    )
    cells: dict[tuple, list[VersionShiftOut]] = defaultdict(list)
    for shift in data.shifts:
        cells[shift.date, *_column(shift)].append(shift)

    def words(shift: VersionShiftOut, key: tuple) -> str:
        name = shift.employee_name if shift.employee_id else NOBODY
        if key == OWN_HOURS:
            return f"{name}, {_hours(shift.start_time, shift.end_time)}, {shift.position_name}"
        other = (shift.start_time, shift.end_time) != usual[key]
        return f"{name}, {_hours(shift.start_time, shift.end_time)}" if other else name

    headings = [
        OWN_HOURS[0]
        if key == OWN_HOURS
        else f"{key[0] or 'Zmiana'} · {columns[key][0].position_name}\n{_hours(*usual[key])}"
        for key in keys
    ]
    rows = [*top, [Cell("Dzień", HEAD), *(Cell(heading, HEAD) for heading in headings)]]
    merged = []
    longest = [14] * len(keys)
    for day in days:
        first = len(rows)
        lines = max([len(cells[day, *key]) for key in keys] or [0]) or 1
        fill = WEEKEND if day.weekday() >= 5 else ""
        for line in range(lines):
            strong = line == 0
            row: list[Cell | None] = [
                Cell(
                    f"{WEEKDAYS[day.weekday()]} {_day(day)}" if strong else None,
                    Style(bold=True, fill=fill, framed=True, top=strong),
                )
            ]
            for place, key in enumerate(keys):
                shift = cells[day, *key][line] if line < len(cells[day, *key]) else None
                if shift is None:
                    row.append(Cell(None, Style(fill=fill, framed=True, top=strong)))
                    continue
                hole = not shift.employee_id
                text = words(shift, key)
                longest[place] = max(longest[place], len(text))
                row.append(Cell(text, Style(bold=hole, fill=MISSING if hole else fill, framed=True, top=strong)))
            rows.append(row)
        if lines > 1:
            merged.append((first, 0, first + lines - 1, 0))
    widths = [min(length + 2, 40) for length in longest]
    return Sheet(
        name="Grafik",
        rows=rows,
        widths=[12, *widths],
        heights={HEAD_ROWS - 1: _heading_height(headings, widths)},
        merged=merged,
        frozen=(HEAD_ROWS, 1),
        repeated_rows=(HEAD_ROWS - 1, HEAD_ROWS - 1),
    )


def _heading_height(headings: list[str], widths: list[int]) -> float:
    """Room for the longest heading: Excel does not make a row higher by itself in a file it did not write."""
    lines = [
        sum(-(-len(line) * 1.15 // width) for line in heading.split("\n"))
        for heading, width in zip(headings, widths, strict=True)
    ]
    return 15.0 * max([2, *lines]) + 3


def _people_sheet(data: VersionOut, days: list[date], top: list[list[Cell | None]]) -> Sheet:
    shifts: dict[tuple, list[VersionShiftOut]] = defaultdict(list)
    positions: dict[object, set[str]] = defaultdict(set)
    for shift in sorted(data.shifts, key=lambda s: (s.date, s.start_time)):
        if shift.employee_id:
            shifts[shift.employee_id, shift.date].append(shift)
            positions[shift.employee_id].add(shift.position_name)
    # As in "Godziny osób w tym grafiku", without the people switched off who have no shift here.
    people = [person for person in data.employees if person.shifts or person.active]

    rows = [
        *top,
        [
            Cell("Osoba", HEAD),
            Cell("Stanowisko", HEAD),
            *(Cell(f"{WEEKDAYS[day.weekday()]}\n{_day(day)}", HEAD_CENTER) for day in days),
            Cell("Zmiany", HEAD_CENTER),
            Cell("Godziny w tym grafiku", HEAD_CENTER),
        ],
    ]
    heights = {HEAD_ROWS - 1: 48.0}
    widest = 7
    for person in people:
        texts = [
            "\n".join(_short_hours(s.start_time, s.end_time) for s in shifts.get((person.id, day), [])) for day in days
        ]
        lines = max(text.count("\n") + 1 for text in texts)
        widest = max([widest, *(len(line) + 1 for text in texts for line in text.split("\n"))])
        heights[len(rows)] = 15.0 * lines + 3
        rows.append(
            [
                Cell(person.name, Style(bold=True, framed=True)),
                Cell(", ".join(sorted(positions[person.id], key=polish_order)), Style(framed=True)),
                *(
                    Cell(
                        text or None,
                        Style(fill=WEEKEND if day.weekday() >= 5 else "", framed=True, align="center", wrap=True),
                    )
                    for day, text in zip(days, texts, strict=True)
                ),
                Cell(person.shifts, Style(framed=True, align="center")),
                Cell(_whole(person.hours), Style(bold=True, framed=True, align="center")),
            ]
        )
    longest_name = max([12, *(len(person.name) for person in people)])
    longest_jobs = max([12, *(len(", ".join(names)) for names in positions.values())])
    return Sheet(
        name="Osoby",
        rows=rows,
        widths=[min(longest_name + 3, 40), min(longest_jobs + 2, 40), *[widest] * len(days), 8, 12],
        heights=heights,
        frozen=(HEAD_ROWS, 1),
        repeated_rows=(HEAD_ROWS - 1, HEAD_ROWS - 1),
    )


def _whole(hours: float) -> float | int:
    return int(hours) if hours == int(hours) else hours
