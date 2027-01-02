"""How the manager's chat draws a checked plan (docs/plan.md 105): each change starts with the person or the thing it is
about, and what only says how the plan will be saved stands apart from the warnings.

The plan itself keeps whole sentences (`plan["lines"]`, `plan["notes"]`): the model reads those in the chat's history
and a phone with an older app shows them. Every sentence here was written by the app, never by the model."""

import re
from typing import NamedTuple

from apps.assistant import (
    calendars,
    claims,
    collecting,
    companywide,
    first_schedule,
    leaves,
    location_days,
    positions,
    reminders,
    removals,
    services,
    shifts,
)


class Change(NamedTuple):
    """ "Tomasz Wójcik", "pon. 08.02–pt. 12.02: „nie mogę”.", "Teraz: „chętnie”"; no title when the line has none."""

    title: str
    text: str
    before: str


class Notes(NamedTuple):
    already: list[str]
    warnings: list[str]
    info: list[str]


# The start of a line about one person -> what stands after the person's name instead of it. "Nowe polecenie" has the
# person in the sentence that follows.
LEADS = {
    "Zmienię dyspozycje: ": "",
    "Oznaczę komplet dyspozycji: ": "komplet dyspozycji, ",
    "Wpiszę do grafiku: ": "wpiszę na ",
    "Zdejmę ze zmiany bez zastępstwa: ": "zdejmę ze zmiany ",
    "Dodam zmianę poza stałą obsadą: ": "dodam zmianę poza stałą obsadą, ",
    "Zmienię godziny: ": "",
    "Przywrócę poprzednie godziny: ": "przywrócę poprzednie godziny, ",
    "Zatwierdzę zgłoszenie: ": "zatwierdzę zgłoszenie, ",
    "Odrzucę zgłoszenie: ": "odrzucę zgłoszenie, ",
    "Zatwierdzę oddaną zmianę: ": "zatwierdzę oddaną zmianę, ",
    "Odmówię: ": "odmówię, ",
    "Zatwierdzę urlop: ": "zatwierdzę urlop, ",
    "Odrzucę wniosek o urlop: ": "odrzucę wniosek o urlop, ",
    "Cofnę zgodę na urlop: ": "cofnę zgodę na urlop, ",
    "Zaproszę: ": "zaproszenie, ",
}
NEW_INSTRUCTION = "Nowe polecenie: "
STAFFING = "Obsada: "
IN_SPITE_OF = "Zapiszę to mimo przeszkód: "

_RULE = re.compile(r"Zasada „(.+?)”: (.+)", re.S)
_SWAP = re.compile(r"Zamienię: (.+?) dostanie zmianę (.+), a (.+?) zmianę (.+)", re.S)
_LABEL = re.compile(r"(.{1,90}?): (\S.*)", re.S)
_WAS = re.compile(r"(.+?) Było: (.+)\.", re.S)
_NOW = re.compile(r"(.+) \(teraz ([^()]+)\)\.", re.S)

# What only says how the plan is saved, who hears about it and how the app works. Anything else is a warning: something
# was left out, will not work or has a cost, so a new note is one until it is put here.
INFORMATION = tuple(
    text.split("{")[0]
    for text in (
        services.HOURS_NOTE,
        services.INVITES_NOTE,
        services.CONFIRM_NOTE,
        services.RULES_GO_TO_AGREEMENTS,
        services.PREFERENCES_NOTE,
        services.COUNTS_IN,
        services.ORDER_NOTE,
        services.KEPT_WHEN_ARRANGED,
        services.BACK_TO_THE_DRAFT,
        calendars.SAVED_NOTE,
        claims.SAVED_NOTE,
        collecting.SENT_NOTE,
        companywide.SAVED_NOTE,
        companywide.ONLY_YOURS,
        companywide.ONLY_PREVIEWED,
        first_schedule.LOCKS_NOTE,
        leaves.SAVED_NOTE,
        location_days.SAVED_NOTE,
        location_days.MAIN_ONLY,
        positions.NEW_NOTE,
        positions.RENAME_NOTE,
        reminders.SENT_NOTE,
        removals.CAN_UNDO,
        removals.RESTORE_NOTE,
        *shifts.NOTES.values(),
    )
)
# What was asked for and is so already: a part of the answer.
ALREADY = (services.ALREADY_SET.split("{")[0], services.NOT_REMINDED.split("{")[0])


def changes(lines: list[str], saved: bool) -> tuple[list[Change], list[str]]:
    """The plan's lines as the chat lists them, and what they will be saved in spite of: a warning, not a change.
    `saved`: the plan is accepted, so what there was is no longer what there is."""
    found, problems = [], []
    for line in lines:
        line, _, obstacles = line.partition(IN_SPITE_OF)
        if line:
            found.append(_change(line.strip(), saved))
        if obstacles:
            words = "Zapisane mimo przeszkód: " if saved else IN_SPITE_OF
            who = f"{found[-1].title}. " if line and found[-1].title else ""
            problems.append(f"{who}{words}{obstacles}")
    return found, problems


def sorted_notes(notes: list[str]) -> Notes:
    found = Notes([], [], [])
    for note in notes:
        kind = found.already if note.startswith(ALREADY) else found.info if note.startswith(INFORMATION) else None
        (found.warnings if kind is None else kind).append(note)
    return found


def _change(line: str, saved: bool) -> Change:
    title, text = _titled(line)
    before = ""
    if found := _WAS.fullmatch(text):
        text, before = found[1], found[2]
    elif text.count("(teraz ") == 1 and (found := _NOW.fullmatch(text)):
        text, before = f"{found[1]}.", found[2]
    return Change(title, text, f"{'Było' if saved else 'Teraz'}: {before}" if before else "")


def _titled(line: str) -> tuple[str, str]:
    """(the person or the thing the line is about, the rest of it)."""
    if found := _RULE.fullmatch(line):
        return found[1], found[2]
    if found := _SWAP.fullmatch(line):
        one, takes, two, gives = found.groups()
        return f"{one} i {two}", f"zamienię zmiany. {one} dostanie {takes}; {two} dostanie {gives}"
    for lead, words in LEADS.items():
        if line.startswith(lead):
            name, comma, rest = line.removeprefix(lead).partition(", ")
            if comma:
                return name, words + rest
    found = _LABEL.fullmatch(line.removeprefix(NEW_INSTRUCTION).removeprefix(STAFFING))
    if found and found[1].count("„") == found[1].count("”"):
        return found[1], found[2]
    return "", line
