"""The manager's chat changes people's availability ("Ania nie może we wtorki w styczniu", docs/plan.md 74).

`check` (worker) turns what the assistant read into days to mark, with the plan's lines about them; nothing is saved.
`apply` (the manager accepted the plan) saves them exactly as the window "Zmień" does
(`availability.api.change_person_days`): the same rights, closed days and one notification for each person.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, time, timedelta
from typing import Any
from uuid import UUID

from ninja.errors import HttpError

from apps.assistant import llm, readings, services, tools
from apps.availability import api as availability
from apps.availability.api import MAX_AHEAD_DAYS, NO_HOURS, UNMARKED, DayIn, DayValue
from apps.availability.models import AvailabilityState, AvailabilitySubmission
from apps.leave import services as leave
from apps.scheduling.models import Assignment, SchedulePeriod
from apps.scheduling.periods import month_end
from apps.staffing.models import EmployeeProfile
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location

SAVED_NOTE = "Dyspozycje zapiszę w kalendarzu od razu po zatwierdzeniu."
TOLD_NOTE = " Pracownik dostanie powiadomienie."
ON_LEAVE = (
    "Pomijam dni urlopu, o którym nie decydujesz ({name}: {days}). Zmieni je ta osoba, gdy wycofa urlop, albo "
    "kierownik, który o nim decyduje."
)
NO_DAYS = "Dyspozycje osoby {name}: napisz, o które dni albo o który miesiąc chodzi."
BAD_DAYS = "Dyspozycje osoby {name}: nie rozumiem dni. Podaj daty, dni tygodnia albo miesiąc."
UNTIL = "Zmienię dni tylko do {last:%d.%m.%Y}. Jeśli ma tak zostać dłużej, napisz, do kiedy."
BAD_HOURS = "Dyspozycje osoby {name}: nie rozumiem godzin. Podaj najwyżej dwa przedziały, na przykład 8:00–16:00."
NOBODY_COLLECTS = "Ten lokal nie zbiera teraz dyspozycji, więc nie ma czego oznaczyć jako komplet."
GONE = "Okresu z tego planu już nie ma."

STATE_WORDS = {
    AvailabilityState.CANNOT.value: "„nie mogę”",
    AvailabilityState.NEUTRAL.value: "„mogę”",
    AvailabilityState.PREFER.value: "„chętnie”",
}
# From this many separate days on, days that repeat every week are said by their weekday.
MANY_DAYS = 7
MOST_LEFT_OUT = 3  # so many days may be missing from such a row ("bez śr. 20.01", marked already)
# "Może tylko od 5 do 14" says what is possible; "chętnie" has words of its own.
ONLY_CAN = re.compile(r"\bmo(?:że|gą|ze)\b", re.I)
GLADLY = re.compile(r"\bchętn|\bchetn|\bwol[ią]|\bnajlepiej|\blubi|\bchc[eą]", re.I)
# What stands before the name of a month ("w styczniu", "1 stycznia", "do końca lutego", "w styczniu i lutym").
# A person's name looks like one too: "Maja nie może we wtorki", "Jan Kwiecień ma urlop".
BEFORE_A_MONTH = re.compile(r"(?:\b(?:w|we|na|do|od|przez|cały|całego|końca|początku|i|oraz)|\d\.?|,)\s*$", re.I)
ALSO_A_NAME = re.compile(r"(?:\b(?:i|oraz)|,)\s*maja\b", re.I)
# "Od lutego nie pracuje w niedziele": without an end, so the plan says where it ends.
FROM_A_MONTH = re.compile(rf"\bod\s+(?:początku\s+)?(?:{'|'.join(tools.MONTH_WORDS)})(?!.*\bdo\b)", re.I | re.S)
MIDNIGHT = "00:00"
Window = tuple[str, str]  # "HH:MM", an end "00:00" = midnight, an end before the start = the next morning


@dataclass
class Changes:
    """What the plan does with people's calendars: the days to save, the plan's lines and notes about them."""

    entries: list[dict[str, Any]] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    # The notes that say why nothing can be saved: all that is left of a blocked plan.
    reasons: list[str] = field(default_factory=list)
    already: list[str] = field(default_factory=list)
    skipped: bool = False
    rejected: bool = False

    def note(self, text: str) -> None:
        if text not in self.notes:
            self.notes.append(text)

    def refuse(self, text: str) -> None:
        self.note(text)
        if text not in self.reasons:
            self.reasons.append(text)
        self.rejected = True

    def opened(self, employee: str) -> set[date]:
        """Days the plan changes to something else than "nie mogę"."""
        return {
            date.fromisoformat(day["date"])
            for entry in self.entries
            if entry["employee"] == employee
            for day in entry["days"]
            if day["state"] != AvailabilityState.CANNOT
        }


@dataclass(frozen=True)
class _Mark:
    """One change the assistant read, checked: these days get this state and hours."""

    days: frozenset[date]
    state: str
    windows: tuple[Window, ...]
    one_shift: bool


def check(
    ctx: TenantContext,
    location: Location,
    items: list[llm.AvailabilityChange],
    people: dict[str, str],
    text: str,
    today: date,
    period: SchedulePeriod | None = None,
    screen: SchedulePeriod | None = None,
    arranging: bool = False,
    freed: dict[str, set[date]] | None = None,
) -> Changes:
    """`people`: label -> id of the location's active people. `period`: of the agreements; `screen`: on the manager's
    screen, both only for a message that names no days. `arranging`: the plan arranges the agreements' period too.
    `freed`: person -> days on which the same plan gives their shifts to somebody else."""
    result = Changes()
    switched_off = services._people(location, active=False) if items else {}
    names = {pid: label for label, pid in people.items()}
    wishes: dict[str, list[_Mark]] = {}
    complete: list[str] = []
    for item in items:
        employee = readings.find_person(item.person, people)
        if employee is None:
            if not readings.candidates(item.person, people) and readings.find_person(item.person, switched_off):
                result.note(services.SWITCHED_OFF_NOTE.format(name=item.person.strip()[:80]))
                result.skipped = True
            else:
                result.refuse(services._unknown_person(item.person, people))
            continue
        if item.complete and employee not in complete:
            complete.append(employee)
        state = item.state
        if state == AvailabilityState.PREFER and ONLY_CAN.search(text) and not GLADLY.search(text):
            state = AvailabilityState.NEUTRAL.value  # "może tylko od 5 do 14" came back as "chętnie" (29.12.2026)
        windows = _windows_in(item.hours)
        if windows is None:
            result.refuse(BAD_HOURS.format(name=names[employee]))
            continue
        if item.complete and not (item.dates or item.weekdays):
            continue  # "to już komplet Ani na styczeń" marks no days
        days, assumed = _days_of(item, text, today, [screen, period])
        if days is None:
            result.refuse(BAD_DAYS.format(name=names[employee]))
        elif days:
            wishes.setdefault(employee, []).append(
                _Mark(frozenset(days), state, tuple(windows), item.one_shift and len(windows) == 2)
            )
            if assumed:
                first, last = assumed
                result.note(
                    f"Zmienię tylko dni {first:%d.%m}–{last:%d.%m.%Y}. Jeśli chodzi o inne, napisz, od kiedy do kiedy."
                )
            elif FROM_A_MONTH.search(text) and max(days) <= month_end(min(days)):
                result.note(UNTIL.format(last=max(days)))
        else:
            result.refuse(NO_DAYS.format(name=names[employee]))
    told = False
    for employee in dict.fromkeys([*wishes, *complete]):
        profile = (
            ctx.qs(EmployeeProfile).filter(pk=employee).select_related("membership__user", "home_location").first()
        )
        if profile is None:
            result.refuse(services._unknown_person(names[employee], people))
            continue
        entry = _checked_days(ctx, profile, names[employee], wishes.get(employee, []), today, result)
        changed = {date.fromisoformat(day["date"]): day for day in entry["days"]}
        if changed:
            again = (period.start, period.end) if arranging and period is not None else None
            off = (freed or {}).get(employee, set())
            _say_what_stays(ctx, profile, names[employee], changed, again, result, off)
        if employee in complete:
            _complete(ctx, location, profile, names[employee], set(changed), [screen, period], today, entry, result)
        if entry["days"] or "complete" in entry:
            result.entries.append(entry)
            user = profile.membership.user
            told = told or (user.pk != ctx.user.pk and not user.invited_phone)
    if result.entries:
        result.notes.insert(0, SAVED_NOTE + (TOLD_NOTE if told else ""))
    return result


# "Julia zachorowała", "Ania jest chora", "Kuba na L4", "nie przyjdzie"; not "nie jest już chora".
ABSENT = re.compile(
    r"\bzachorowa|\bchor(?:a|y|uje)\b|\bl-?4\b|\bzwolnieni\w+ lekarsk|\bnie (?:przyjdzie|pojawi się)", re.I
)
BACK = re.compile(r"\bnie jest\b|\bjuż zdrow", re.I)


def absent_before(
    freed: dict[str, set[date]], items: list[llm.AvailabilityChange], people: dict[str, str], written: list[str]
) -> list[llm.AvailabilityChange]:
    """ "Nie mogę" of the person who is being replaced, when the manager wrote right before that they do not come:
    "Julia zachorowała i nie przyjdzie 5.02. Kto może wejść za nią?", then "To wpisz Martę" (M6 of the try-outs: the
    model forgot Julia 4 times of 4). `written`: the manager's messages, this one first. Nothing when the model
    changes that person's days itself, or when the message before names other days."""
    before = written[1] if len(written) > 1 else ""
    said = [part for part in re.split(r"[.,;:!?\n]", before) if ABSENT.search(part) and not BACK.search(part)]
    if not said:
        return []
    named_days = tools._days(before)
    changed = {readings.find_person(item.person, people) for item in items}

    def spoken_of(pattern: Callable[[str], str]) -> set[str]:
        found = {label: re.compile(rf"\b{pattern(label.split()[0])}", re.I) for label in people}
        return {people[label] for label, name in found.items() if any(name.search(part) for part in said)}

    # "Tomek" is nobody's name on the list, so there "Tomasz" is meant.
    absent = spoken_of(lambda name: rf"{tools._name_forms(name)}\b") or spoken_of(lambda name: re.escape(name[:3]))
    added = []
    for label, employee in people.items():
        days = [
            day.isoformat()
            for day in sorted(freed.get(employee, ()))
            if not named_days
            or named_days & {day.isoformat(), f"{day.day}.{day.month}", f"{day.day}.{day.month}.{day.year}"}
        ]
        if days and employee in absent and employee not in changed:
            change = {"person": label, "state": "cannot", "dates": days, "weekdays": [], "hours": []}
            added.append(llm.AvailabilityChange(**change, one_shift=False, complete=False))
    return added


def _windows_in(hours: list[llm.DayHours]) -> list[Window] | None:
    """The hours as windows of a day, [] for the whole day; None when they are not hours of a day."""
    windows = []
    for item in hours:
        start, end = readings._hours(item.from_time, item.to_time)
        if start is False or end is False:
            return None
        window = (start or MIDNIGHT, end or MIDNIGHT)
        if window == (MIDNIGHT, MIDNIGHT):
            continue
        if window[0] == window[1]:
            return None
        windows.append(window)
    return sorted(set(windows)) if len(windows) <= readings.MAX_WINDOWS else None


def _days_of(
    item: llm.AvailabilityChange | llm.CalendarMark, text: str, today: date, periods: list[SchedulePeriod | None]
) -> tuple[set[date] | None, tuple[date, date] | None]:
    """(the days a change is about, the span the app chose itself for a message that names none). Weekdays narrow the
    ranges; a day given by its date always counts. None = days that cannot be read, an empty set = no days at all."""
    if any(not 1 <= day <= 7 for day in item.weekdays):
        return None, None
    week = {day - 1 for day in item.weekdays}
    ranges, days = [], set()
    written = readings.range_as_written(item.dates, text)
    if len(written) > len(item.dates):  # "od 4 do 10 stycznia" of which the model kept only the ends
        ranges.append((date.fromisoformat(written[0]), date.fromisoformat(written[-1])))
    else:
        for value in item.dates:
            ends = [readings._parse_date(end.strip()) for end in value.split("..")]
            if None in ends or len(ends) > 2:
                return None, None
            if len(ends) == 2:
                ranges.append((min(ends), max(ends)))
            else:
                days.add(ends[0])
    assumed = None
    if not ranges and (week or not days) and not (days and all(day.weekday() in week for day in days)):
        # "Ania nie może we wtorki (w styczniu)": the months the message names, else the period on the screen.
        if months := months_named(text):
            ranges = [_month(today, month) for month in months]
        elif week and (span := _open_period(periods, today)):
            ranges, assumed = [span], span
        elif week:
            return days, None
    # A year of the wrong century must not become a million days.
    first, last = today - timedelta(days=MAX_AHEAD_DAYS), today + timedelta(days=2 * MAX_AHEAD_DAYS)
    for start, end in ranges:
        if start > last or end < first:
            return None, None
        inside = availability.days_between(max(start, first), min(end, last))
        days |= {day for day in inside if not week or day.weekday() in week}
    return days, assumed


def months_named(text: str) -> set[int]:
    """The months a message is about ("w styczniu"), without names of people that sound like one."""
    return {
        int(match.lastgroup[1:])
        for match in tools.MONTH_WORD.finditer(text)
        if (before := BEFORE_A_MONTH.search(text, 0, match.start())) and not ALSO_A_NAME.match(text, before.start())
    }


# Which month's schedule or availability is meant: "na luty", "ułóż luty", "grafik lutowy"; not "termin do 20 stycznia".
ASKED_MONTH = re.compile(r"\b(?:na|za|ułóż|grafik|miesiąc|cały|całego|następny|przyszły|poproś o)\s+$", re.I)


def months_asked(text: str) -> set[int]:
    """The months a message wants something done for as a whole."""
    return {
        int(match.lastgroup[1:])
        for match in tools.MONTH_WORD.finditer(text)
        if ASKED_MONTH.search(text, 0, match.start())
    }


def _month(today: date, month: int) -> tuple[date, date]:
    """The nearest such month that has not passed, from today when it is this one."""
    first = date(today.year + (month < today.month), month, 1)
    return max(first, today), (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)


def _open_period(periods: list[SchedulePeriod | None], today: date) -> tuple[date, date] | None:
    return next(((max(p.start, today), p.end) for p in periods if p is not None and p.end >= today), None)


def _checked_days(
    ctx: TenantContext, profile: EmployeeProfile, name: str, marks: list[_Mark], today: date, result: Changes
) -> dict[str, Any]:
    """The plan's entry for a person: only the days that really change, and what they were (`seen`)."""
    entry: dict[str, Any] = {"employee": str(profile.pk), "days": [], "seen": []}
    asked = set().union(*(mark.days for mark in marks))
    if not asked:
        return entry
    last = today + timedelta(days=MAX_AHEAD_DAYS)
    closed, _ = availability.closed_and_arranged(ctx, profile, min(asked), max(asked))
    past, far = {d for d in asked if d < today}, {d for d in asked if d > last}
    elsewhere = asked & closed - past - far
    open_days = asked - past - far - elsewhere
    for days, words in (
        (past, "Pomijam dni, które już minęły ({name}: {days})."),
        (far, "Pomijam dni ponad rok naprzód ({name}: {days}): tak daleko kalendarz nie sięga."),
        (
            elsewhere,
            "Pomijam dni, na które grafik ułożył już kierownik innego lokalu tej osoby ({name}: {days}). Uzgodnij "
            "z nim zmianę jej dyspozycji.",
        ),
    ):
        if days:
            say = result.note if open_days else result.refuse
            say(words.format(name=name, days=readings._date_words(sorted(days))))
    if not open_days:
        return entry
    now = availability.marked_days(ctx, profile, open_days)
    wanted, given_up = wanted_days(marks, open_days, now)
    on_leave = {
        d for d in leave.days_not_mine(ctx, profile) & open_days if _said(wanted[d]) != _said(now.get(d, UNMARKED))
    }
    if on_leave:
        open_days -= on_leave
        say = result.note if open_days else result.refuse
        say(ON_LEAVE.format(name=name, days=readings._date_words(sorted(on_leave))))
        wanted, given_up = wanted_days(marks, open_days, now)
    if given_up:
        hours = " i ".join(readings.hours_words({"from_time": a, "to_time": b}) for a, b in sorted(given_up))
        result.note(
            f"Kalendarz mieści dwa przedziały godzin na dzień, więc {name} nie będzie mieć „mogę” w godzinach {hours}."
        )
    same: dict[str, list[date]] = {}
    changed: dict[str, dict[str, list[date]]] = {}
    for day in sorted(open_days):
        value, before = wanted[day], now.get(day, UNMARKED)
        if _said(value) == _said(before):
            same.setdefault(_said(value), []).append(day)
            continue
        entry["days"].append(_as_json(day, value))
        entry["seen"].append(_as_json(day, before))
        changed.setdefault(_said(value), {}).setdefault(_said(before), []).append(day)
    result.lines += [
        f"Zmienię dyspozycje: {name}, {days_words([d for days in was.values() for d in days])}: {words}.{_was(was)}"
        for words, was in changed.items()
    ]
    result.already += [f"dyspozycje osoby {name}, {days_words(days)}: {words}" for words, days in same.items()]
    return entry


def wanted_days(
    marks: list[_Mark], open_days: set[date], now: dict[date, DayValue]
) -> tuple[dict[date, DayValue], set[Window]]:
    """What the marked days become, and the hours given up because a day has at most two windows. "W styczniu tylko
    rano, ale 5 stycznia wcale": whatever is about fewer days wins."""
    wanted: dict[date, DayValue] = {}
    given_up: set[Window] = set()
    for mark in sorted(marks, key=lambda mark: -len(mark.days)):
        for day in mark.days & open_days:
            taken = now.get(day, UNMARKED)
            if mark.windows and mark.state == taken[0] == AvailabilityState.CANNOT and day not in wanted:
                wanted[day] = taken  # "nie może od 9 do 12" on a day off anyway opens nothing
                continue
            wanted[day], dropped = _marked(mark, wanted.get(day) or now.get(day, UNMARKED))
            given_up.update(dropped)
    return wanted, given_up


def _marked(mark: _Mark, before: DayValue) -> tuple[DayValue, list[Window]]:
    """What a day becomes, and the hours given up because a day has at most two windows. "Nie mogę" is always a whole
    day: hours somebody cannot work are cut out of the hours they can, as in "Kiedy mogę"."""
    if mark.state != AvailabilityState.CANNOT:
        return (mark.state, _hours(mark.windows, mark.one_shift)), []
    if not mark.windows:
        return (mark.state, NO_HOURS), []
    state, hours = before
    own = None if state == AvailabilityState.CANNOT else _windows(hours) or None
    left, dropped = readings.windows_left(mark.windows, own)
    if not left:
        return (AvailabilityState.CANNOT.value, NO_HOURS), []
    kept = state if state == AvailabilityState.PREFER else AvailabilityState.NEUTRAL.value
    return (kept, _hours(left, bool(hours[4]) and len(left) == 2)), dropped


def _windows(hours: availability.Hours) -> list[Window]:
    def clock(value: time | None) -> str:
        return f"{value:%H:%M}" if value is not None else MIDNIGHT

    first, second = (clock(hours[0]), clock(hours[1])), (clock(hours[2]), clock(hours[3]))
    return [window for window in (first, second) if window != (MIDNIGHT, MIDNIGHT)]


def _hours(windows: Iterable[Window], one_shift: bool) -> availability.Hours:
    times = [time.fromisoformat(value) for window in windows for value in window]
    return (*times, *[None] * (4 - len(times)), one_shift)


def _said(value: DayValue) -> str:
    """ "„nie mogę”", "„mogę” tylko do 9:00 i od 11:00", "„chętnie” tylko 6:00–10:00 albo 16:00–22:00"."""
    state, hours = value
    windows = _windows(hours)
    words = readings.can_words(windows)
    if hours[4]:
        words = words.replace(" i ", " albo ")
    return STATE_WORDS[state] + (f" tylko {words}" if windows else "")


def _was(days: dict[str, list[date]]) -> str:
    """What the changed days had: " Było: „chętnie”.", " Było: pon. 11.01 „chętnie”; czw. 14.01 „mogę” tylko do 15:00."
    An untouched day is "mogę" anyway: only what somebody marked is worth saying."""
    marked = {words: dates for words, dates in days.items() if words != _said(UNMARKED)}
    if not marked:
        return ""
    if len(days) == 1:
        return f" Było: {next(iter(days))}."
    return f" Było: {'; '.join(f'{days_words(dates)} {words}' for words, dates in marked.items())}."


def _as_json(day: date, value: DayValue) -> dict[str, Any]:
    state, hours = value
    return DayIn(date=day, state=state, **dict(zip(availability.HOUR_FIELDS, hours, strict=True))).model_dump(
        mode="json"
    )


def days_words(days: list[date]) -> str:
    """Exactly which days: "wt. 05.01, czw. 07.01–niedz. 10.01"; many that repeat every week: "we wtorki od 05.01 do
    30.03 (13 dni)"."""
    days = sorted(days)
    groups: list[list[date]] = []
    for day in days:
        if groups and day == groups[-1][-1] + timedelta(days=1):
            groups[-1].append(day)
        else:
            groups.append([day])
    week = sorted({day.weekday() for day in days})
    every = [day for day in sorted(availability.days_between(days[0], days[-1])) if day.weekday() in week]
    left_out = [day for day in every if day not in days]
    if len(groups) >= MANY_DAYS and len(left_out) <= MOST_LEFT_OUT:
        count = readings._day_count(len(days))
        but = f", bez {', '.join(map(services._short_day, left_out))}" if left_out else ""
        dates = "%d.%m" if days[0].year == days[-1].year else "%d.%m.%Y"
        return f"{readings._weekday_words(week)} od {days[0]:{dates}} do {days[-1]:{dates}} ({count}{but})"
    words = []
    for group in groups:
        if len(group) >= 3:
            words.append(f"{services._short_day(group[0])}–{services._short_day(group[-1])}")
        else:
            words += map(services._short_day, group)
    return ", ".join(words)


def _say_what_stays(
    ctx: TenantContext,
    profile: EmployeeProfile,
    name: str,
    changed: dict[date, dict[str, Any]],
    again: tuple[date, date] | None,
    result: Changes,
    off: set[date],
) -> None:
    """A schedule already arranged for these days does not change by itself: name the person's shifts on the days they
    can now work less. `again`: days the same plan arranges anew; `off`: days it takes the person's shifts from them."""
    from apps.scheduling.editing import latest_version

    _, arranged = availability.closed_and_arranged(ctx, profile, min(changed), max(changed))
    days = {day for day in arranged & set(changed) if again is None or not again[0] <= day <= again[1]} - off
    if not days:
        return
    periods = (
        ctx.qs(SchedulePeriod)
        .filter(location__in=ctx.managed_locations(), start__lte=max(days), end__gte=min(days))
        .exclude(status=SchedulePeriod.Status.COLLECTING)
    )
    versions = [version for version in map(latest_version, periods) if version is not None]
    fewer = {day for day in days if changed[day]["state"] == AvailabilityState.CANNOT or changed[day]["from_time"]}
    shifts = ctx.qs(Assignment).filter(employee=profile, shift__version__in=versions, shift__date__in=fewer)
    busy = sorted(set(shifts.values_list("shift__date", flat=True)))
    if busy:
        result.note(
            f"{name} ma już w grafiku zmiany w te dni: {days_words(busy)}. Grafik sam się nie zmieni: popraw go "
            "w zakładce „Grafik”."
        )
    else:
        result.note("Grafik na część tych dni jest już ułożony i sam się nie zmieni.")


def _complete(
    ctx: TenantContext,
    location: Location,
    profile: EmployeeProfile,
    name: str,
    changed: set[date],
    periods: list[SchedulePeriod | None],
    today: date,
    entry: dict[str, Any],
    result: Changes,
) -> None:
    """ "To już komplet": for the period that waits for availability on the screen or in the agreements, else the one
    with the changed days, else the nearest one."""
    waiting = list(
        ctx.qs(SchedulePeriod)
        .filter(location=location, status=SchedulePeriod.Status.COLLECTING, end__gte=today)
        .order_by("start")
    )
    near = [p.pk for p in periods if p is not None]
    waiting.sort(
        key=lambda p: (
            near.index(p.pk) if p.pk in near else len(near),
            not any(p.start <= day <= p.end for day in changed),
        )
    )
    if not waiting:
        (result.note if entry["days"] else result.refuse)(NOBODY_COLLECTS)
        return
    period = waiting[0]
    label = services._period_label(period)
    if ctx.qs(AvailabilitySubmission).filter(employee=profile, period=period).exists():
        result.already.append(f"komplet dyspozycji osoby {name} na okres {label}")
        return
    entry["complete"] = str(period.pk)
    result.lines.append(f"Oznaczę komplet dyspozycji: {name}, okres {label}. Nie dostanie już przypomnienia.")


def apply(ctx: TenantContext, location: Location, plan: dict[str, Any]) -> None:
    """Save the accepted days (inside the caller's transaction); any refusal undoes the whole plan."""

    def values(days: list[dict[str, Any]]) -> dict[date, DayValue]:
        rows = [DayIn(**day) for day in days]
        return {row.date: (row.state, availability.hours_in(row)) for row in rows}

    try:
        # Always in the same order, so two plans about the same people wait for each other.
        for entry in sorted(plan.get("availability") or [], key=lambda entry: entry["employee"]):
            period = None
            if entry.get("complete"):
                period = ctx.qs(SchedulePeriod).filter(pk=entry["complete"], location=location).first()
                if period is None:
                    raise HttpError(409, GONE)
            availability.change_person_days(
                ctx,
                location,
                UUID(entry["employee"]),
                values(entry["days"]),
                period=period,
                complete=True if period is not None else None,
                seen=values(entry["seen"]),
            )
    except HttpError as exc:
        raise HttpError(409, f"{exc.message} {services.NOTHING_SAVED} Napisz polecenie jeszcze raz.") from exc
