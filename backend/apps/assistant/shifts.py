"""The manager's chat puts people on shifts, swaps them ("wpisz Anię jutro na 5–13 za Kasię", docs/plan.md 76) and takes
them off ("zdejmij Anię z piątku", 80).

`check` (worker) finds the places the assistant's words are about in the schedule on the screen "Grafik" (the newest
version of the period of that day), or the question to ask when they fit several. `try_out` then makes the changes for
real and undoes them, so the plan names every problem before the manager accepts. `apply` makes them once more through
the services the screens use (`scheduling.editing`, `marketplace.services`) and refuses when anything differs from what
the plan said.

A draft is changed as in "Grafik". A published schedule is changed in place, as with "Zmień obsadę sam" in "Oddane
zmiany"; what cannot be done there (a shift that does not exist yet, a place left empty, taking a person off another
shift) goes to a draft that corrects it, which the manager publishes themselves.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from django.db import transaction
from ninja.errors import HttpError

from apps.assistant import calendars, llm, readings, services
from apps.marketplace import services as handover
from apps.scheduling import editing
from apps.scheduling.generation import ACTIVE
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion, Shift
from apps.staffing.day_staffing import day_hours
from apps.staffing.models import EmployeeProfile, Position, ShiftType
from apps.staffing.removal import lock_company
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location
from engine.problem import shift_bounds

# Each change is checked against the whole schedule; more of them is work for "Grafik", where they can be seen.
MAX_CHANGES = 10
TOO_MANY = f"Naraz zmienię najwyżej {MAX_CHANGES} zmian. Podziel polecenie na mniejsze części."

DRAFT, PUBLISHED, NEW_DRAFT = "draft", "published", "new_draft"
NOTES = {
    DRAFT: "Zmienię szkic grafiku na okres {label}. Pracownicy zobaczą to, gdy go opublikujesz w zakładce „Grafik”.",
    PUBLISHED: (
        "Zmienię opublikowany grafik od razu po zatwierdzeniu. Osoby, których to dotyczy, dostaną powiadomienie."
    ),
    NEW_DRAFT: (
        "Zapiszę to w nowym szkicu, który poprawia opublikowany grafik na okres {label}. Pracownicy zobaczą zmianę, "
        "gdy opublikujesz go w zakładce „Grafik”."
    ),
}
NO_DAY = "Wpisanie osoby {name} do grafiku: nie rozumiem dnia. Podaj datę."
BAD_HOURS = "Wpisanie osoby {name} do grafiku: nie rozumiem godzin. Podaj je tak: 5:00–13:00."
NO_SCHEDULE = (
    "Na {day} nie ma jeszcze ułożonego grafiku, więc nie ma tam zmian, na które można kogoś wpisać. Najpierw ułóż "
    "grafik w zakładce „Grafik”."
)
SAME_PERSON = "To ta sama osoba: {name}. Napisz, kogo z kim zamienić."
SAME_SHIFT = "{first} i {second} mają w {day} tę samą zmianę, więc nie ma czego zamieniać."
OTHER_SCHEDULE = "Zamienić można tylko zmiany z jednego grafiku, a te dwa dni są w różnych okresach."
TWICE = "Ta sama zmiana jest w tym planie dwa razy: {shift}. Napisz, kto ma na niej być."
STALE = "Grafik zmienił się od przygotowania propozycji."
FILLED_AGAIN = (
    "Przy nowym układaniu na puste miejsce może wejść każdy, także osoba, którą zdejmę. Jeśli ma tego dnia nie "
    "pracować, napisz, że nie może."
)


@dataclass
class Changes:
    """What the plan does with people's shifts: one entry for each schedule, the plan's lines and notes about them."""

    entries: list[dict[str, Any]] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    # The notes that say why nothing can be saved: all that is left of a blocked plan.
    reasons: list[str] = field(default_factory=list)
    already: list[str] = field(default_factory=list)
    # The app's own question when the words fit several places, or none without an answer.
    question: str = ""
    rejected: bool = False
    # person -> days the plan takes a shift from them (and gives them none): their calendar may say "nie mogę" then.
    freed: dict[str, set[date]] = field(default_factory=dict)

    def note(self, text: str) -> None:
        if text not in self.notes:
            self.notes.append(text)

    def refuse(self, text: str) -> None:
        self.note(text)
        if text not in self.reasons:
            self.reasons.append(text)
        self.rejected = True

    def ask(self, text: str) -> None:
        self.question = self.question or text


class _Stop(Exception):
    """This change goes no further: the question or the reason is already in the result."""


def check(
    ctx: TenantContext, location: Location, items: list[llm.ShiftChange], people: dict[str, str], today: date
) -> Changes:
    """`people`: label -> id of the location's active people. Nothing is saved; `try_out` has to follow."""
    result = Changes()
    if len(items) > MAX_CHANGES:
        result.refuse(TOO_MANY)
        return result
    finder = _Finder(ctx, location, people, today, result)
    # Whoever leaves goes first: "zdejmij Ewę, a wpisz Jana" gives Jan the place that is free by then.
    for item in sorted(items, key=lambda item: item.action != "take_off"):
        try:
            finder.find(item)
        except _Stop:
            continue
    if not (result.rejected or result.question):
        finder.write_down()
    return result


class _Finder:
    """Finds the places one plan is about, in schedules read once."""

    def __init__(self, ctx: TenantContext, location: Location, people: dict[str, str], today: date, result: Changes):
        self.ctx, self.location, self.people, self.today, self.result = ctx, location, people, today, result
        self.tz = ZoneInfo(location.timezone)
        self.names = {pid: label for label, pid in people.items()}
        self.switched_off = services._people(location, active=False)
        self.shift_types = {
            s.name: s for s in ShiftType.objects.for_company(location.company_id).filter(location=location)
        }
        rows = Position.objects.for_company(location.company_id).filter(location=location, removed_at__isnull=True)
        self.positions = {p.name: p for p in rows.order_by("name")}
        self.versions: dict[Any, ScheduleVersion] = {}  # period -> the version its changes are found in
        self.seats: dict[date, list[Shift]] = {}
        self.used: dict[Any, str | None] = {}  # place -> who the plan puts there (None: nobody, it stays empty)
        self.emptied: dict[Any, tuple[dict[str, Any], str]] = {}  # place left empty -> its step and line
        self.steps: dict[Any, list[dict[str, Any]]] = {}  # period -> what to do there
        self.lines: dict[Any, list[str]] = {}
        self.gained: list[tuple[str, date, datetime, datetime]] = []  # who, day, from when to when

    # ---------------------------------------------------------------- reading the words

    def find(self, item: llm.ShiftChange) -> None:
        employee = self._person(item.person)
        other = self._person(item.other_person, employee) if item.other_person.strip() else None
        day = readings._parse_date(item.date)
        other_day = readings._parse_date(item.other_date) if item.other_date.strip() else day
        if day is None or other_day is None:
            self._refuse(NO_DAY.format(name=self.names[employee]))
        if item.action == "take_off":
            self._take_off(item, employee, day)
        elif item.action == "swap" and other is not None:
            self._swap(item, employee, day, other, other_day)
        else:
            self._assign(item, employee, day, other)

    def _refuse(self, text: str):
        self.result.refuse(text)
        raise _Stop

    def _ask(self, text: str):
        self.result.ask(text)
        raise _Stop

    def _person(self, name: str, already: str | None = None) -> str:
        employee = readings.find_person(name, self.people)
        if employee is None:
            if not readings.candidates(name, self.people) and readings.find_person(name, self.switched_off):
                self._refuse(services.SWITCHED_OFF_NOTE.format(name=name.strip()[:80]))
            self._refuse(services._unknown_person(name, self.people))
        if employee == already:
            self._refuse(SAME_PERSON.format(name=self.names[employee]))
        return employee

    def _version(self, day: date) -> ScheduleVersion:
        """The schedule of that day as "Grafik" shows it: the newest version, a draft before the published one."""
        period = self.ctx.qs(SchedulePeriod).filter(location=self.location, start__lte=day, end__gte=day).first()
        # After "Usuń grafik" the started shifts stay in a version, but the period waits to be arranged again.
        if period is None or period.status == SchedulePeriod.Status.COLLECTING:
            self._refuse(NO_SCHEDULE.format(day=services._short_day(day)))
        if period.pk not in self.versions:
            version = editing.latest_version(period)
            if version is None:
                self._refuse(NO_SCHEDULE.format(day=services._short_day(day)))
            if period.generation_runs.filter(status__in=ACTIVE).exists():
                self._refuse(services.ARRANGE_BUSY)
            version.period = period
            self.versions[period.pk] = version
        return self.versions[period.pk]

    def _seats(self, day: date) -> list[Shift]:
        if day not in self.seats:
            rows = self.ctx.qs(Shift).filter(version=self._version(day), date=day)
            self.seats[day] = list(
                rows.select_related("position", "shift_type", "assignment__employee__membership__user").order_by(
                    "start_at", "end_at", "slot_key"
                )
            )
        return self.seats[day]

    # ---------------------------------------------------------------- words about shifts

    def _hours(self, seat: Shift) -> tuple[time, time]:
        return seat.start_at.astimezone(self.tz).time(), seat.end_at.astimezone(self.tz).time()

    def _hours_words(self, seat: Shift) -> str:
        return _clock_words(*self._hours(seat))

    def _seat_words(self, seat: Shift) -> str:
        return f"{services._short_day(seat.date)}, {self._hours_words(seat)}, {seat.position.name}"

    def _holder_name(self, seat: Shift) -> str:
        person = seat.assignment.employee
        return self.names.get(str(person.pk)) or handover.person_name(person)

    def _group_words(self, seats: Iterable[Shift]) -> str:
        """ "05:00–13:00 (Piekarz) czy 13:00–21:00 (Piekarz)": each kind of place once."""
        return services._or_words(
            list(dict.fromkeys(f"{self._hours_words(seat)} ({seat.position.name})" for seat in seats))
        )

    # ---------------------------------------------------------------- finding the places

    def _fitting(self, item: llm.ShiftChange, name: str, seats: list[Shift]) -> tuple[list[Shift], dict[str, Any]]:
        """The places of a day that fit the hours, shift and position the manager named, and those as they were read."""
        try:
            start, end = services._clock(item.start_time), services._clock(item.end_time)
        except HttpError:
            self._refuse(BAD_HOURS.format(name=name))
        if start is not None and start == end:
            self._refuse(BAD_HOURS.format(name=name))
        kind = readings._lookup(item.shift_type, self.shift_types)
        if item.shift_type.strip() and kind is None and start is None:
            self._refuse(f"Nie znalazłem w tym lokalu zmiany „{item.shift_type.strip()[:80]}”.")
        start, end = self._right_way_round(
            start, end, [self._hours(s) for s in seats if kind and s.shift_type_id == kind.pk]
        )
        position = readings._lookup(item.position, self.positions)
        if item.position.strip() and position is None:
            self._refuse(f"Nie znalazłem w tym lokalu stanowiska „{item.position.strip()[:80]}”.")

        def fits(seat: Shift, by_kind: bool = True) -> bool:
            begins, ends = self._hours(seat)
            return (
                start in (None, begins)
                and end in (None, ends)
                and (kind is None or not by_kind or seat.shift_type_id == kind.pk)
                and (position is None or seat.position_id == position.pk)
            )

        found = [seat for seat in seats if fits(seat)]
        if not found and start is not None:  # the hours decide when the model also guessed the shift's name
            found = [seat for seat in seats if fits(seat, by_kind=False)]
        return found, {"start": start, "end": end, "kind": kind, "position": position}

    @staticmethod
    def _right_way_round(start: time | None, end: time | None, usual: list[tuple[time, time]]):
        """The hours with the only one given on the right side: "Ranna", 06:00–14:00, came with 06:00 as the end and the
        app asked about a shift it had just named (try-out of 2.01.2027). `usual`: the hours of that kind of shift."""
        begins, ends = {hours[0] for hours in usual}, {hours[1] for hours in usual}
        if start is None and end in begins - ends:
            return end, None
        if end is None and start in ends - begins:
            return None, start
        return start, end

    def _shift_of(self, item: llm.ShiftChange | None, employee: str, name: str, day: date) -> Shift | None:
        """The one shift this person has that day (narrowed by the words when they have several); None without any."""
        theirs = [s for s in self._seats(day) if str(s.assignment.employee_id) == employee]
        if len(theirs) > 1 and item is not None:
            theirs = self._fitting(item, name, theirs)[0] or theirs
        if len(theirs) > 1:
            self._ask(
                f"{name} ma w {services._short_day(day)} kilka zmian. O którą chodzi: {self._group_words(theirs)}?"
            )
        return theirs[0] if theirs else None

    def _assign(self, item: llm.ShiftChange, employee: str, day: date, other: str | None) -> None:
        name, when = self.names[employee], services._short_day(day)
        seats = self._seats(day)
        fitting, asked = self._fitting(item, name, seats)
        if other is not None:
            seat = self._shift_of(item, other, self.names[other], day)
            if seat is None:
                self._refuse(f"{self.names[other]} nie ma zmiany w {when} w grafiku tego lokalu.")
            if seat not in fitting:
                self._ask(f"{self.names[other]} ma w {when} zmianę {self._group_words([seat])}. Wpisać tam: {name}?")
            self._put(seat, employee)
            return
        if not item.extra and (mine := [s for s in fitting if str(s.assignment.employee_id) == employee]):
            self.result.already += [f"{name} ma zmianę {self._seat_words(seat)}" for seat in mine]
            return
        held = {
            str(pk)
            for pk in Position.objects.for_company(self.location.company_id)
            .filter(location=self.location, removed_at__isnull=True, employees__pk=employee)
            .values_list("pk", flat=True)
        }
        if not held and asked["position"] is None:
            self._refuse(f"{name} nie ma stanowiska w tym lokalu. Dodasz je w zakładce „Pracownicy”.")
        if asked["position"] is None:
            fitting = [seat for seat in fitting if str(seat.position_id) in held]
        free = [
            seat
            for seat in fitting
            if seat.pk in self.emptied or (seat.assignment.employee_id is None and seat.pk not in self.used)
        ]
        if len(self._groups(free)) == 1:
            self._put(free[0], employee)
            return
        if free:
            self._ask(f"Na którą zmianę w {when} wpisać osobę {name}: {self._group_words(free)}?")
        groups = self._groups(fitting)
        if groups and not item.extra:
            if len(groups) > 1:
                self._ask(
                    f"W {when} nie ma wolnego miejsca dla osoby {name}. Napisz godziny i czy wpisać ją zamiast kogoś, "
                    "czy dodatkowo."
                )
            there = ", ".join(self._holder_name(s) for s in fitting if s.assignment.employee_id is not None)
            self._ask(
                f"Na zmianie {self._group_words(fitting)} w {when} nie ma wolnego miejsca (jest: {there}). "
                f"Wpisać osobę {name} zamiast kogoś z tej zmiany czy dodatkowo?"
            )
        if len(groups) > 1:
            self._ask(f"Na którą zmianę w {when} dopisać osobę {name}: {self._group_words(fitting)}?")
        self._add(employee, day, held, asked, fitting[0] if fitting else None)

    def _groups(self, seats: list[Shift]) -> set[tuple]:
        return {(seat.start_at, seat.end_at, seat.position_id) for seat in seats}

    def _add(self, employee: str, day: date, held: set[str], asked: dict[str, Any], like: Shift | None) -> None:
        """A shift nobody planned: the hours the manager gave, or those of the shift the person joins."""
        name, when = self.names[employee], services._short_day(day)
        position = asked["position"] or (like.position if like is not None else None)
        if position is None:
            mine = [p for p in self.positions.values() if str(p.pk) in held]
            if len(mine) > 1:
                self._ask(
                    f"Na jakim stanowisku wpisać osobę {name} w {when}: {services._or_words([p.name for p in mine])}?"
                )
            position = mine[0]
        start, end = asked["start"], asked["end"]
        if like is not None:
            start, end = self._hours(like)
        elif asked["kind"] is not None and (start is None or end is None):
            usual = day_hours(self.location, day, asked["kind"], position, editing.used_set(self._version(day), day))
            start, end = start or usual[0], end or usual[1]
        if start is None or end is None:
            missing = "Od której do której" if start is end else "Do której" if end is None else "Od której"
            self._ask(f"{missing} godziny {name} ma pracować w {when}?")
        version = self._version(day)
        self._step(
            version.period_id,
            {
                "do": "add",
                "employee": employee,
                "date": day.isoformat(),
                "start": f"{start:%H:%M}",
                "end": f"{end:%H:%M}",
                "position": str(position.pk),
            },
            f"Dodam zmianę poza stałą obsadą: {name}, {when}, {_clock_words(start, end)}, {position.name}.",
        )
        self.gained.append((employee, day, *shift_bounds(day, start, end, self.tz)))

    def _put(self, seat: Shift, employee: str) -> None:
        self._use(seat, employee)
        before = seat.assignment.employee_id
        line = f"Wpiszę do grafiku: {self.names[employee]}, {self._seat_words(seat)}."
        if before is not None:
            line += f" Zastąpi osobę: {self._holder_name(seat)}."
        step = {"do": "put", "key": seat.slot_key, "employee": employee, "was": str(before) if before else None}
        self._step(self._version(seat.date).period_id, step, line)

    def _take_off(self, item: llm.ShiftChange, employee: str, day: date) -> None:
        """Off every shift of that day, or only the one the words name; nobody comes instead."""
        name, when = self.names[employee], services._short_day(day)
        theirs = [seat for seat in self._seats(day) if str(seat.assignment.employee_id) == employee]
        if not theirs:
            self._refuse(f"{name} nie ma zmiany w {when} w grafiku tego lokalu.")
        named = self._fitting(item, name, theirs)[0]
        if not named:
            self._ask(f"{name} ma w {when} zmianę {self._group_words(theirs)}. Zdjąć tę osobę z tej zmiany?")
        for seat in named:
            self._use(seat, None)
            step = {"do": "put", "key": seat.slot_key, "employee": None, "was": employee}
            line = f"Zdejmę ze zmiany bez zastępstwa: {name}, {self._seat_words(seat)}. To miejsce zostanie puste."
            self._step(self._version(day).period_id, step, line)
            self.emptied[seat.pk] = (step, line)

    def _swap(self, item: llm.ShiftChange, first: str, day: date, second: str, other_day: date) -> None:
        one, two = self.names[first], self.names[second]
        gives = self._shift_of(item, first, one, day)
        takes = self._shift_of(None if other_day != day else item, second, two, other_day)
        if day != other_day and gives is None and takes is None:
            # "Marta przyjdzie we wtorek za Tomka, a Tomek w czwartek za Martę": the days they come, not the days they
            # have now. Nobody has a shift on the days as read, so only the other way round can be meant.
            gives, takes = self._shift_of(None, first, one, other_day), self._shift_of(None, second, two, day)
            if gives is not None and takes is not None:
                day, other_day = other_day, day
            else:
                gives = takes = None
        if gives is None or takes is None:
            if day != other_day or gives is takes:
                who, when = (one, day) if gives is None else (two, other_day)
                self._refuse(f"{who} nie ma zmiany w {services._short_day(when)} w grafiku tego lokalu.")
            # "Zamień Anię na Kasię w piątek": only one of them works then, so the other one takes the shift.
            self._put(*((takes, first) if gives is None else (gives, second)))
            return
        if self._version(day).pk != self._version(other_day).pk:
            self._refuse(OTHER_SCHEDULE)
        if day == other_day and len(self._groups([gives, takes])) == 1:
            self._refuse(SAME_SHIFT.format(first=one, second=two, day=services._short_day(day)))
        self._use(gives, second)
        self._use(takes, first)
        self._step(
            self._version(day).period_id,
            {
                "do": "swap",
                "first": {"key": gives.slot_key, "employee": first},
                "second": {"key": takes.slot_key, "employee": second},
            },
            f"Zamienię: {one} dostanie zmianę {self._seat_words(takes)}, a {two} zmianę {self._seat_words(gives)}.",
        )

    def _use(self, seat: Shift, employee: str | None) -> None:
        if employee is not None and seat.pk in self.emptied:  # somebody comes after all: one change, not two
            step, line = self.emptied.pop(seat.pk)
            period_id = self._version(seat.date).period_id
            self.steps[period_id].remove(step)
            self.lines[period_id].remove(line)
        elif seat.pk in self.used:
            self._refuse(TWICE.format(shift=self._seat_words(seat)))
        self.used[seat.pk] = employee
        if employee is not None:
            self.gained.append((employee, seat.date, seat.start_at, seat.end_at))

    def _step(self, period_id, step: dict[str, Any], line: str) -> None:
        self.steps.setdefault(period_id, []).append(step)
        self.lines.setdefault(period_id, []).append(line)

    # ---------------------------------------------------------------- which version is changed

    def write_down(self) -> None:
        kept = [
            (str(seat.assignment.employee_id), seat)
            for seats in self.seats.values()
            for seat in seats
            if seat.assignment.employee_id is not None and seat.pk not in self.used
        ]
        busy = {(person, seat.date) for person, seat in kept} | {(person, day) for person, day, *_ in self.gained}
        for seats in self.seats.values():
            for seat in seats:
                person = str(seat.assignment.employee_id)
                if seat.pk in self.used and (person, seat.date) not in busy:
                    self.result.freed.setdefault(person, set()).add(seat.date)
        # "Przenieś Anię z rana na popołudnie" leaves the morning too: say so, so nobody works twice by surprise (a
        # shift at the same time is a clash, and the plan takes the person off it).
        for person, day, start, end in self.gained:
            for holder, seat in kept:
                if holder == person and seat.date == day and not (seat.start_at < end and start < seat.end_at):
                    self.result.note(
                        f"{self.names[person]} ma tego dnia też zmianę {self._seat_words(seat)} i na niej zostaje. "
                        "Napisz, jeśli mam z niej zdjąć tę osobę."
                    )
        for period_id, steps in self.steps.items():
            version = self.versions[period_id]
            self.result.entries.append(
                {
                    "period_id": str(period_id),
                    "version_id": str(version.pk),
                    "mode": self._mode(version, steps),
                    "steps": steps,
                    "lines": self.lines[period_id],
                }
            )

    def _mode(self, version: ScheduleVersion, steps: list[dict[str, Any]]) -> str:
        if version.status != ScheduleVersion.Status.PUBLISHED:
            return DRAFT
        if any(step["do"] == "add" or _empties(step) for step in steps):
            return NEW_DRAFT
        # In place nobody can be taken off another shift at the same time, so they would be on both.
        loaded = editing.load_version(version)
        clashes = editing.find_clashes(loaded, _by_key(steps), _managed(self.ctx))
        return NEW_DRAFT if clashes else PUBLISHED


def _clock_words(start: time, end: time) -> str:
    return f"{start:%H:%M}–{end:%H:%M}"


def _managed(ctx: TenantContext) -> set[str]:
    return {str(pk) for pk in ctx.managed_locations().values_list("pk", flat=True)}


def _empties(step: dict[str, Any]) -> bool:
    """Somebody leaves the place and nobody comes instead."""
    return step["do"] == "put" and step["employee"] is None


def _by_key(steps: list[dict[str, Any]]) -> dict[str, str | None]:
    """slot key -> who gets it (None: nobody), for the changes on places that exist."""
    result = {}
    for step in steps:
        if step["do"] == "put":
            result[step["key"]] = step["employee"]
        elif step["do"] == "swap":
            result[step["first"]["key"]] = step["second"]["employee"]
            result[step["second"]["key"]] = step["first"]["employee"]
    return result


def _held_before(steps: list[dict[str, Any]]) -> dict[str, str | None]:
    """slot key -> who had it when the plan was made."""
    result = {}
    for step in steps:
        if step["do"] == "put":
            result[step["key"]] = step["was"]
        elif step["do"] == "swap":
            result |= {step[side]["key"]: step[side]["employee"] for side in ("first", "second")}
    return result


# ----------------------------------------------------------------------------------------------- making the changes


@dataclass
class _Found:
    """What came up while making the changes of one schedule."""

    problems: list[str] = field(default_factory=list)  # hard ones the manager may overrule: accepting the plan does
    clashes: list[str] = field(default_factory=list)  # other shifts at the same time the people are taken off
    periods: set[str] = field(default_factory=set)  # schedules of other locations changed by that
    warnings: list[str] = field(default_factory=list)


def try_out(
    ctx: TenantContext,
    location: Location,
    result: Changes,
    availability: list[dict[str, Any]],
    arranging: SchedulePeriod | None = None,
) -> None:
    """Make the changes and undo them: the plan's lines then say what stands in their way. `availability`: the days the
    same plan marks in people's calendars, saved first. `arranging`: the period the same plan arranges again."""
    if result.rejected or result.question or not result.entries:
        return
    with transaction.atomic():
        lock(ctx, result.entries)
        try:
            calendars.apply(ctx, location, {"availability": availability})
            for entry in result.entries:
                again = arranging is not None and str(arranging.pk) == entry["period_id"]
                found = _carry_out(ctx, location, entry, pin=again)
                entry["problems"], entry["clashes"] = found.problems, found.clashes
                entry["also_periods"] = sorted(found.periods)
                _describe(ctx, entry, found, again, result)
        except HttpError as exc:
            result.refuse(exc.message)
        transaction.set_rollback(True)  # notifications, history rows and drafts included


def _describe(ctx: TenantContext, entry: dict[str, Any], found: _Found, again: bool, result: Changes) -> None:
    result.lines += entry.pop("lines")
    result.lines += [f"{text} Zdejmę tę osobę z tamtej zmiany." for text in found.clashes]
    if found.problems:
        result.lines.append(f"Zapiszę to mimo przeszkód: {' '.join(found.problems)}")
    period = ctx.qs(SchedulePeriod).get(pk=entry["period_id"])
    entry["note"] = NOTES[entry["mode"]].format(label=services._period_label(period))
    if again and not all(map(_empties, entry["steps"])):
        entry["note"] += " Te zmiany przypnę, więc nowe układanie ich nie ruszy."
    if entry["note"] not in result.notes:
        result.notes.insert(0, entry["note"])
    if again and any(map(_empties, entry["steps"])):
        result.note(FILLED_AGAIN)
    for warning in found.warnings[:3]:
        result.note(f"Po tej zmianie: {warning}")


def lock(ctx: TenantContext, entries: list[dict[str, Any]]) -> None:
    """The company, then every schedule the plan changes, always in the same order; people come after them."""
    lock_company(ctx.company.pk)
    ids = {pk for entry in entries for pk in (entry["period_id"], *entry.get("also_periods", []))}
    for pk in sorted(ids):
        ctx.qs(SchedulePeriod).select_for_update(no_key=True).filter(pk=pk).first()


def apply(ctx: TenantContext, location: Location, plan: dict[str, Any]) -> None:
    """Save the accepted changes (inside the caller's transaction, after `lock`); any refusal undoes the whole plan."""
    again = (plan.get("arrange") or {}).get("period_id")
    try:
        for entry in plan.get("shifts") or []:
            _carry_out(ctx, location, entry, pin=again == entry["period_id"], seen=entry)
    except HttpError as exc:
        raise HttpError(409, f"{exc.message} {services.NOTHING_SAVED} Napisz polecenie jeszcze raz.") from exc


def _carry_out(
    ctx: TenantContext, location: Location, entry: dict[str, Any], *, pin: bool, seen: dict[str, Any] | None = None
) -> _Found:
    """Make the changes of one schedule. `seen`: the plan the manager accepted; anything it did not name refuses."""
    period = ctx.qs(SchedulePeriod).filter(pk=entry["period_id"], location=location).first()
    version = editing.latest_version(period) if period is not None else None
    draft = version is not None and version.status == ScheduleVersion.Status.DRAFT
    if version is None or str(version.pk) != entry["version_id"] or draft != (entry["mode"] == DRAFT):
        raise HttpError(409, STALE)
    if period.generation_runs.filter(status__in=ACTIVE).exists():
        raise HttpError(409, services.ARRANGE_BUSY)
    if entry["mode"] == NEW_DRAFT:
        version = editing.start_draft(version, ctx.user)
    before = _held_before(entry["steps"])
    rows = {
        row.shift.slot_key: row
        for row in ctx.qs(Assignment)
        .filter(shift__version=version, shift__slot_key__in=list(before))
        .select_related("shift__version__period", "shift__location", "shift__position")
    }
    if {key: str(row.employee_id) if row.employee_id else None for key, row in rows.items()} != before:
        raise HttpError(409, STALE)
    if entry["mode"] == PUBLISHED:
        return _in_place(ctx, entry["steps"], rows, seen)
    return _in_draft(ctx, version, entry["steps"], rows, pin, seen)


def _as_seen(found: _Found, seen: dict[str, Any] | None) -> None:
    if seen is None:
        return
    if set(found.problems) - set(seen["problems"]) or set(found.clashes) - set(seen["clashes"]):
        raise HttpError(409, STALE)


def _in_place(
    ctx: TenantContext, steps: list[dict[str, Any]], rows: dict[str, Assignment], seen: dict[str, Any] | None
) -> _Found:
    """The published schedule, as "Zmień obsadę sam" changes it: the people are told at once."""
    found = _Found()
    for step in steps:
        if step["do"] == "swap":
            first, second = rows[step["first"]["key"]], rows[step["second"]["key"]]
            problems = handover.swap_problems(first, second)
        else:
            row = rows[step["key"]]
            taker = ctx.qs(EmployeeProfile).filter(pk=step["employee"], is_active=True).first()
            verdicts = handover.check_assignment(row, [taker], also_location=True) if taker is not None else []
            if not verdicts:
                raise HttpError(409, editing.PERSON_GONE)
            problems = verdicts[0].problems
        found.problems += [text for text in problems if text not in found.problems]
        _as_seen(found, seen)
        if step["do"] == "swap":
            handover.manager_swap(first, second, ctx.user, force=bool(problems))
        else:
            handover.manager_reassign(row, taker, ctx.user, force=bool(problems))
    return found


def _in_draft(
    ctx: TenantContext,
    version: ScheduleVersion,
    steps: list[dict[str, Any]],
    rows: dict[str, Assignment],
    pin: bool,
    seen: dict[str, Any] | None,
) -> _Found:
    """The draft, as "Grafik" changes it. People on places that exist change together, so what one of them leaves is
    not counted against another; then the shifts nobody planned, one by one."""
    found, manages = _Found(), _managed(ctx)

    def accept(check: editing.CheckResult) -> dict[str, bool]:
        blocked = next((clash for clash in check.clashes if not clash.can_remove), None)
        if blocked is not None:
            raise HttpError(409, f"{blocked.text} {blocked.reason}")
        problems = check.problems_if_removed if check.clashes else check.problems
        if problems and not (check.can_force_if_removed if check.clashes else check.can_force):
            raise HttpError(409, f"Tej zmiany nie można zapisać: {' '.join(problems)}")
        found.problems += [text for text in problems if text not in found.problems]
        found.clashes += [clash.text for clash in check.clashes if clash.text not in found.clashes]
        found.periods |= {clash.period_id for clash in check.clashes if clash.kind != "here"}
        found.warnings += [text for text in check.warnings if text not in found.warnings]
        _as_seen(found, seen)
        return {"force": bool(problems), "remove_clashes": bool(check.clashes)}

    changes = {str(rows[key].shift_id): employee for key, employee in _by_key(steps).items()}
    if changes:
        check, _ = editing.check_changes(editing.load_version(version), changes, manages)
        editing.apply_changes(version, changes, ctx.user, manages=manages, **accept(check))
        if pin:
            ctx.qs(Assignment).filter(shift__in=list(changes), employee__isnull=False).update(pinned=True)
    for step in steps:
        if step["do"] != "add":
            continue
        position = ctx.qs(Position).filter(pk=step["position"], removed_at__isnull=True).first()
        if position is None:
            raise HttpError(409, STALE)
        place = (
            date.fromisoformat(step["date"]),
            time.fromisoformat(step["start"]),
            time.fromisoformat(step["end"]),
            position,
            step["employee"],
        )
        check = editing.check_new_shift(version, *place, manages=manages)
        editing.add_shift(version, *place, ctx.user, manages=manages, **accept(check))
    return found


def where_saved(plan: dict[str, Any]) -> str | None:
    """Whether accepting the plan leaves something to publish ("draft"), or changes what people see at once."""
    modes = {entry["mode"] for entry in plan.get("shifts") or []}
    return None if not modes else PUBLISHED if modes == {PUBLISHED} else DRAFT
