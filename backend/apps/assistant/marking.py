"""An employee's "zaznacz, że w piątki mogę tylko rano" (docs/plan.md 80): the assistant prepares the days, the person
saves them with "Zapisz w kalendarzu" under the answer, which is the same endpoint as the calendar in "Kiedy mogę"."""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date, timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

from django.utils import timezone

from apps.assistant import readings
from apps.availability.models import AvailabilityState

if TYPE_CHECKING:
    from apps.assistant import llm
    from apps.availability.models import TextRequest

KIND = "calendar"
MAX_DAYS = 62  # as many as one save of the calendar takes (`availability.api.CalendarIn`)
MAX_CHANGES = 10
# An old proposal must not write over what the person marked since then.
MAX_AGE = timedelta(hours=24)

# In the phone app of an earlier version there is no card, only the words: they name the other place too.
READY = "Sprawdź dni niżej i naciśnij „Zapisz w kalendarzu”. Możesz też zaznaczyć je w „Kiedy mogę”."
WHICH_DAYS = "Napisz, które dni zaznaczyć: daty, dni tygodnia albo cały miesiąc."
BAD_HOURS = "Nie rozumiem godzin. Podaj najwyżej dwa przedziały, na przykład 8:00–16:00."
PAST = "Te dni już minęły: {days}."
FAR = "Kalendarz sięga rok naprzód, więc pomijam: {days}."
LOCKED = (
    "Tych dni nie zmienisz, bo grafik na nie jest już ułożony: {days}. Gdy coś Ci wypadło, powiedz o tym kierownikowi."
)
ON_LEAVE = "Na te dni masz urlop: {days}. Żeby je zmienić, najpierw naciśnij „Wycofaj urlop” w „Kiedy mogę”."
ALREADY = "Tak już jest w kalendarzu: {days}."
TOO_MANY = f"Naraz zapiszesz najwyżej {MAX_DAYS} dni. O resztę poproś w następnej wiadomości."

ONLY_CAN = re.compile(r"\bmog[ęe]\b", re.I)
GLADLY = re.compile(r"\bch[ęe]tn|\bwol[ęe]\b|\bnajlepiej|\blubi|\bchc[ęe]\b|\bch[ęe]ć", re.I)
# "Zaznaczyłem te dni", "zapisane w kalendarzu", "naciśnij niżej": the card and `READY` say what there is to do.
_DONE = re.compile(
    r"\b(?:za|od)znacz\w*|\bzapis(?:a|z|u)\w*|\bwpis(?:a|z|u)\w*|\bzmieni(?:ł|a|ę|o)\w*|\bustawi\w*|\bprzygotow\w*"
    r"|\bnaciśnij|\bniżej\b|\bkalendarz\w*",
    re.I,
)


def check(items: list[llm.CalendarMark], row: TextRequest, today: date) -> tuple[list[dict[str, Any]], list[str]]:
    """The days to show with "Zapisz w kalendarzu" (one card for the whole message), and sentences about what is
    left out."""
    from apps.assistant import calendars, services
    from apps.availability import api as availability
    from apps.leave.services import leave_days

    ctx = services._SystemContext(row.company)
    notes: list[str] = []
    marks: list[calendars._Mark] = []
    start, end = services.request_span(row)
    for item in items[:MAX_CHANGES]:
        windows = calendars._windows_in(item.hours)
        if windows is None:
            notes.append(BAD_HOURS)
            continue
        days, _ = calendars._days_of(item, row.text, today, [SimpleNamespace(start=start, end=end)])
        if not days:
            notes.append(WHICH_DAYS)
            continue
        state = item.state
        if state == AvailabilityState.PREFER and ONLY_CAN.search(row.text) and not GLADLY.search(row.text):
            state = AvailabilityState.NEUTRAL.value
        marks.append(calendars._Mark(frozenset(days), state, tuple(windows), item.one_shift and len(windows) == 2))
    asked = set().union(*(mark.days for mark in marks))
    if not asked:
        return [], list(dict.fromkeys(notes))
    past, far = (
        {d for d in asked if d < today},
        {d for d in asked if d > today + timedelta(availability.MAX_AHEAD_DAYS)},
    )
    locked = availability._locked_days(ctx, row.employee, min(asked), max(asked)) & asked - past - far
    for days, words in ((past, PAST), (far, FAR), (locked, LOCKED)):
        if days:
            notes.append(words.format(days=calendars.days_words(sorted(days))))
    open_days = asked - past - far - locked
    now = availability.marked_days(ctx, row.employee, open_days) if open_days else {}
    wanted, _ = calendars.wanted_days(marks, open_days, now)
    changed = {day: value for day, value in wanted.items() if not _same(value, now.get(day))}
    if on_leave := leave_days(row.employee) & set(changed):  # one such day would refuse the whole save
        notes.append(ON_LEAVE.format(days=calendars.days_words(sorted(on_leave))))
        changed = {day: value for day, value in changed.items() if day not in on_leave}
    if same := {day: value for day, value in wanted.items() if _same(value, now.get(day))}:
        notes.append(ALREADY.format(days="; ".join(_lines(same))))
    if len(changed) > MAX_DAYS:
        changed = dict(sorted(changed.items())[:MAX_DAYS])
        notes.append(TOO_MANY)
    if not changed:
        return [], list(dict.fromkeys(notes))
    days = [calendars._as_json(day, value) for day, value in sorted(changed.items())]
    return [{"kind": KIND, "days": days}], list(dict.fromkeys(notes))


def _same(value, before) -> bool:
    from apps.assistant import calendars
    from apps.availability.api import UNMARKED

    return calendars._said(value) == calendars._said(before or UNMARKED)


def _lines(days: dict[date, Any]) -> list[str]:
    """ "pt. 08.01, pt. 15.01: „mogę” tylko 6:00–14:00", one for each kind of change."""
    from apps.assistant import calendars

    groups: dict[str, list[date]] = {}
    for day, value in sorted(days.items()):
        groups.setdefault(calendars._said(value), []).append(day)
    return [f"{calendars.days_words(group)}: {words}" for words, group in groups.items()]


def words(answer: str, cards: list[dict[str, Any]], notes: Sequence[str] = ()) -> str:
    """The model's answer without claims that the days are marked."""
    return readings.without(answer, _DONE.search)


def ready(cards: list[dict[str, Any]]) -> str:
    return READY if cards else ""


def card_now(row: TextRequest) -> dict[str, Any] | None:
    """The days of this message as the calendar is now: `days` are those still to save, `status` None = they can be."""
    from apps.assistant import services
    from apps.availability import api as availability
    from apps.leave.services import leave_days

    card = next((item for item in row.cards or [] if item.get("kind") == KIND), None)
    if card is None:
        return None
    ctx = services._SystemContext(row.company)
    asked = {}
    for item in card["days"]:
        day = availability.DayIn(**item)
        asked[day.date] = (day.state, availability.hours_in(day))
    now = availability.marked_days(ctx, row.employee, asked)
    left = {day: value for day, value in asked.items() if not _same(value, now.get(day))}
    locked = availability._locked_days(ctx, row.employee, min(asked), max(asked)) | leave_days(row.employee)
    can = {day: value for day, value in left.items() if day not in locked}
    if not left:
        status = "done"
    elif not can:
        status = "closed"
    elif timezone.now() >= row.created_at + MAX_AGE:
        status = "expired"
    else:
        status = None
    days = [item for item in card["days"] if status is None and date.fromisoformat(item["date"]) in can]
    return {"days": days, "lines": _lines(can if status is None else asked), "status": status}
