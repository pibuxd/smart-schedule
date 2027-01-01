"""An employee's "chcę urlop od 10 do 14 lutego" (docs/plan.md 103): the assistant reads the days from the message,
the person asks for the leave with "Poproś o urlop" under the answer. The button marks the days "nie mogę" and sends
the request through the two endpoints "Kiedy mogę" uses (`PUT /me/calendar`, `POST /me/leaves`).

The model reads only the person's own words: no saved leave and no decision reaches it (docs/plan.md 86), so what
the app says here about a leave the person already has is cut from the history it reads (`context.without_leave`).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

from django.utils import timezone

from apps.assistant import readings
from apps.availability.models import AvailabilityState

if TYPE_CHECKING:
    from apps.availability.models import TextRequest

KIND = "leave"
MAX_DAYS = 62  # as many as one save of the calendar takes (`availability.api.CalendarIn`)
MAX_RANGES = 10
# An old proposal must not write "nie mogę" over what the person marked since then.
MAX_AGE = timedelta(hours=24)

# Added when the answer is read, for the screen that asks (`ready`): a phone may have an app without this card, and
# one from before "Czy to urlop?" cannot ask for a leave at all.
READY = "Sprawdź dni niżej i naciśnij „Poproś o urlop”."
READY_OWN = "Sprawdź dni niżej i naciśnij „Zapisz urlop”."
NO_CARD = (
    "Ta wersja aplikacji nie ma przycisku do tej prośby. Zaktualizuj aplikację albo poproś o urlop na stronie "
    "grafikomat.app, w „Kiedy mogę”."
)
# The same screens once the button could not ask any more: without the card nothing else would say what became of it.
NO_CARD_DONE = "Ten urlop znajdziesz na stronie grafikomat.app, w „Kiedy mogę”, w części „Twoje urlopy”."
NO_CARD_OVER = "Ta propozycja urlopu jest już nieaktualna."

WHICH_DAYS = "Napisz, od kiedy do kiedy chcesz urlop."
PAST = "Te dni już minęły: {days}."
FAR = "O urlop poprosisz najwyżej rok naprzód, więc pomijam dni po {day:%d.%m.%Y}."
LOCKED = "Grafik na te dni jest już ułożony, więc o urlop na nie tu nie poprosisz: {days}. Powiedz o tym kierownikowi."
ASKED = "O dyspozycje na te dni kierownik już poprosił, więc zaznacz je jako „nie mogę” w „Kiedy mogę”: {days}."
# The only sentence here with a saved leave in it: `context.without_leave` knows it (so the days stand inside it,
# where its end shows how far they go).
ON_LEAVE = "Na dni {days} masz już urlop, więc je pomijam."
TOO_MANY = f"Naraz poprosisz o najwyżej {MAX_DAYS} dni urlopu. O resztę poproś w następnej wiadomości."
TO_MANAGER = "Przekazuję tę wiadomość kierownikowi."

# What the model wrote about the leave itself ("zgłosiłem urlop", "kierownik zdecyduje", "naciśnij niżej"): the app
# says what is prepared and what happens next, and only the button asks.
_SAID = re.compile(
    r"\burlop\w*|\bwnios\w*|\bkierowni\w*|\bzgłos\w*|\bzgłasz\w*|\bnaciśnij|\bniżej\b|\bprzygotow\w*|\bzaznacz\w*",
    re.I,
)


@dataclass
class Asked:
    """What a message's `leave_days` come to."""

    cards: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    # Some days the button cannot ask for and the person cannot settle alone: the manager reads the message, as before.
    to_manager: bool = False
    # Of those, days of a schedule that is already arranged: the managers get a notification too.
    arranged: bool = False
    # Days were given, but not ones that can be read: the app asks (`WHICH_DAYS`).
    unclear: bool = False


def _days(items: Sequence[str], text: str) -> set[date] | None:
    """The days the model read; None when they cannot be told."""
    from apps.availability.api import MAX_AHEAD_DAYS, days_between

    written = readings.range_as_written(list(items), text)
    if len(written) > len(items):  # "od 10 do 14 lutego" of which the model kept only the ends
        return set(map(date.fromisoformat, written))
    days: set[date] = set()
    for value in items[:MAX_RANGES]:
        ends = [readings._parse_date(end.strip()) for end in str(value).split("..")]
        if None in ends or len(ends) > 2:
            return None
        if (max(ends) - min(ends)).days > MAX_AHEAD_DAYS:  # a year of the wrong century
            return None
        days |= days_between(min(ends), max(ends))
    return days or None


def _can_ask(row: TextRequest, days: set[date]) -> tuple[set[date], set[date]]:
    """(the days of `days` "Czy to urlop?" would ask about in "Kiedy mogę", the ones closed by an arranged schedule).
    `days` are from today on."""
    from apps.assistant import services
    from apps.availability import api as availability
    from apps.leave import services as leave

    if not days:
        return set(), set()
    start, end = min(days), max(days)
    closed = availability._locked_days(services._SystemContext(row.company), row.employee, start, end)
    return set(leave.askable_days(row.employee, start, end, closed)) & days, closed & days


def check(items: Sequence[str], row: TextRequest, today: date) -> Asked:
    """The days to show with "Poproś o urlop", and sentences about the ones left out."""
    from apps.assistant import calendars
    from apps.availability.api import MAX_AHEAD_DAYS
    from apps.leave import services as leave

    if not items:
        return Asked()
    days = _days(items, row.text)
    if days is None:
        return Asked(unclear=True)
    asked = Asked()

    def left_out(words: str, which: set[date]) -> None:
        if which:
            asked.notes.append(words.format(days=calendars.days_words(sorted(which))))

    past = {day for day in days if day < today}
    far = {day for day in days if day > today + timedelta(days=MAX_AHEAD_DAYS)}
    ahead = days - past - far
    on_leave = leave.leave_days(row.employee) & ahead
    can, arranged = _can_ask(row, ahead - on_leave)
    collected = ahead - on_leave - arranged - can
    left_out(PAST, past)
    if far:
        asked.notes.append(FAR.format(day=today + timedelta(days=MAX_AHEAD_DAYS)))
    left_out(ON_LEAVE, on_leave)
    left_out(LOCKED, arranged)
    left_out(ASKED, collected)
    asked.to_manager, asked.arranged = bool(arranged or collected), bool(arranged)
    if len(can) > MAX_DAYS:
        can = set(sorted(can)[:MAX_DAYS])
        asked.notes.append(TOO_MANY)
    if can:
        asked.cards = [{"kind": KIND, "days": [day.isoformat() for day in sorted(can)]}]
    return asked


def words(answer: str, cards: list[dict[str, Any]], notes: Sequence[str] = ()) -> str:
    """The model's answer without its own sentences about the leave."""
    return readings.without(answer, _SAID.search)


def ready(cards: list[dict[str, Any]]) -> str:
    """Nothing is saved with the answer: the sentence about the button depends on who reads it (`ready_now`)."""
    return ""


def card_now(row: TextRequest) -> dict[str, Any] | None:
    """The leave of this message as things are now. While `status` is None the button can ask for `days`, after
    marking `mark` (those the calendar does not show as "nie mogę" yet); later `days` are what the card was about."""
    from apps.assistant import calendars, services
    from apps.availability import api as availability
    from apps.leave import services as leave
    from apps.leave.models import LeaveRequest

    card = next((item for item in row.cards or [] if item.get("kind") == KIND), None)
    if card is None:
        return None
    days = sorted(date.fromisoformat(day) for day in card["days"])
    shown = {"days": days, "mark": [], "needs_approval": not leave.needs_no_approval(row.employee)}
    # Asked for since the message, here or in "Kiedy mogę", whatever became of it: the card has done its work.
    since = LeaveRequest.objects.for_company(row.company_id).filter(
        employee=row.employee, created_at__gte=row.created_at
    )
    if any(set(sent.dates) & set(days) for sent in since):
        return {**shown, "status": "done"}
    today = timezone.localdate()
    can, _ = _can_ask(row, {day for day in days if day >= today})
    if not can:
        return {**shown, "status": "closed"}
    if timezone.now() >= row.created_at + MAX_AGE:
        return {**shown, "status": "expired"}
    now = availability.marked_days(services._SystemContext(row.company), row.employee, can)
    cannot = (AvailabilityState.CANNOT.value, availability.NO_HOURS)
    mark = [
        calendars._as_json(day, cannot) for day in sorted(can) if now.get(day, availability.UNMARKED)[0] != cannot[0]
    ]
    return {**shown, "days": sorted(can), "mark": mark, "status": None}


def ready_now(card: dict[str, Any] | None, shows: bool) -> str:
    """The sentence under the answer. For a screen that has the card (`shows`): where to press while the button can
    still ask, later the card says the rest. For an older phone app: where else to ask, and then what became of it."""
    if card is None:
        return ""
    if not shows:
        return NO_CARD if card["status"] is None else NO_CARD_DONE if card["status"] == "done" else NO_CARD_OVER
    if card["status"] is not None:
        return ""
    return READY if card["needs_approval"] else READY_OWN
