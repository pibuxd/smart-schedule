"""The manager's chat closes a location on given days and sets how many people a shift needs on a given date
("2 stycznia mamy zamknięte", "5 stycznia o osobę więcej na popołudniu", docs/plan.md 89).

Whoever manages the location, as on the calendar in its settings; a name is only ever looked up among the locations
the person manages (`_places`). `check` (worker) reads what each date needs now and asks what the manager left out;
`apply` saves it through `staffing.day_staffing`, as the screen does. A date changed since the plan was made is a 409.
An arranged schedule never changes by it, and the plan says so.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, time, timedelta
from typing import Any

from django.utils import timezone
from ninja.errors import HttpError

from apps.assistant import llm, readings
from apps.core.holidays import polish_holidays
from apps.core.names import polish_order
from apps.scheduling.editing import latest_version
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion
from apps.staffing import day_staffing, deleting
from apps.staffing.day_staffing import MAX_PEOPLE, Cell, Key
from apps.staffing.models import LocationClosure, StaffingException
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location

EVERYWHERE = "*"
MAX_DATES = 100  # dates of all locations in one plan
SAVED_NOTE = "Zapiszę to w „Ustawieniach lokalu”"
# Sets of shifts (docs/plan.md 83): a chosen spare set comes whole; a date with numbers of its own uses the main one.
SPARE_CHOSEN = (
    "{place}: {day} jest wybrany zapasowy zestaw zmian, a taki wchodzi cały, bez własnych liczb dnia. Wybierz tam "
    "najpierw „Zestaw główny” w części „Obsada w wybrane dni”."
)
MAIN_ONLY = (
    "Dzień z własną obsadą układa się z głównego zestawu zmian z tymi zmianami. Zestaw zapasowy wtedy nie wchodzi."
)
ARRANGED_STAFFING = (
    "{place}: grafik na {days} jest już ułożony i sam się nie zmieni. Nowa obsada zadziała, gdy ułożysz go od nowa."
)
# The schedule's own buttons for one place, by what the plan does to the number of people ("Usuń jedno miejsce…" got
# the sentence about adding one, try-out of 1.01.2027).
ONE_MORE = " Jedno miejsce dodasz też w „Grafiku” przyciskiem „Dodaj miejsce”."
ONE_LESS = " Jedno miejsce usuniesz też w „Grafiku”: naciśnij zmianę i wybierz „Usuń miejsce”."
# Places of a published schedule change in a draft over it; with one there already, the screen has no such button.
CORRECT_FIRST = " Grafik jest opublikowany, więc najpierw naciśnij tam „Popraw grafik”."
ARRANGED_CLOSED = (
    "{place}: na {days} są już zmiany w grafiku ({people}). Zamknięcie lokalu ich nie zdejmie: ułóż grafik od nowa "
    "albo zdejmij te osoby ze zmian."
)
STALE = "Obsada albo dni zamknięcia lokalu {name} zmieniły się po przygotowaniu tego planu. Nic nie zapisałem. "
AGAIN = "Wyślij polecenie ponownie."
GONE = "Lokalu, zmiany albo stanowiska z tego planu już nie ma. Nic nie zapisałem. "


@dataclass
class Changes:
    """The plan's closed days and staffing of single dates, and its words about them."""

    closed: list[dict[str, Any]] = field(default_factory=list)
    staffing: list[dict[str, Any]] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    already: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    question: str = ""
    rejected: bool = False

    def refuse(self, text: str) -> None:
        if text not in self.reasons:
            self.reasons.append(text)
        self.rejected = True


def asked_for(answer: llm.SettingsPlan | None) -> bool:
    return answer is not None and bool(answer.closed_days or answer.day_staffing)


def _places(ctx: TenantContext) -> list[Location]:
    """The live locations this person manages in the company."""
    return list(ctx.managed_locations().filter(archived_at__isnull=True).order_by("name"))


def context_lines(ctx: TenantContext, location: Location) -> list[str]:
    """What the settings part needs to name a shift and a position, and the locations of a manager with several."""
    staffing = day_staffing.Calendar(location, timezone.localdate(), timezone.localdate())
    lines = [
        f"Zmiany w lokalu {location.name}: {', '.join(k.name for k in staffing.shift_types.values()) or 'brak'}.",
        f"Stanowiska w lokalu {location.name}: {', '.join(p.name for p in staffing.positions.values()) or 'brak'}.",
    ]
    places = _places(ctx)
    if len(places) > 1:
        lines.append(f"Lokale, które prowadzi ta osoba: {', '.join(place.name for place in places)}.")
    return lines


def _days(dates: list[str], weekdays: list[int], today: date) -> tuple[list[date], str]:
    """(the days of the answer, why they cannot be used)."""
    found = [readings._parse_date(value) for value in readings.with_ranges(dates)]
    if None in found or any(not 1 <= day <= 7 for day in weekdays):
        return [], "Nie rozumiem, o które dni chodzi. Podaj daty."
    alone = {readings._parse_date(value) for value in dates}
    days = sorted({day for day in found if not weekdays or day.isoweekday() in weekdays or day in alone})
    if any(day < today for day in days):
        days = [day for day in days if day >= today]
        if not days:
            return [], "Ten dzień już minął. Zamknięcie i obsadę ustawisz od dzisiaj."
    if days and days[-1] > today + timedelta(days=366):
        return [], "To ponad rok naprzód. Sprawdź datę."
    return days, ""


def _when(days: list[date]) -> str:
    from apps.assistant.services import _short_day

    return ", ".join(map(_short_day, days)) if len(days) < 4 else readings._date_words(days)


def _people(count: int) -> str:
    return readings._plural(count, "osoba", "osoby", "osób") if count else "nikt"


def _hours(cell: Cell) -> str:
    return f"{cell.start:%H:%M}–{cell.end:%H:%M}" if cell.start and cell.end else ""


def _saved(cell: Cell) -> list:
    return [cell.count, cell.experienced, *(f"{at:%H:%M}" if at else None for at in (cell.start, cell.end))]


def _read(saved: list) -> Cell:
    return Cell(saved[0], saved[1], *(time.fromisoformat(at) if at else None for at in saved[2:]))


def _holiday_named(day: date, text: str) -> str:
    """ "W Wielkanoc 28 marca zamknięte" says the reason too, and the model left it empty (X7c, 1.01.2027)."""
    name = next((name.split(" (")[0] for on, name in polish_holidays(day.year) if on == day), "")
    stems = [word[:-2] if len(word) > 5 else word for word in name.casefold().split()]
    return name if stems and all(re.search(rf"\b{re.escape(stem)}", text.casefold()) for stem in stems) else ""


def check(
    ctx: TenantContext, location: Location, answer: llm.SettingsPlan | None, today: date, text: str = ""
) -> Changes:
    """Worker: what accepting the answer would change. Saves nothing. `text`: the manager's message."""
    out = Changes()
    if not asked_for(answer):
        return out
    places = _places(ctx)
    ids = {place.name: place for place in places}

    def named(names: list[str]) -> list[Location]:
        if not names:
            return [location]
        found = []
        for name in names:
            place = readings._lookup(name, ids)
            if name.strip() == EVERYWHERE:
                found += places
            elif place is None:
                out.refuse(f"Nie prowadzisz lokalu „{name.strip()[:80]}”. Twoje lokale: {', '.join(ids)}.")
            else:
                found.append(place)
        return list(dict.fromkeys(found))

    closing: dict[tuple[Location, date], tuple[bool, str]] = {}
    for item in answer.closed_days:
        days, wrong = _days(item.dates, [], today)
        if wrong:
            out.refuse(wrong)
        elif not days:
            out.question = "W które dni lokal ma być otwarty?" if item.reopen else "W które dni lokal jest zamknięty?"
        for place in named(item.locations):
            closing |= {
                (place, day): (
                    not item.reopen,
                    item.reason.strip()[:200] or ("" if item.reopen else _holiday_named(day, text)),
                )
                for day in days
            }
    changes = []
    for item in answer.day_staffing:
        days, wrong = _days(item.dates, item.weekdays, today)
        if wrong:
            out.refuse(wrong)
        elif not days:
            out.question = out.question or "W które dni zmienić obsadę? Podaj datę."
        changes += [(item, place, days) for place in named(item.locations) if days]
    every = [day for _, day in closing] + [day for *_, days in changes for day in days]
    if len(closing) + sum(len(days) for *_, days in changes) > MAX_DATES:
        out.refuse("Polecenie ma za dużo dni. Podziel je na mniejsze części.")
    if out.rejected or out.question or not every:
        return out

    calendars = {
        place: day_staffing.Calendar(place, min(every), max(every))
        for place in dict.fromkeys([*(place for place, _ in closing), *(place for _, place, _ in changes)])
    }
    _check_closing(out, closing, calendars)
    wanted: dict[tuple[Location, date, Key], Cell] = {}
    for item, place, days in changes:
        for day in days:
            closed = closing.get((place, day), (day in calendars[place].closed, ""))[0]
            if closed:
                out.refuse(f"{place.name}: {_when([day])} lokal jest zamknięty, więc nikt nie ma wtedy zmiany.")
            elif not out.question:
                where = _when([day]) + (f", {place.name}" if place != location else "")
                _check_staffing(out, item, place, day, where, calendars[place], wanted)
    if out.question or out.rejected:
        out.closed, out.lines = [], []
        return out
    _describe_staffing(out, wanted, calendars)
    if out.closed or out.staffing:
        parts = ["„Dni zamknięcia”"] * bool(out.closed) + ["„Obsada w wybrane dni”"] * bool(out.staffing)
        out.notes.insert(0, f"{SAVED_NOTE}, w części {' i '.join(parts)}.")
    return out


def _check_closing(out: Changes, closing, calendars) -> None:
    groups: dict[tuple, list[date]] = defaultdict(list)
    for (place, day), (closed, reason) in sorted(closing.items(), key=lambda row: row[0][1]):
        groups[place, closed, reason, closed == (day in calendars[place].closed)].append(day)
    for (place, closed, reason, same), days in groups.items():
        if same:
            out.already.append(f"lokal {place.name} jest {'zamknięty' if closed else 'otwarty'}: {_when(days)}")
            continue
        verb = "Zamknę lokal" if closed else "Otworzę z powrotem lokal"
        out.lines.append(f"{verb} {place.name}: {_when(days)}{f' ({reason})' if reason else ''}.")
        out.closed += [
            {"location": str(place.pk), "date": day.isoformat(), "closed": closed, "reason": reason} for day in days
        ]


def _check_staffing(
    out: Changes,
    item: llm.DayStaffing,
    place: Location,
    day: date,
    where: str,
    calendar: day_staffing.Calendar,
    wanted: dict,
) -> None:
    """What one date is to need after this change; a question or a refusal when it cannot be told."""
    if calendar.spare(day):
        return out.refuse(SPARE_CHOSEN.format(place=place.name, day=_when([day])))
    if calendar.arranging_chooses(day) and not item.usual and MAIN_ONLY not in out.notes:
        out.notes.append(MAIN_ONLY)
    now = calendar.on(day)
    now |= {key: cell for (p, d, key), cell in wanted.items() if (p, d) == (place, day)}
    kinds = {kind.name: pk for pk, kind in calendar.shift_types.items()}
    held = {position.name: pk for pk, position in calendar.positions.items()}
    kind, position = readings._lookup(item.shift_type, kinds), readings._lookup(item.position, held)
    if item.shift_type.strip() and kind is None:
        listed = ", ".join(kinds) or "brak"
        return out.refuse(f"{place.name}: nie ma zmiany „{item.shift_type.strip()[:40]}”. Zmiany: {listed}.")
    if item.position.strip() and position is None:
        listed = ", ".join(held) or "brak"
        return out.refuse(f"{place.name}: nie ma stanowiska „{item.position.strip()[:40]}”. Stanowiska: {listed}.")
    if item.usual:
        usual = calendar.usual(day)
        for key in now:
            if kind in (None, key[0]) and position in (None, key[1]):
                wanted[place, day, key] = usual.get(key) or calendar.nobody(key)
        return None
    if not kinds or not held:
        return out.refuse(f"{place.name}: najpierw dodaj zmiany i stanowiska w „Ustawieniach lokalu”.")
    used = {key[0] for key, cell in now.items() if cell.count and position in (None, key[1])} or set(kinds.values())
    if kind is None and len(used) == 1:
        [kind] = used
    if kind is None:
        listed = ", ".join(name for name, pk in kinds.items() if pk in used)
        out.question = f"Na której zmianie zmienić obsadę ({where})? Zmiany: {listed}."
        return None
    on_shift = {key[1]: cell for key, cell in now.items() if key[0] == kind and cell.count}
    if position is None:
        possible = list(on_shift) or list(held.values())
        position = possible[0] if len(possible) == 1 else None
    counted = item.people >= 0 or item.more
    clocks = [readings._clock(value) for value in (item.start_time, item.end_time)]
    hours = [time.fromisoformat(clock) if clock else None for clock in clocks]
    if False in clocks:
        return out.refuse(f"{where}: nie rozumiem godzin. Podaj je od–do.")
    shift = f"„{calendar.shift_types[kind].name}”"
    if position is None or not (counted or any(hours)):
        counts = sorted((polish_order(calendar.positions[pk].name), cell.count) for pk, cell in on_shift.items())
        names = {polish_order(calendar.positions[pk].name): calendar.positions[pk].name for pk in on_shift}
        now_words = ", ".join(f"{names[key]} {count}" for key, count in counts)
        what = "Ile osób" if not (counted or any(hours)) else ""
        if position is None:
            what = f"{what} i na jakim stanowisku" if what else "Na jakim stanowisku"
        verb = "ma być" if what.startswith("Ile") else "zmienić obsadę"
        out.question = f"{what} {verb} na zmianie {shift} ({where})? Teraz: {now_words or 'nikt'}."
        return None
    key = (kind, position)
    cell = now.get(key) or calendar.nobody(key)
    count = item.people if item.people >= 0 else cell.count + item.more
    if not 0 <= count <= MAX_PEOPLE:
        return out.refuse(f"{where}: na zmianie {shift} może być od 0 do {MAX_PEOPLE} osób. Teraz: {cell.count}.")
    start, end = hours[0] or cell.start, hours[1] or cell.end
    if count and (start is None or end is None):
        out.question = f"W jakich godzinach ma być zmiana {shift} ({where})? Ma dowolne godziny, więc podaj je od–do."
        return None
    if count and start == end:
        return out.refuse(f"{where}: początek i koniec zmiany {shift} to ta sama godzina.")
    wanted[place, day, key] = Cell(count, min(cell.experienced, count), start, end)
    return None


def _describe_staffing(out: Changes, wanted: dict, calendars) -> None:
    groups: dict[tuple, list[date]] = defaultdict(list)
    for (place, day, key), after in sorted(wanted.items(), key=lambda row: row[0][1]):
        before = calendars[place].on(day).get(key) or calendars[place].nobody(key)
        groups[place, key, before, after].append(day)
        if (before.count, before.experienced) != (after.count, after.experienced) or (
            after.count and _hours(before) != _hours(after)
        ):
            out.staffing.append(
                {
                    "location": str(place.pk),
                    "date": day.isoformat(),
                    "shift_type": str(key[0]),
                    "position": str(key[1]),
                    "before": _saved(before),
                    "after": _saved(after),
                }
            )
    for (place, key, before, after), days in groups.items():
        calendar = calendars[place]
        what = f"{place.name}, {_when(days)}, „{calendar.shift_types[key[0]].name}”, {calendar.positions[key[1]].name}"
        other_hours = after.count and _hours(before) != _hours(after)
        if before.count == after.count and not other_hours and before.experienced == after.experienced:
            out.already.append(f"{what}: {_people(after.count)}")
            continue
        words = f"{_people(after.count)} (teraz {before.count})" if before.count != after.count else ""
        if other_hours:
            was = f" (teraz {_hours(before)})" if before.count else ""
            words = ", ".join(filter(None, [words, f"godziny {_hours(after)}{was}"]))
        if before.experienced != after.experienced:
            words = ", ".join(filter(None, [words, f"w tym doświadczonych {after.experienced}"]))
        out.lines.append(f"Obsada: {what}: {words}.")


def about_schedules(ctx: TenantContext, changes: Changes, arranging: str | None = None) -> list[str]:
    """What the plan says when a schedule of these days exists already. `arranging`: the period this plan arranges
    again, where the change will count."""
    notes = []
    for kind, rows in (("closed", [e for e in changes.closed if e["closed"]]), ("staffing", changes.staffing)):
        by_place: dict[str, set[date]] = defaultdict(set)
        for entry in rows:
            by_place[entry["location"]].add(date.fromisoformat(entry["date"]))
        for place in ctx.qs(Location).filter(pk__in=by_place).order_by("name"):
            periods = (
                ctx.qs(SchedulePeriod)
                .filter(location=place, versions__isnull=False)
                .exclude(status=SchedulePeriod.Status.COLLECTING)
                .exclude(pk=arranging)
                .distinct()
            )
            days = sorted(d for d in by_place[str(place.pk)] if any(p.start <= d <= p.end for p in periods))
            if not days:
                continue
            if kind == "staffing":
                moved = [
                    entry["after"][0] - entry["before"][0]
                    for entry in rows
                    if entry["location"] == str(place.pk) and date.fromisoformat(entry["date"]) in days
                ]
                seats = (ONE_MORE if max(moved) > 0 else "") + (ONE_LESS if min(moved) < 0 else "")
                newest = [latest_version(p) for p in periods if any(p.start <= day <= p.end for day in days)]
                if seats and any(v.status == ScheduleVersion.Status.PUBLISHED for v in newest if v):
                    seats += CORRECT_FIRST
                notes.append(ARRANGED_STAFFING.format(place=place.name, days=_when(days)) + seats)
                continue
            people = _working(ctx, place, days)
            if people:
                listed = ", ".join(people[:5]) + (f" i jeszcze {len(people) - 5}" if len(people) > 5 else "")
                notes.append(ARRANGED_CLOSED.format(place=place.name, days=_when(days), people=listed))
    return notes


def _working(ctx: TenantContext, place: Location, days: list[date]) -> list[str]:
    rows = (
        ctx.qs(Assignment)
        .filter(
            shift__location=place,
            shift__date__in=days,
            shift__version__status__in=[ScheduleVersion.Status.DRAFT, ScheduleVersion.Status.PUBLISHED],
            employee__isnull=False,
        )
        .select_related("employee__membership__user")
        .order_by("shift__date", "shift__start_at", "pk")
    )
    return list(dict.fromkeys(row.employee.membership.user.full_name for row in rows))


# ---------------------------------------------------------------------------------------------------- saving


def apply(ctx: TenantContext, plan: dict[str, Any]) -> None:
    """Save the accepted plan, all of it or nothing (inside the caller's transaction, which holds the company: the
    calendar in the settings and the schedule editor save under the same lock)."""
    closed, staffing = plan.get("closed_days") or [], plan.get("day_staffing") or []
    if not closed and not staffing:
        return
    ids = {entry["location"] for entry in (*closed, *staffing)}
    places = {str(place.pk): place for place in _places(ctx) if str(place.pk) in ids}
    if set(places) != ids:
        raise HttpError(409, GONE + AGAIN)
    days = [date.fromisoformat(entry["date"]) for entry in (*closed, *staffing)]
    calendars = {pk: day_staffing.Calendar(place, min(days), max(days)) for pk, place in places.items()}
    for entry in closed:
        place, day = places[entry["location"]], date.fromisoformat(entry["date"])
        if (day in calendars[entry["location"]].closed) == entry["closed"]:
            raise HttpError(409, STALE.format(name=place.name) + AGAIN)
        if entry["closed"]:
            day_staffing.close(place, day, entry["reason"])
        else:
            # As the screen does it, so the closed day waits a day in "Usunięte" (docs/plan.md 96).
            for closure in ctx.qs(LocationClosure).filter(location=place, date=day):
                deleting.delete_closure(closure, ctx.user, via="assistant")
    for entry in staffing:
        place, day, calendar = (
            places[entry["location"]],
            date.fromisoformat(entry["date"]),
            calendars[entry["location"]],
        )
        kinds = {str(pk): kind for pk, kind in calendar.shift_types.items()}
        held = {str(pk): position for pk, position in calendar.positions.items()}
        kind, position = kinds.get(entry["shift_type"]), held.get(entry["position"])
        if kind is None or position is None:
            raise HttpError(409, GONE + AGAIN)
        key = (kind.pk, position.pk)
        if _saved(calendar.on(day).get(key) or calendar.nobody(key)) != entry["before"]:
            raise HttpError(409, STALE.format(name=place.name) + AGAIN)
        after = _read(entry["after"])
        row = ctx.qs(StaffingException).filter(location=place, date=day, shift_type=kind, position=position).first()
        day_staffing.save_day_cell(
            place,
            day,
            kind,
            position,
            count=after.count,
            experienced=after.experienced,
            start=after.start,
            end=after.end,
            note=row.note if row else "",
        )
