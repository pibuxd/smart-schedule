"""An employee's "wezmę tę zmianę w piątek" (docs/plan.md 80): the assistant finds the given-away shift, the person
takes it with "Weź zmianę" under the answer, which is the same endpoint as the button in "Mój grafik"."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from django.utils import timezone
from ninja.errors import HttpError

from apps.assistant import readings
from apps.assistant.giveaway import _hours, _hours_words, _on

if TYPE_CHECKING:
    from apps.assistant import llm
    from apps.availability.models import TextRequest

KIND = "take"
MAX_SHIFTS = 3

# Only the button takes a shift. In the phone app of an earlier version there is no card, only the words: they name
# the other place too.
READY_ONE = "Żeby wziąć tę zmianę, naciśnij „Weź zmianę” pod tą wiadomością albo w „Mój grafik”."
READY_MANY = "Żeby wziąć te zmiany, naciśnij „Weź zmianę” przy każdej z nich pod tą wiadomością albo w „Mój grafik”."

# "Biorę tę zmianę", "zapisałem Cię", "kierownik dostanie powiadomienie": nothing of that has happened yet.
_DONE = re.compile(
    r"\b(?:bior[ęa]\w*|wzi[ąę](?:ł\w*|t\w*)|zapis\w*|wpis\w*|zgłosi\w*|zgłasza\w*|powiadomi\w*|dosta(?:nie|ł\w*)"
    r"|przekaz\w*|przygotow\w*)\b",
    re.I,
)
# What the card and `READY_ONE` say themselves.
_CARD = re.compile(r"„Weź zmianę”|\bnaciśnij|\bniżej\b|\bzatwierdzi\b|\bdecy(?:zj|duj)\w*", re.I)

# "Nie widzę żadnej oddanej zmiany" above the app's own reason why that shift cannot be taken (29.12.2026).
_NONE = re.compile(
    r"\b(?:nie (?:widzę|ma|widać)|nikt nie|brak)\b.*\b(?:zmian\w*|oddan\w*|oddaje|wzięcia)\b"
    r"|\bgdy (?:tylko )?ktoś odda\b|\bmusi\b.*\boddan"
    r"|\baplikacja\b.*\bpoka[żz]|„Zmiany do wzięcia”|\bsprawd[źz]\w*\b.*\b(?:odda\w*|zmian\w*)",
    re.I,
)


def check(items: list[llm.ShiftToTake], row: TextRequest) -> tuple[list[dict[str, Any]], list[str]]:
    """The given-away shifts to show with "Weź zmianę", and sentences about the ones that cannot be taken. With two
    of them that day and no hour named both are shown."""
    from apps.assistant.services import _clock
    from apps.marketplace import services as marketplace
    from apps.marketplace.models import ShiftClaim

    found: dict[str, dict[str, Any]] = {}
    notes: list[str] = []
    profile = row.employee
    for item in items[:MAX_SHIFTS]:
        day = readings._parse_date(item.date)
        try:
            start = _clock(item.start_time)
        except HttpError:
            start = None  # the day is enough: all its shifts are shown
        if day is None:
            notes.append("Nie wiem, o którą zmianę chodzi. Wszystkie do wzięcia są w „Mój grafik”.")
            continue
        offers = list(
            marketplace.with_claims(marketplace.visible_offers_for(profile)).filter(assignment__shift__date=day)
        )
        verdicts = marketplace.check_offers([(offer, [profile]) for offer in offers])
        # Without a verdict: a position the person does not have. Those shifts are not for them, so not a word.
        offers = [offer for offer in offers if verdicts[offer.pk]]
        if not offers:
            notes.append(f"{_on(day).capitalize()} nikt nie oddaje zmiany, którą możesz wziąć.")
            continue
        if start is not None:
            named = [o for o in offers if _hours(o.assignment.shift)[0] == f"{start:%H:%M}"]
            if not named:
                have = " i ".join(_hours_words(o.assignment.shift) for o in offers)
                notes.append(
                    f"Zmiany od {start.hour}:{start:%M} {_on(day)} nikt nie oddaje. Do wzięcia jest wtedy {have}."
                )
                continue
            offers = named
        for offer in offers:
            shift = offer.assignment.shift
            what = f"Zmian{{}} {_on(day)} {_hours_words(shift)}"
            mine = next((c.status for c in offer.claims.all() if c.employee_id == profile.pk), None)
            problems = verdicts[offer.pk][0].problems
            if mine == ShiftClaim.Status.PENDING:
                notes.append(f"{what.format('ę')} już chcesz wziąć. Czeka to na decyzję kierownika.")
            elif mine == ShiftClaim.Status.REJECTED:
                notes.append(f"{what.format('y')} nie możesz wziąć: kierownik już tego nie zatwierdził.")
            elif problems:
                notes.append(f"{what.format('y')} nie możesz wziąć: {' '.join(problems)}")
            else:
                begins, ends = _hours(shift)
                found[str(offer.pk)] = {
                    "kind": KIND,
                    "offer_id": str(offer.pk),
                    "date": day.isoformat(),
                    "start_time": begins,
                    "end_time": ends,
                    "location_name": shift.location.name,
                    "position_name": shift.position.name,
                    "offered_by_name": marketplace.person_name(offer.offered_by),
                }
    if len(items) > MAX_SHIFTS:
        notes.append(f"Pokazuję najwyżej {MAX_SHIFTS} zmiany naraz. Pozostałe weźmiesz w „Mój grafik”.")
    return list(found.values()), list(dict.fromkeys(notes))


def words(answer: str, cards: list[dict[str, Any]], notes: Sequence[str] = ()) -> str:
    """The model's answer without claims that the shift is taken, and without what the card or `notes` say."""

    def drop(x: str) -> bool:
        return bool(_DONE.search(x) or (cards and _CARD.search(x)) or (notes and _NONE.search(x)))

    return readings.without(answer, drop)


def ready(cards: list[dict[str, Any]]) -> str:
    return "" if not cards else READY_ONE if len(cards) == 1 else READY_MANY


def cards_now(row: TextRequest) -> list[dict[str, Any]]:
    """The shifts of this message as they are now: `status` None = "Weź zmianę" can still be pressed."""
    from apps.marketplace import services as marketplace
    from apps.marketplace.models import ShiftClaim, ShiftOffer

    cards = [item for item in row.cards or [] if item.get("kind") == KIND]
    if not cards:
        return []
    query = marketplace.offer_query(row.company_id).filter(pk__in=[card["offer_id"] for card in cards])
    offers = {str(offer.pk): offer for offer in marketplace.with_claims(query)}
    result = []
    for card in cards:
        offer = offers.get(card["offer_id"])
        mine = next((c.status for c in offer.claims.all() if c.employee_id == row.employee_id), None) if offer else None
        if mine == ShiftClaim.Status.APPROVED:
            status = "mine"
        elif mine == ShiftClaim.Status.REJECTED:
            status = "rejected"
        elif offer is None or offer.status not in (*marketplace.ACTIVE, ShiftOffer.Status.EXPIRED):
            status = "gone"
        elif offer.assignment.shift.start_at <= timezone.now():
            status = "started"
        else:
            status = "waiting" if mine == ShiftClaim.Status.PENDING else None
        at_once = offer is not None and marketplace.takes_without_approval(offer)
        result.append({**card, "status": status, "at_once": at_once})
    return result
