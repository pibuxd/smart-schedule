"""The structure a sentence becomes: one wish about one person, of a type from a closed list.

Used for an employee's text request (`TextRequest.interpretation`) and for a manager's instruction
(`ManagerInstruction.data`). Keys: type (unikaj_osoby, preferuj_osobe, typ_zmiany, stanowisko, limit_godzin,
limit_zmian, cel_godzin, wolne_dni, chce_pracowac, inne), subject_employee (id), shift_type (id; for unikaj_osoby /
preferuj_osobe it narrows the pair to that shift: "nie razem na zamknięciu"), positions (stanowisko: the ids of one
position name among the person's positions, one per location) with position_name, avoid (typ_zmiany, stanowisko: not
this one), rather (typ_zmiany, stanowisko: rather this one, the others stay fine), max_hours, max_shifts, target_hours
(cel_godzin: about this many hours, "chcę wyrobić 30 godzin"; with at_least: true at least this many, "co najmniej
30 godzin"), hours_period (day, week, period: the window of
limit_godzin, limit_zmian and cel_godzin), prefer_weekdays (cel_godzin: the hours rather on these weekdays,
0 = Monday; "najlepiej pod koniec tygodnia"), min_days, shifts_per_day, dates (ISO), weekdays (0 = Monday), cannot
(wolne_dni the person cannot work at all), from_time / to_time (wolne_dni with cannot: the hours they cannot work,
"HH:MM", either may be missing; no hours = the whole day). "Nie mogę" is always a whole day in the calendar (Piotr,
25.11.2026), so such hours are never scored: they only offer to mark the rest of those days "mogę" (`complement`).
An employee's message with several wishes keeps the others in `more` (a list of readings like this one).

Types added on 27.11.2026 (docs/plan.md section 50): pora_dnia (from_time / to_time: the hours shifts should fit in,
with avoid: the hours to keep free), dni_z_rzedu (max_in_row, optionally of shift_type / closing), wolne_z_rzedu
(free_in_row, hours_period week or period), po_zmianie (after shift_type / closing: days_after free days, or only
without next_shift_type), lokal (locations: ids of one location name, location_name, avoid, rather), wolne_weekendy
(free_weekends, of_weekends: in every so many weekends, 0 = in the period; weekdays [5] or [6]: only Saturdays or only
Sundays), stala_pora, dlugosc_zmiany (min_shift_hours), nie_sam (optionally shift_type / closing). "Not more than the
others" is no type (Piotr, 27.11.2026): the catalog's fair_closings / fair_weekends rules are the manager's, so such a
wish goes to the manager.
closing: only shifts that close the location count ("zamknięcia"). same_day (unikaj_osoby / preferuj_osobe): whole
days, not shared shifts. chce_pracowac and wolne_dni count min_days in each week with hours_period week; wolne_dni
with min_days: that many of the days off are enough ("albo 24, albo 31").

What the assistant returns is never trusted as is: names are matched against the location's own lists and
anything that cannot be checked makes the reading unusable (`clean` returns None).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import date, timedelta
from typing import Any

# Where a sentence ends: not after a short form of a day ("w czw. 7.01", "w pt. Ania") or before a small letter.
_SHORT_FORMS = ("pon", "wt", "śr", "czw", "pt", "sob", "niedz", "np", "godz", "ok", "tzw", "nr", "os")
_SENTENCE_END = re.compile(
    "".join(rf"(?<!\b{short}\.)" for short in _SHORT_FORMS) + r'(?<=[.!?…])\s+(?=[„"(–-]*\s*[^\W\d_a-ząćęłńóśźż])'
)


def sentences(text: str) -> list[str]:
    """The sentences of a model's reply, so that one of them can be left out and the others stay whole."""
    return [part for part in _SENTENCE_END.split(text.strip()) if part]


# "Poza nimi generator nie da Ci zmiany", "Sprawdzisz to w „Kiedy mogę”": they mean nothing without the sentence before.
_HANGS = re.compile(
    r"(?:poza ni(?:mi|m|ą)|[^„]*\bwtedy|dzięki temu|w ten sposób|tym samym|wystarczy|potem"
    r"|(?:sprawdzisz|zobaczysz|znajdziesz|podejrzysz|podglądasz) (?:to|je|ją|go))\b",
    re.I,
)


# A line of a list: "- Ewa Nowak: rano", "1. Otwórz „Grafik”". The screens draw such lines as a list (docs/plan.md 104).
_ITEM = re.compile(r"\s*(?:[-–—•*]|\d{1,2}[.)])\s+(?=\S)")


def is_item(line: str) -> bool:
    return _ITEM.match(line) is not None


def kept(text: str, keep: Callable[[str], object]) -> str:
    """The sentences of a model's reply that `keep` lets through, asked in their order. Lines stay lines, so a list
    stays a list; the items go together with the line that announced them ("Proponuję wpisać:"), and that line goes
    when none of its items is left."""
    lines: list[str] = []
    announced: int | None = None  # where in `lines` the announcement of the list is, when it was kept
    goes = emptied = False  # the announcement was cut out; the list had items and none of them is left so far

    def close() -> None:
        if announced is not None and emptied:
            lines[announced:] = filter(None, [" ".join(sentences(lines[announced])[:-1])])

    for line in text.strip().split("\n"):
        item = _ITEM.match(line)
        if not line.strip():
            lines.append("")
        elif item:
            if said := "" if goes else " ".join(filter(keep, sentences(line[item.end() :]))):
                lines.append(f"{item.group()}{said}")
                announced = None  # it has something to announce
            emptied = emptied or not said
        else:
            close()
            if said := " ".join(filter(keep, sentences(line))):
                lines.append(said)
            stays = said.endswith(":")
            goes, emptied = line.rstrip().endswith(":") and not stays, False
            announced = len(lines) - 1 if stays else None
    close()
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def joined(*parts: str | None) -> str:
    """The parts of a reply one after another, a list always on lines of its own: a sentence of the app put after the
    last item would read as a part of it."""
    text = ""
    for part in filter(None, parts):
        listed = _ITEM.match(text.rsplit("\n", 1)[-1]) or _ITEM.match(part)
        text = f"{text}{chr(10) if listed else ' '}{part}" if text else part
    return text


def without(text: str, drop: Callable[[str], object]) -> str:
    """The sentences of a model's reply without those to `drop` and those that only went on about them."""
    after_dropped = False

    def keep(part: str) -> bool:
        nonlocal after_dropped
        after_dropped = bool(drop(part) or (after_dropped and _HANGS.match(part)))
        return not after_dropped

    return kept(text, keep)


TYPES = (
    "unikaj_osoby",
    "preferuj_osobe",
    "typ_zmiany",
    "stanowisko",
    "limit_godzin",
    "limit_zmian",
    "cel_godzin",
    "wolne_dni",
    "chce_pracowac",
    "pora_dnia",
    "dni_z_rzedu",
    "wolne_z_rzedu",
    "po_zmianie",
    "lokal",
    "wolne_weekendy",
    "stala_pora",
    "dlugosc_zmiany",
    "nie_sam",
    "inne",
)
# The types counted per day, week or period (`hours_period`).
WINDOWED = ("limit_godzin", "limit_zmian", "cel_godzin")
# The types counted per week or in the whole period (min_days, a run of days off).
WEEKLY = ("chce_pracowac", "wolne_dni", "wolne_z_rzedu")
# Most hours a target can name in one window (a day, a week, the longest period).
TARGET_MOST = {"day": 24, "week": 7 * 24, "period": 744}
# Types where a shift name may narrow the wish (for typ_zmiany it is the wish itself).
SHIFT_TYPED = (
    "typ_zmiany",
    "chce_pracowac",
    "unikaj_osoby",
    "preferuj_osobe",
    "limit_zmian",
    "dni_z_rzedu",
    "po_zmianie",
    "nie_sam",
)
# Types where only the shifts that close the location may count ("zamknięcia", `closing`).
CLOSING = (
    "unikaj_osoby",
    "preferuj_osobe",
    "limit_zmian",
    "dni_z_rzedu",
    "po_zmianie",
    "nie_sam",
)
# What `count` means in each type, and its bounds.
COUNTED = {"dni_z_rzedu": (1, 13), "wolne_z_rzedu": (1, 6), "po_zmianie": (1, 3), "wolne_weekendy": (1, 5)}
LEVELS = ("bardzo_wazne", "wazne", "mile_widziane")

_WEEKDAYS = ("w poniedziałki", "we wtorki", "w środy", "w czwartki", "w piątki", "w soboty", "w niedziele")
_WEEKDAY_OF = ("poniedziałku", "wtorku", "środy", "czwartku", "piątku", "soboty", "niedzieli")
HOURS_PERIODS = ("day", "week", "period")


def labels(people: Iterable[tuple[str, str, str]]) -> dict[str, str]:
    """(id, first name, last name) -> label -> id. Full names (Piotr, 28.11.2026: with only an initial the model could
    not tell "Anna K." from "Anna K. (2)" in a big location), the first name alone for someone without a surname, and
    a number only when two people have the same whole name."""
    people = [(pid, first.strip() or "Bez imienia", last.strip()) for pid, first, last in people]
    result: dict[str, str] = {}
    taken: set[str] = set()
    for pid, first, last in sorted(people, key=lambda p: (p[1].casefold(), p[2].casefold(), p[0])):
        label = f"{first} {last}" if last else first
        base, number = label, 2
        while label.casefold() in taken:
            label = f"{base} ({number})"
            number += 1
        taken.add(label.casefold())
        result[label] = pid
    return result


def _name_words(name: str) -> list[str]:
    return [word for word in re.split(r"[\s.\-]+", re.sub(r"\(\d+\)", " ", name).casefold()) if word]


def candidates(name: str | None, people: Mapping[str, str]) -> list[str]:
    """Labels of everyone a name may mean: each word written is a word of the label, or the first letter of one
    ("Anna", "Kowalska", "Anna K.", "Kowalska Anna")."""
    words = _name_words(name or "")
    if not words:
        return []
    found = []
    for label in people:
        parts = _name_words(label)
        if all(any(part == word or (len(word) == 1 and part.startswith(word)) for part in parts) for word in words):
            found.append(label)
    return found


def find_person(name: str | None, people: Mapping[str, str]) -> str | None:
    """The id of the person a name means: the label itself, else the only person it may mean; None for nobody or
    for several people (then the app asks which one)."""
    if not name:
        return None
    exact = _lookup(name, people)
    if exact is not None:
        return exact
    found = {people[label] for label in candidates(name, people)}
    return found.pop() if len(found) == 1 else None


def _lookup(name: str | None, by_label: Mapping[str, str]) -> str | None:
    if not name:
        return None
    wanted = name.strip().casefold()
    for label, value in by_label.items():
        if label.casefold() == wanted:
            return value
    return None


def hour_scope(scope: str | None, text: str, max_hours: float | None) -> str:
    """Recognise an explicit per-day or per-week limit if the model dropped its unit on a single request."""
    amount = r"\b(\d+(?:[,.]\d+)?)\s*(?:godzin(?:y|ę)?|godz\.?|h)\b"
    if scope in (None, "period") and len(re.findall(amount, text, re.I)) == 1:
        for unit, words in (
            ("week", r"(?:w każdym tygodniu|na każdy tydzień|tygodniowo|na tydzień|w tygodniu)"),
            ("day", r"(?:dziennie|na dzień|każdego dnia|w ciągu dnia|na zmianę)"),
        ):
            match = re.search(rf"{amount}\s+{words}(?!\w)", text, re.I)
            if match and float(match[1].replace(",", ".")) == max_hours:
                return unit
    return scope or "period"


def saved_reading(data: dict | None, text: str) -> dict:
    """Older readings had no unit. Recover it only from an explicit weekly quantity in the original text."""
    data = data or {}
    if data.get("type") == "limit_godzin" and "hours_period" not in data:
        return {**data, "hours_period": hour_scope(None, text, data.get("max_hours"))}
    return data


def legacy_hours_notice(data: dict | None, text: str) -> str:
    if data and "hours_period" not in data and saved_reading(data, text).get("hours_period") == "week":
        return " Od aktualizacji generator liczy ten zapisany limit osobno w każdym tygodniu."
    return ""


_WRITTEN_WEEKDAYS = (
    r"pon(?:iedzia[łl]\w*|\b)",
    r"wt(?:or(?:ek|k\w+)|\b)",
    r"[śs]r(?:[oó]d(?:a|y|ę|e|zie|ach|om)?\b|\b)",
    r"czw(?:art(?:ek|k\w+)|\b)",
    r"(?:pi[ąa]t(?:ek|k\w+)|pt\b)",
    r"sob(?:ot\w*|[óo]t\b|\b)",
    r"(?:niedziel\w*|niedz\b|nd\b)",
)


def _written_weekdays(text: str) -> set[int]:
    return {n for n, word in enumerate(_WRITTEN_WEEKDAYS, start=1) if re.search(rf"(?<!\w){word}", text, re.I)}


def weekdays_as_written(items: Sequence[Any], text: str, answer: str) -> bool:
    """Whether the model read other weekdays than the person wrote: once "wolne środy" came back as Thursdays while
    its answer said "środy" (live test of 24.12.2026). One such weekday is put right here; True: the caller should
    ask. An answer that names the day read means it was meant ("po nocce w środę wolne": Thursdays). `items`:
    preferences or instructions with `weekdays` 1–7."""
    named, said = _written_weekdays(text), _written_weekdays(answer)
    read = {day for item in items for day in item.weekdays}
    others = re.search(r"\b(?:tylko|wyłącznie|jedynie|oprócz|prócz|poza)\b", text, re.I)  # "mogę tylko w środy"
    if not named or not read or read & (named | said) or others:
        return False
    if len(named) == 1 and len(read) == 1 and said == named:
        for item in items:
            item.weekdays = sorted(named) if item.weekdays else []
        return False
    return True


_RANGE = re.compile(
    r"(?<![\d:.])(\d{1,2})(?:\.\d{1,2}|\s+[^\W\d]{3,})?\s*(?:[-–—]|\bdo\b|\ba\b)\s*(\d{1,2})(?![\d:]|\s*(?:godz|h\b))",
    re.I,
)
MAX_RANGE_DAYS = 366


def day_range(first: date, last: date) -> list[str]:
    """Every day between two days (in either order) as ISO dates; nothing for a range longer than a year."""
    first, last = min(first, last), max(first, last)
    days = (last - first).days
    return [(first + timedelta(days=n)).isoformat() for n in range(days + 1)] if days < MAX_RANGE_DAYS else []


def with_ranges(dates: Any) -> Any:
    """The answer's days with each range the model wrote ("2027-04-01..2027-04-14") as its days, each day once."""
    if not isinstance(dates, list):
        return dates
    result: list[Any] = []
    for item in dates:
        ends = [_parse_date(end.strip()) for end in item.split("..")] if isinstance(item, str) and ".." in item else []
        whole = day_range(*ends) if len(ends) == 2 and None not in ends else []
        result += whole or [item]
    return list(dict.fromkeys(result))


def range_as_written(dates: Sequence[str], text: str) -> list[str]:
    """The days of a wish when the model kept only the ends of a range: "od 1 do 14 kwietnia" came back as 1.04 and
    14.04 (2 of 9 times, 27.12.2026). Days the person lists ("1 i 14 kwietnia") stay as they are."""
    days = sorted(d for d in map(_parse_date, dates) if d is not None)
    if len(days) != 2 or len(dates) != 2 or (days[1] - days[0]).days < 2:
        return list(dates)
    first, last = days
    if re.search(rf"(?<!\d){first.day}(?:\.\d+|\s+[^\W\d]+)?\s*(?:,|\bi\b|\boraz\b)\s*{last.day}(?!\d)", text, re.I):
        return list(dates)
    written = {(int(a), int(b)) for a, b in _RANGE.findall(text)}
    return (day_range(first, last) if (first.day, last.day) in written else []) or list(dates)


def weekdays_in_ranges(
    dates: Sequence[str], weekdays: Sequence[int], span: tuple[date, date] | None
) -> tuple[list[str], list[int]]:
    """The days of a wish whose weekdays stand next to a long range: "Anna w lutym bez niedziel" came back as Sundays
    and every day of February, and the plan read "wolne w niedziele i 1.02–28.02" (try-out of 1.01.2027). Dates and
    weekdays add up, so a range that already holds every such weekday of `span` (the period, when known), or that is
    whole calendar months, makes the weekdays say nothing: they were meant to narrow it. Such a range becomes its days
    of those weekdays; when that is every such day of the period, the weekdays alone say it. Shorter ranges stay
    ("w niedziele i od 8 do 14 lutego"). `weekdays`: 1 = Monday … 7 = Sunday."""
    week = {w - 1 for w in weekdays if isinstance(w, int) and 1 <= w <= 7}
    days = sorted({d for d in map(_parse_date, dates) if d is not None})
    if not week or len(days) < 7 or len(days) != len(set(dates)):
        return list(dates), list(weekdays)
    runs: list[list[date]] = []
    for day in days:
        if runs and day == runs[-1][-1] + timedelta(days=1):
            runs[-1].append(day)
        else:
            runs.append([day])
    in_span: set[date] = set()
    if span is not None:
        in_span = {day for day in map(_parse_date, day_range(*span)) if day is not None and day.weekday() in week}

    def narrows(run: list[date]) -> bool:
        months = run[0].day == 1 and (run[-1] + timedelta(days=1)).day == 1
        return len(run) >= 7 and (months or (bool(in_span) and in_span <= set(run)))

    narrowed = {day for run in runs if narrows(run) for day in run if day.weekday() in week}
    rest = [day for run in runs if not narrows(run) for day in run]
    if len(rest) == len(days):
        return list(dates), list(weekdays)
    if in_span and narrowed >= in_span:
        return [day.isoformat() for day in rest], list(weekdays)
    return [day.isoformat() for day in sorted({*narrowed, *rest})], []


def clean(
    *,
    type: str,
    person: str | None = None,
    shift_type: str | None = None,
    avoid: bool = False,
    max_hours: float | None = None,
    max_shifts: int | None = None,
    target_hours: float | None = None,
    at_least: bool = False,
    prefer_weekdays: Iterable[int] = (),
    hours_period: str = "period",
    dates: Iterable[str] = (),
    weekdays: Iterable[int] = (),
    min_days: int | None = None,
    shifts_per_day: int | None = None,
    position: str | None = None,
    avoid_position: bool = False,
    rather: bool = False,
    from_time: str | None = None,
    to_time: str | None = None,
    count: int = 0,
    out_of: int = 0,
    next_shift_type: str | None = None,
    location: str | None = None,
    same_day: bool = False,
    closing: bool = False,
    shift_hours: float = 0,
    people: Mapping[str, str],
    shift_types: Mapping[str, str],
    positions: Mapping[str, list[str]] | None = None,
    locations: Mapping[str, list[str]] | None = None,
) -> dict[str, Any] | None:
    """The checked reading, or None when it is not something the generator can use.

    `people` and `shift_types` map the labels sent to the assistant back to ids, `positions` the names of the
    person's positions to their ids, `locations` the names of the person's locations to their ids. `weekdays` come
    as 1 = Monday … 7 = Sunday (as people count them) and are stored as 0–6, like `prefer_weekdays`.
    """
    if type not in TYPES or type == "inne":
        return None
    if type == "typ_zmiany" and closing and avoid and not shift_type:
        type, avoid, max_shifts, hours_period = "limit_zmian", False, 0, "period"  # "nie chcę zamykać", any closing
    no_days = not (list(dates) or list(weekdays) or min_days or (shifts_per_day or 1) > 1)
    if type == "chce_pracowac" and shift_type and no_days and not avoid:
        # "chcę jak najwięcej nocek": the shift is the whole wish, and the others stay fine
        type, avoid, rather = "typ_zmiany", False, True
    # A field of another type filled with "nothing" (0, 1 shift a day) or with a flag that only repeats this type is
    # no reason to lose the whole message.
    if type != "limit_godzin":
        max_hours = max_hours or None
    if type != "limit_zmian":
        max_shifts = max_shifts or None
    if type != "cel_godzin":
        target_hours = target_hours or None
        at_least = at_least and type in ("limit_godzin", "limit_zmian")  # "at least" and "at most": a contradiction
    min_days = min_days if min_days and (type in ("chce_pracowac", "wolne_dni") or min_days > 1) else None
    if type != "chce_pracowac" and shifts_per_day in (0, 1):
        shifts_per_day = None
    shifts_per_day = shifts_per_day or None
    count = 0 if type not in COUNTED and count == 1 else count
    if type == "stanowisko":
        # The model may say "not this position" with the flag of another type: never save the opposite.
        avoid, avoid_position = False, avoid_position or avoid
    elif type in ("unikaj_osoby", "wolne_dni", "po_zmianie", "nie_sam", "wolne_weekendy", "wolne_z_rzedu"):
        avoid = False  # the type says it already
    rather = rather and type in ("typ_zmiany", "stanowisko", "lokal")  # every wish is soft anyway
    same_day = same_day and type in ("unikaj_osoby", "preferuj_osobe") and not (shift_type or closing)
    closing = closing and not (type in ("typ_zmiany", "chce_pracowac") and shift_type)  # the shift says more
    weekdays = list(weekdays)
    if type == "wolne_weekendy" and set(weekdays) == {6, 7}:
        weekdays = []  # "wolny weekend" is Saturday and Sunday by itself; one of them alone: "co druga niedziela"
    # Reject combinations we cannot preserve, instead of silently narrowing the user's intent.
    if (
        (person and type not in ("unikaj_osoby", "preferuj_osobe"))
        or (shift_type and type not in SHIFT_TYPED)
        or (avoid and type not in ("typ_zmiany", "pora_dnia", "lokal"))
        or ((position or avoid_position) and type != "stanowisko")
        or (max_hours is not None and type != "limit_godzin")
        or (max_shifts is not None and type != "limit_zmian")
        or ((target_hours is not None or prefer_weekdays or at_least) and type != "cel_godzin")
        or (min_days is not None and type not in ("chce_pracowac", "wolne_dni"))
        or (shifts_per_day is not None and type != "chce_pracowac")
        or ((from_time or to_time) and type not in ("wolne_dni", "pora_dnia"))
        or (count and type not in COUNTED)
        or (out_of and type != "wolne_weekendy")
        or (next_shift_type and type != "po_zmianie")
        or (location and type != "lokal")
        or (closing and type not in CLOSING)
        or (shift_hours and type != "dlugosc_zmiany")
    ):
        return None
    if type in WEEKLY:
        # Only "each week" or "the whole period" (a day window means nothing here); without min_days a week is
        # the same as the period for chce_pracowac and wolne_dni.
        if hours_period != "week" or (type != "wolne_z_rzedu" and min_days is None):
            hours_period = "period"
    elif type not in WINDOWED:
        hours_period = "period"  # the window means nothing for other types (the answer schema always fills it)
    dates, weekdays, prefer_weekdays = list(dates), list(weekdays), list(prefer_weekdays)
    if any(_parse_date(v) is None for v in dates) or any(
        not isinstance(w, int) or not 1 <= w <= 7 for w in [*weekdays, *prefer_weekdays]
    ):
        return None
    if hours_period not in HOURS_PERIODS:
        return None
    days = sorted({d for d in (_parse_date(v) for v in dates) if d is not None})
    week = sorted({int(w) - 1 for w in weekdays if isinstance(w, int) and 1 <= w <= 7})
    data: dict[str, Any] = {"type": type, "dates": [d.isoformat() for d in days], "weekdays": week}
    if type in ("unikaj_osoby", "preferuj_osobe"):
        subject = find_person(person, people)
        if subject is None:
            return None
        data["subject_employee"] = subject
        if shift_type:
            found = _lookup(shift_type, shift_types)
            if found is None:
                return None
            data["shift_type"] = found
    elif type == "typ_zmiany":
        found = _lookup(shift_type, shift_types)
        if found is None:
            return None
        data["shift_type"] = found
        data["avoid"] = bool(avoid)
        if rather and not avoid:
            data["rather"] = True  # "jak najwięcej nocek": the other shifts stay fine
    elif type == "stanowisko":
        ids = _lookup(position, positions or {})
        if not ids:
            return None
        data["positions"] = sorted(str(i) for i in ids)
        data["position_name"] = next(label for label in positions or {} if positions[label] == ids)
        data["avoid"] = bool(avoid_position)
        if rather and not avoid_position:
            data["rather"] = True  # "wolę salę": the other positions stay fine, unlike "tylko na sali"
    elif type == "limit_godzin":
        if max_hours is None or not 0 <= max_hours <= 744:
            return None
        data["max_hours"] = float(max_hours)
        data["hours_period"] = hours_period
    elif type == "limit_zmian":
        if not isinstance(max_shifts, int) or isinstance(max_shifts, bool) or not 0 <= max_shifts <= 93:
            return None
        if shift_type:
            found = _lookup(shift_type, shift_types)
            if found is None:
                return None
            data["shift_type"] = found
        data["max_shifts"] = max_shifts
        data["hours_period"] = hours_period
    elif type == "cel_godzin":
        if (
            not isinstance(target_hours, int | float)
            or isinstance(target_hours, bool)
            or not 0 < target_hours <= TARGET_MOST[hours_period]
        ):
            return None
        data["target_hours"] = float(target_hours)
        data["hours_period"] = hours_period
        if at_least:
            data["at_least"] = True  # "co najmniej 30 godzin": more hours are fine
        preferred = sorted({int(w) - 1 for w in prefer_weekdays})
        if 0 < len(preferred) < 7:  # every day of the week is no preference
            data["prefer_weekdays"] = preferred
    elif type == "wolne_dni":
        if not days and not week:
            return None
        start, end = _hours(from_time, to_time)
        if start is False or end is False or (start is not None and start == end):
            return None
        if min_days is not None:
            # "albo 24, albo 31 wolne": only whole days (the hours are for the calendar alone)
            if not isinstance(min_days, int) or isinstance(min_days, bool) or min_days < 1 or start or end:
                return None
            if days and not week and min_days >= len(days):
                min_days = None  # "all of them" said as a number
            elif hours_period == "week" and week and not days and min_days >= len(week):
                min_days = None  # in the whole period "jeden wolny piątek" is one of its Fridays, not all of them
        if min_days is not None:
            data["min_days"] = min_days
            data["hours_period"] = hours_period
        if end == "00:00":
            end = None  # "do północy"
        if start:
            data["from_time"] = start
        if end:
            data["to_time"] = end
    elif type == "chce_pracowac":
        if not days and not week:
            return None
        if shift_type:
            found = _lookup(shift_type, shift_types)
            if found is None:
                return None
            data["shift_type"] = found
        if min_days is not None and (not isinstance(min_days, int) or min_days < 1):
            return None
        if shifts_per_day is not None and (not isinstance(shifts_per_day, int) or not 1 <= shifts_per_day <= 3):
            return None
        if min_days is not None and days and not week and min_days >= len(days):
            min_days = None  # "all of them" said as a number
        data["min_days"] = min_days
        data["shifts_per_day"] = shifts_per_day or 1
        if min_days is not None:
            data["hours_period"] = hours_period
    elif type == "pora_dnia":
        start, end = _hours(from_time, to_time)
        if start is False or end is False or (start is not None and start == end):
            return None
        if end == "00:00" and start is None:
            end = None  # "do północy" with no start: the whole day (with a start, "14:00–0:00" stays)
        if not start and not end:
            return None
        data.update({"from_time": start, "to_time": end, "avoid": bool(avoid)})
    elif type in COUNTED:
        least, most = COUNTED[type]
        if type == "po_zmianie" and not count:
            count = 1  # "po nocce dzień wolny" said without a number
        if not isinstance(count, int) or isinstance(count, bool) or not least <= count <= most:
            return None
        if type == "po_zmianie":
            if not shift_type and not closing:
                return None  # after which shift?
            if next_shift_type:
                found = _lookup(next_shift_type, shift_types)
                if found is None:
                    return None
                data["next_shift_type"] = found
        if (
            type == "wolne_weekendy"
            and out_of
            and (isinstance(out_of, bool) or not 2 <= out_of <= 5 or count >= out_of)
        ):
            return None  # "co drugi weekend" = 1 of 2; at most every fifth
        key = {"dni_z_rzedu": "max_in_row", "wolne_z_rzedu": "free_in_row", "po_zmianie": "days_after"}
        data[key.get(type, "free_weekends")] = count
        if type == "wolne_weekendy":
            data["of_weekends"] = out_of or 0
        if type == "wolne_z_rzedu":
            data["hours_period"] = hours_period
    elif type == "lokal":
        ids = _lookup(location, locations or {})
        if not ids:
            return None
        data["locations"] = sorted(str(i) for i in ids)
        data["location_name"] = next(label for label in locations or {} if locations[label] == ids)
        data["avoid"] = bool(avoid)
        if rather and not avoid:
            data["rather"] = True
    elif type == "dlugosc_zmiany":
        if not isinstance(shift_hours, int | float) or isinstance(shift_hours, bool) or not 0.5 <= shift_hours <= 24:
            return None
        data["min_shift_hours"] = float(shift_hours)
    if type in ("dni_z_rzedu", "po_zmianie", "nie_sam") and shift_type:
        found = _lookup(shift_type, shift_types)
        if found is None:
            return None
        data["shift_type"] = found
    if closing:
        data["closing"] = True
    if same_day:
        data["same_day"] = True
    return data


def _clock(value: str | None) -> str | bool | None:
    """ "9:00" -> "09:00"; empty -> None; anything else -> False (not a time of day)."""
    text = (value or "").strip()
    if not text:
        return None
    match = re.fullmatch(r"(\d{1,2})[:.](\d{2})", text)
    if match and match[0] in ("24:00", "24.00"):
        return "00:00"  # midnight, as an end
    if not match or int(match[1]) > 23 or int(match[2]) > 59:
        return False
    return f"{int(match[1]):02d}:{match[2]}"


def _hours(from_time: str | None, to_time: str | None) -> tuple[str | bool | None, str | bool | None]:
    """The hours of a wish as (start, end): None = from the start / to the end of the day, False = not a time.
    "0:00–24:00" and "0:00–23:59" are the whole day: (None, "00:00")."""
    start, end = _clock(from_time), _clock(to_time)
    return None if start == "00:00" else start, "00:00" if end == "23:59" else end


def calendar_only(data: Mapping[str, Any]) -> bool:
    """wolne_dni in some hours ("we wtorki nie mogę od 9 do 11"): not a wish for the generator, only an offer to mark
    those days "mogę" outside the hours (`complement`), since "nie mogę" is always a whole day."""
    return data.get("type") == "wolne_dni" and bool(data.get("from_time") or data.get("to_time"))


def complement(data: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The windows ("HH:MM", an end "00:00" = midnight) of a day outside the hours someone cannot work: "nie mogę
    9:00–11:00" -> [("00:00", "09:00"), ("11:00", "00:00")], "od 18:00" -> [("00:00", "18:00")], "do 10:00" ->
    [("10:00", "00:00")], "22:00–6:00" (overnight) -> [("06:00", "22:00")]."""
    start, end = data.get("from_time") or None, data.get("to_time") or None
    if start and end and end < start:
        return [(end, start)]
    windows = []
    if start:
        windows.append(("00:00", start))
    if end:
        windows.append((end, "00:00"))
    return windows


DAY_MINUTES = 24 * 60
MAX_WINDOWS = 2  # the calendar keeps at most two windows a day ("lub" / "albo")


def _minutes(value: str) -> int:
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


def _clock_at(minutes: int) -> str:
    """ "HH:MM" of a point of the day; the end of the day (and past it, the next morning) as the clock shows it."""
    minutes %= DAY_MINUTES
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def windows_left(
    cannot: Iterable[tuple[str | None, str | None]],
    own: Iterable[tuple[str, str]] | None = None,
    limit: int = MAX_WINDOWS,
) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """The windows ("HH:MM", an end "00:00" = midnight, an end before the start = the next morning) of a day that
    stay to work after all the hours someone cannot work that day: (windows, the shortest ones that do not fit in
    `limit`). `cannot`: (from, to) like a reading's hours (None = from the start / to the end of the day; an end
    before the start = "22–6": both the morning and the evening). `own`: the day's windows already in the calendar,
    None = the whole day. Dropping a window only takes hours away, so what is left never gives work in those hours.

    9–11 and 14–16 -> [0:00–9:00, 11:00–14:00, 16:00–0:00], of which 11:00–14:00 does not fit in two;
    own 8:00–18:00 and 9–11 -> [8:00–9:00, 11:00–18:00]."""
    blocked = []
    for start, end in cannot:
        a, b = _minutes(start) if start else 0, _minutes(end) if end else DAY_MINUTES
        blocked.extend([(0, b), (a, DAY_MINUTES)] if b < a else [(a, b)])
    spans = []
    for start, end in [("00:00", "00:00")] if own is None else own:
        a, b = _minutes(start), _minutes(end)
        spans.append((a, b + DAY_MINUTES if b <= a else b))
    for a, b in sorted(blocked):
        cut = []
        for x, y in spans:
            if b <= x or y <= a:
                cut.append((x, y))
                continue
            if x < a:
                cut.append((x, a))
            if b < y:
                cut.append((b, y))
        spans = cut
    # A piece that starts after midnight is the next morning: not a window of this day (dropping it is safe).
    spans = sorted(span for span in spans if span[0] < span[1] and span[0] < DAY_MINUTES)
    longest = set(sorted(spans, key=lambda span: span[0] - span[1])[:limit])
    words = [(_clock_at(x), _clock_at(y)) for x, y in spans]
    return (
        [w for w, span in zip(words, spans, strict=True) if span in longest],
        [w for w, span in zip(words, spans, strict=True) if span not in longest],
    )


def can_words(windows: list[tuple[str, str]]) -> str:
    """ "do 9:00 i od 11:00", "do 18:00", "od 10:00", "6:00–22:00"."""

    def short(value: str) -> str:
        return value[1:] if value.startswith("0") else value

    parts = []
    for start, end in windows:
        if start == "00:00":
            parts.append(f"do {short(end)}")
        elif end == "00:00":
            parts.append(f"od {short(start)}")
        else:
            parts.append(f"{short(start)}–{short(end)}")
    return " i ".join(parts)


def hours_words(data: Mapping[str, Any]) -> str:
    """ "9:00–11:00", "od 10:00", "do 11:00"; "" for a whole day."""
    start, end = data.get("from_time"), data.get("to_time")

    def short(value: str) -> str:
        return value[1:] if value.startswith("0") else value

    if start and end:
        return f"{short(start)}–{short(end)}"
    if start:
        return f"od {short(start)}"
    return f"do {short(end)}" if end else ""


def _parse_date(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def dates_in(data: Mapping[str, Any], start: date, end: date) -> set[date]:
    """Days of [start, end] the reading is about: its dates plus every day of its weekdays."""
    days = {d for d in (_parse_date(v) for v in data.get("dates") or []) if d is not None and start <= d <= end}
    week = {w for w in data.get("weekdays") or [] if isinstance(w, int)}
    day = start
    while week and day <= end:
        if day.weekday() in week:
            days.add(day)
        day += timedelta(days=1)
    return days


def has_days(data: Mapping[str, Any]) -> bool:
    return bool(data.get("dates") or data.get("weekdays"))


def weeks_with_own_number(parts: list[Mapping[str, Any]], start: date, end: date) -> list[date]:
    """The days of whole weeks (cut by the period) where a weekly limit or target of the same message has another
    number ("najwyżej 3 zmiany w tygodniu, ale w ostatnim nawet 6"). Only for words: what counts there is decided by
    `engine.problem.with_exceptions`."""

    def counted(part: Mapping[str, Any]) -> tuple:
        return part.get("type"), part.get("shift_type"), bool(part.get("closing"))

    general = {
        counted(part)
        for part in parts
        if part.get("type") in WINDOWED and part.get("hours_period") == "week" and not has_days(part)
    }
    result: set[date] = set()
    for part in parts:
        if counted(part) not in general or not part.get("dates") or part.get("hours_period") == "day":
            continue
        named = dates_in(part, start, end)
        for day in named:
            week = {day + timedelta(days=n - day.weekday()) for n in range(7)}
            result |= week & named if {d for d in week if start <= d <= end} <= named else set()
    return sorted(result)


def is_over(data: Mapping[str, Any], today: date) -> bool:
    """True when the reading names only dates that have passed (nothing left to keep)."""
    if data.get("weekdays"):
        return False
    days = [d for d in (_parse_date(v) for v in data.get("dates") or []) if d is not None]
    return bool(days) and max(days) < today


def _weekday_words(week: list[int]) -> str:
    week = sorted({w for w in week if isinstance(w, int) and 0 <= w <= 6})
    if week == [5, 6]:
        return "w weekendy"
    parts, run = [], []
    for w in [*week, None]:
        if w is not None and run and w == run[-1] + 1:
            run.append(w)
            continue
        if len(run) >= 3:
            parts.append(f"od {_WEEKDAY_OF[run[0]]} do {_WEEKDAY_OF[run[-1]]}")
        else:
            parts += [_WEEKDAYS[d] for d in run]
        run = [w] if w is not None else []
    return " i ".join(parts)


def _date_words(days: list[date]) -> str:
    """14.12–18.12, 24.12: runs of three or more days in a row as a range, at most six groups."""
    groups: list[list[date]] = []
    for d in sorted(set(days)):
        if groups and d == groups[-1][-1] + timedelta(days=1):
            groups[-1].append(d)
        else:
            groups.append([d])

    def short(d: date) -> str:
        return f"{d.day}.{d.month:02d}"

    words = []
    for group in groups[:6]:
        if len(group) >= 3:
            words.append(f"{short(group[0])}–{short(group[-1])}")
        else:
            words += [short(d) for d in group]
    return ", ".join(words) + (" i inne dni" if len(groups) > 6 else "")


def _when(data: Mapping[str, Any]) -> str:
    parts = []
    week = _weekday_words(data.get("weekdays") or [])
    if week:
        parts.append(week)
    days = [d for d in (_parse_date(v) for v in data.get("dates") or []) if d is not None]
    if days:
        parts.append(_date_words(days))
    return " " + " i ".join(parts) if parts else ""


def _one_week(data: Mapping[str, Any]) -> bool:
    """Concrete days, all in one Monday–Sunday week ("w pierwszym tygodniu lutego")."""
    days = [d for d in (_parse_date(v) for v in data.get("dates") or []) if d is not None]
    return bool(days) and not data.get("weekdays") and len({d - timedelta(days=d.weekday()) for d in days}) == 1


def _plural(count: int, one: str, few: str, many: str) -> str:
    """Polish plural: 1 zmiana, 3 zmiany, 5 zmian."""
    if count == 1:
        return f"1 {one}"
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return f"{count} {few}"
    return f"{count} {many}"


def _shift_count(count: int) -> str:
    """3 zmiany, 5 zmian, 1 zmiana (Polish plural)."""
    return _plural(count, "zmiana", "zmiany", "zmian")


def _day_count(count: int) -> str:
    return "1 dzień" if count == 1 else f"{count} dni"


def _shifts_of(data: Mapping[str, Any], shift_types: Mapping[str, str], count: int) -> str:
    """ "3 zmiany „Nocna”", "2 zamknięcia", "4 dni pracy": what a count of the reading is about."""
    if data.get("closing"):
        return _plural(count, "zamknięcie", "zamknięcia", "zamknięć")
    if data.get("shift_type"):
        return f"{_shift_count(count)} „{shift_types.get(str(data['shift_type']), '?')}”"
    return f"{_day_count(count)} pracy"


def _shift_name(data: Mapping[str, Any], shift_types: Mapping[str, str], on: bool = True) -> str:
    """ "na zamknięciu" / "na zmianie „Nocna”" (on), "zamknięciu" / "zmianie „Nocna”"; "" with neither."""
    if data.get("closing"):
        return "na zamknięciu" if on else "zamknięciu"
    if data.get("shift_type"):
        name = f"zmianie „{shift_types.get(str(data['shift_type']), '?')}”"
        return f"na {name}" if on else name
    return ""


_ORDINAL = {2: "drugi", 3: "trzeci", 4: "czwarty", 5: "piąty"}
_ORDINAL_F = {2: "druga", 3: "trzecia", 4: "czwarta", 5: "piąta"}
# one, few, many
_WEEKEND_DAY = {5: ("sobota", "soboty", "sobót"), 6: ("niedziela", "niedziele", "niedziel")}


def _window(data: Mapping[str, Any], when: str) -> str:
    """The window of a limit or a target with its days: " w każdym tygodniu", " dziennie w soboty", " w okresie
    grafiku"; a number for the whole period on some weekdays says so (it is not "each Saturday")."""
    if data.get("hours_period") == "week":
        return (" w tygodniu" if _one_week(data) else " w każdym tygodniu") + when
    if data.get("hours_period") == "day":
        return f" dziennie{when}"
    if data.get("weekdays"):
        return f"{when} (łącznie w okresie grafiku)"
    return when or " w okresie grafiku"


def _period_word(data: Mapping[str, Any], when: str) -> str:
    if data.get("hours_period") == "week":
        return " w tygodniu" if _one_week(data) else " w każdym tygodniu"
    return "" if when else " w okresie grafiku"


def describe(data: Mapping[str, Any], who: str, people: Mapping[str, str], shift_types: Mapping[str, str]) -> str:
    """One plain Polish sentence for the manager. `people` and `shift_types` map ids to names here."""
    when = _when(data)
    match data.get("type"):
        case "unikaj_osoby":
            other = people.get(str(data.get("subject_employee")), "ktoś")
            if data.get("same_day"):
                return f"{who} i {other}: nie w te same dni{when}"
            if data.get("shift_type") or data.get("closing"):
                return f"{who} i {other}: nie razem {_shift_name(data, shift_types)}{when}"
            return f"{who} i {other}: osobno, nie na tej samej zmianie{when}"
        case "preferuj_osobe":
            other = people.get(str(data.get("subject_employee")), "ktoś")
            if data.get("same_day"):
                return f"{who} i {other}: te same dni pracy i te same dni wolne{when}"
            if data.get("shift_type") or data.get("closing"):
                return f"{who} i {other}: razem {_shift_name(data, shift_types)}{when}"
            return f"{who} i {other}: razem na zmianie{when}"
        case "typ_zmiany":
            name = shift_types.get(str(data.get("shift_type")), "?")
            if data.get("rather"):
                return f"{who}: chętniej zmiana „{name}”{when} (inne też mogą być)"
            return f"{who}: bez zmiany „{name}”{when}" if data.get("avoid") else f"{who}: tylko zmiana „{name}”{when}"
        case "stanowisko":
            name = data.get("position_name") or "?"
            if data.get("avoid"):
                return f"{who}: bez stanowiska „{name}”{when}"
            if data.get("rather"):
                return f"{who}: chętniej stanowisko „{name}”{when} (inne też mogą być)"
            return f"{who}: tylko stanowisko „{name}”{when}"
        case "limit_godzin":
            hours = data.get("max_hours") or 0
            shown = int(hours) if float(hours).is_integer() else hours
            return f"{who}: najwyżej {shown} godz.{_window(data, when)}"
        case "limit_zmian":
            count = int(data.get("max_shifts") or 0)
            name = f" „{shift_types.get(str(data['shift_type']), '?')}”" if data.get("shift_type") else ""
            limit = f"żadnej zmiany{name}" if count == 0 else f"najwyżej {_shift_count(count)}{name}"
            if data.get("closing"):
                closings = _plural(count, "zamknięcie", "zamknięcia", "zamknięć")
                limit = f"żadnego zamknięcia{name}" if count == 0 else f"najwyżej {closings}{name}"
            if count == 0:
                return f"{who}: {limit}{when}"
            return f"{who}: {limit}{_window(data, when)}"
        case "cel_godzin":
            hours = data.get("target_hours") or 0
            shown = int(hours) if float(hours).is_integer() else hours
            rather = _weekday_words(data.get("prefer_weekdays") or [])
            how = "co najmniej" if data.get("at_least") else "około"
            return f"{who}: {how} {shown} godz.{_window(data, when)}" + (f", najlepiej {rather}" if rather else "")
        case "wolne_dni":
            whole_days = not (calendar_only(data) or data.get("cannot") or data.get("min_days"))
            if whole_days and sorted(data.get("weekdays") or []) == [0, 1, 2, 3, 4] and not data.get("dates"):
                return f"{who}: tylko weekendy (wolne od poniedziałku do piątku)"
            if calendar_only(data):
                # "Borys: we wtorki „Mogę” tylko do 9:00 i od 11:00 (nie może 9:00–11:00)"
                hours = hours_words(data)
                return f"{who}:{when} „Mogę” tylko {can_words(complement(data))} (nie może {hours})"
            if data.get("cannot"):
                return f"{who}: wolne{when} („nie mogę”)"
            need = data.get("min_days")
            if need:
                which = "jeden z tych dni" if need == 1 else f"{need} z tych dni"
                week = " w każdym tygodniu" if data.get("hours_period") == "week" else ""
                return f"{who}: wolne{when} ({which}{week})"
            return f"{who}: wolne{when}"
        case "chce_pracowac":
            shifts = data.get("shifts_per_day") or 1
            what = {1: "praca", 2: "dwie zmiany jednego dnia", 3: "trzy zmiany jednego dnia"}.get(shifts, "praca")
            if data.get("shift_type"):
                what += f" na zmianie „{shift_types.get(str(data['shift_type']), '?')}”"
            need = data.get("min_days")
            if need:
                which = "jeden z tych dni" if need == 1 else f"{need} z tych dni"
                week = " w każdym tygodniu" if data.get("hours_period") == "week" else ""
                return f"{who}: {what}{when} ({which}{week})"
            return f"{who}: {what}{when}"
        case "pora_dnia":
            start, end = data.get("from_time"), data.get("to_time")
            hours = hours_words(data)
            if data.get("avoid"):
                if start and not end:
                    hours = f"po {hours.removeprefix('od ')}"
                elif end and not start:
                    hours = f"przed {hours.removeprefix('do ')}"
                else:
                    hours = f"w godzinach {hours}"
                return f"{who}: najlepiej bez pracy {hours}{when}"
            return f"{who}: zmiany najlepiej {hours if not (start and end) else f'w godzinach {hours}'}{when}"
        case "dni_z_rzedu":
            return f"{who}: najwyżej {_shifts_of(data, shift_types, int(data.get('max_in_row') or 0))} z rzędu{when}"
        case "wolne_z_rzedu":
            days = _day_count(int(data.get("free_in_row") or 0))
            return f"{who}: co najmniej {days} wolnego z rzędu{_period_word(data, when)}{when}"
        case "po_zmianie":
            after = _shift_name(data, shift_types, on=False) or "zmianie"
            count = int(data.get("days_after") or 1)
            if data.get("next_shift_type"):
                then = "następnego dnia" if count == 1 else f"przez {count} dni"
                name = shift_types.get(str(data["next_shift_type"]), "?")
                return f"{who}: po {after} bez zmiany „{name}” {then}{when}"
            free = "dzień wolny" if count == 1 else f"{count} dni wolnego"
            return f"{who}: po {after} {free}{when}"
        case "lokal":
            name = data.get("location_name") or "?"
            if data.get("avoid"):
                return f"{who}: bez lokalu „{name}”{when}"
            if data.get("rather"):
                return f"{who}: chętniej lokal „{name}”{when} (inne też mogą być)"
            return f"{who}: tylko lokal „{name}”{when}"
        case "wolne_weekendy":
            count, size = int(data.get("free_weekends") or 1), int(data.get("of_weekends") or 0)
            if data.get("weekdays") in ([5], [6]):  # "co druga niedziela": the other day of the weekend is fine
                one, few, many = _WEEKEND_DAY[data["weekdays"][0]]
                if size and count == 1:
                    return f"{who}: wolna co {_ORDINAL_F.get(size, size)} {one}"
                if size:
                    return f"{who}: {count} z każdych {size} kolejnych {many} wolne"
                words = {"one": f"wolna {one}", "few": f"wolne {few}", "many": f"wolnych {many}"}
                return f"{who}: co najmniej {_plural(count, **words)} w okresie grafiku"
            if size and count == 1:
                return f"{who}: wolny co {_ORDINAL.get(size, size)} weekend{when}"
            if size:
                return f"{who}: {count} z każdych {size} kolejnych weekendów wolne{when}"
            weekends = _plural(count, "wolny weekend", "wolne weekendy", "wolnych weekendów")
            return f"{who}: co najmniej {weekends}{when or ' w okresie grafiku'}"
        case "stala_pora":
            return f"{who}: cały tydzień ta sama pora zmian{when}"
        case "dlugosc_zmiany":
            hours = data.get("min_shift_hours") or 0
            shown = int(hours) if float(hours).is_integer() else hours
            return f"{who}: zmiany nie krótsze niż {shown} godz.{when}"
        case "nie_sam":
            return f"{who}: nie w pojedynkę {_shift_name(data, shift_types) or 'na zmianie'}{when}"
        case _:
            return f"{who}: do Twojej oceny"
