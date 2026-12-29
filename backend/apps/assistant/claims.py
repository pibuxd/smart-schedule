"""The manager's chat decides on volunteers for given-away shifts ("zatwierdź Kubę za Olę w piątek", docs/plan.md 80).

The assistant sees the waiting volunteers of the location as a numbered list (`waiting`, `lines_for`) and answers with
the numbers. `check` (worker) makes the decisions in a transaction that is rolled back, so the plan refuses what the
button "Zatwierdź" in "Oddane zmiany" would refuse; `apply` makes them when the manager accepts the plan.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone
from ninja.errors import HttpError

from apps.assistant import llm, services
from apps.marketplace import services as marketplace
from apps.marketplace.models import ShiftClaim, ShiftOffer
from apps.staffing.removal import lock_company
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location

MAX_LISTED = 30
SAVED_NOTE = (
    "Decyzje o oddanych zmianach zapiszę od razu po zatwierdzeniu, w opublikowanym grafiku. Te osoby dostaną "
    "powiadomienie."
)
OTHERS_NOTE = "Tę zmianę chce wziąć więcej osób, więc odmowę dostanie: {names}."
UNKNOWN = (
    "Nie znalazłem tej osoby wśród chętnych na oddane zmiany lokalu {location}. Listę zobaczysz w „Oddane zmiany”."
)
CONTRADICTION = "Ta sama osoba ma być i zatwierdzona, i odrzucona. Napisz, co z nią zrobić."
ONE_PERSON = "Oddaną zmianę może wziąć jedna osoba. Napisz, którą zatwierdzić."


@dataclass
class Decisions:
    """The plan's decisions about volunteers, and its words about them."""

    entries: list[dict[str, Any]] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    rejected: bool = False

    def refuse(self, text: str) -> None:
        self.notes.append(text)
        self.reasons.append(text)
        self.rejected = True


def waiting(location: Location) -> list[ShiftClaim]:
    """People waiting for the manager's decision on a given-away shift of the location, the nearest shift first."""
    offers = marketplace.with_claims(
        marketplace.offer_query(location.company_id).filter(
            status=ShiftOffer.Status.CLAIMED,
            assignment__shift__location=location,
            assignment__shift__start_at__gt=timezone.now(),
        )
    ).order_by("assignment__shift__start_at", "pk")
    rows = []
    for offer in offers:
        pending = [c for c in offer.claims.all() if c.status == ShiftClaim.Status.PENDING]
        for claim in sorted(pending, key=lambda c: (c.created_at, str(c.pk))):
            claim.offer = offer  # with the shift and the giver already read
            rows.append(claim)
    return rows[:MAX_LISTED]


def lines_for(rows: list[ShiftClaim]) -> list[str]:
    """The numbered list for the assistant's context, with what stands in the way of each person, as in "Oddane
    zmiany"."""
    offers = {claim.offer_id: claim.offer for claim in rows}
    asked = [(offer, [c.employee for c in rows if c.offer_id == pk]) for pk, offer in offers.items()]
    problems = {
        (pk, verdict.employee.pk): " ".join(verdict.problems)
        for pk, verdicts in marketplace.check_offers(asked).items()
        for verdict in verdicts
    }
    lines = []
    for number, claim in enumerate(rows, 1):
        why = problems.get((claim.offer_id, claim.employee_id))
        obstacle = f" Przeszkoda: {why}" if why else ""
        lines.append(f"{number}. {_taker(claim)} za osobę {_giver(claim)}: {_shift_words(claim)}.{obstacle}")
    return lines or ["(brak)"]


def _taker(claim: ShiftClaim) -> str:
    return marketplace.person_name(claim.employee)


def _giver(claim: ShiftClaim) -> str:
    return marketplace.person_name(claim.offer.offered_by)


def _shift_words(claim: ShiftClaim) -> str:
    shift = claim.offer.assignment.shift
    tz = ZoneInfo(shift.location.timezone)
    hours = f"{shift.start_at.astimezone(tz):%H:%M}–{shift.end_at.astimezone(tz):%H:%M}"
    return f"{services._short_day(shift.date)}, {hours}, {shift.position.name}"


def check(
    ctx: TenantContext, location: Location, decisions: list[llm.ClaimDecision], rows: list[ShiftClaim]
) -> Decisions:
    """`rows`: the volunteers as numbered in the assistant's context."""
    result = Decisions()
    chosen: dict[int, bool] = {}
    for decision in decisions:
        if not 1 <= decision.claim <= len(rows):
            result.refuse(UNKNOWN.format(location=location.name))
        elif chosen.setdefault(decision.claim, decision.approve) != decision.approve:
            result.refuse(CONTRADICTION)
    approved = [rows[n - 1] for n, yes in chosen.items() if yes]
    taken = {claim.offer_id for claim in approved}
    if len(taken) < len(approved):
        result.refuse(ONE_PERSON)
    if result.rejected or not chosen:
        return result
    # Whoever else wanted an approved shift is turned down with the approval itself.
    turned_down = [rows[n - 1] for n, yes in chosen.items() if not yes and rows[n - 1].offer_id not in taken]
    for claim in approved:
        result.lines.append(
            f"Zatwierdzę oddaną zmianę: {_taker(claim)}, {_shift_words(claim)}. Zastąpi osobę: {_giver(claim)}."
        )
        if others := [_taker(c) for c in rows if c.offer_id == claim.offer_id and c.pk != claim.pk]:
            result.notes.append(OTHERS_NOTE.format(names=", ".join(others)))
    result.lines += [
        f"Odmówię: {_taker(claim)}, {_shift_words(claim)}. Zmianę nadal ma: {_giver(claim)}." for claim in turned_down
    ]
    result.entries = [
        {"claim_id": str(claim.pk), "approve": yes}
        for yes, group in ((True, approved), (False, turned_down))
        for claim in group
    ]
    result.notes.insert(0, SAVED_NOTE)
    _try_out(ctx, result, approved, turned_down)
    return result


def _try_out(ctx: TenantContext, result: Decisions, approved: list[ShiftClaim], turned_down: list[ShiftClaim]) -> None:
    with transaction.atomic():
        lock_company(ctx.company.pk)
        for claim in approved:
            try:
                marketplace.approve_claim(claim, ctx.user)
            except HttpError as exc:
                result.refuse(
                    f"{_taker(claim)}, {_shift_words(claim)}: {exc.message} Jeśli mimo to ma ją wziąć, napisz „wpisz "
                    "mimo to”."
                )
        transaction.set_rollback(True)  # with the notifications and the history of the schedule


def apply(ctx: TenantContext, location: Location, plan: dict[str, Any]) -> None:
    """Make the accepted decisions (inside the caller's transaction, which holds the company). Somebody decided about,
    withdrawn or unable to take the shift by now refuses the whole plan."""
    try:
        for entry in plan.get("claims") or []:
            claim = (
                ctx.qs(ShiftClaim)
                .filter(pk=entry["claim_id"], offer__assignment__shift__location=location)
                .select_related("employee__membership__user")
                .first()
            )
            if claim is None:
                raise HttpError(409, marketplace.GONE)
            (marketplace.approve_claim if entry["approve"] else marketplace.reject_claim)(claim, ctx.user)
    except HttpError as exc:
        raise HttpError(409, f"{exc.message} {services.NOTHING_SAVED}") from exc
