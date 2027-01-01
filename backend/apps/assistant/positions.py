"""Positions from the chat (docs/plan.md 93): a new one and another name for one.

The part of the assistant for rates prepares them too, from the manager's own words only: a name that is not in the
message is asked about, never taken from what the model read. They are ordinary changes ("Zatwierdź zmiany"); removing
a position stays on the screen.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from ninja.errors import HttpError

from apps.assistant import llm, rates, written
from apps.staffing import position_names as saving
from apps.staffing.models import Position
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location
from apps.tenancy.people_list import _match, fold

logger = logging.getLogger(__name__)
ADD, RENAME = "add", "rename"
MAX_CHANGES = 10
ONLY_MANAGER = "Stanowiska zmienia tylko kierownik tego lokalu."
NAME_IT = "Jak ma się nazywać nowe stanowisko? Napisz jego nazwę."
NEW_NAME = "Jak ma się teraz nazywać stanowisko „{name}”? Napisz nową nazwę."
WHICH = "Które stanowisko ma zmienić nazwę? Stanowiska w tym lokalu: {names}."
STALE = "To stanowisko zmieniło się od czasu tej propozycji."
TOO_MANY = "Naraz zmieniam najwyżej {limit} stanowisk. Resztę napisz w następnej wiadomości."
NEW_NOTE = (
    "Nowe stanowisko nie ma jeszcze obsady ani stawki. Obsadę ustawisz w „Ustawieniach lokalu”, stawkę tam albo "
    "tutaj, a ludziom dasz to stanowisko w „Pracownicy”."
)
RENAME_NOTE = "Nowa nazwa stanowiska pokaże się wszędzie, także w grafikach, które już są."
_ABOUT = re.compile(r"\bstanowisk", re.I)


@dataclass
class Changes:
    """The plan's positions and its words about them."""

    entries: list[dict[str, Any]] = field(default_factory=list)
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

    def adding(self) -> frozenset[str]:
        """Folded names of the positions this plan adds: there is nothing to give them yet."""
        return frozenset(fold(entry["name"]) for entry in self.entries if entry["action"] == ADD)


def is_ours(question: str | None) -> bool:
    """The question is one this module asks, so the next message answers it ("Barista")."""
    starts = (NAME_IT, NEW_NAME.split("{")[0], WHICH.split("{")[0])
    return bool(question) and question.startswith(starts)


def _tidy(name: str) -> str:
    return " ".join(name.split())[: saving.MAX_NAME]


def check(
    ctx: TenantContext | None,
    location: Location,
    answer: llm.PeoplePlan | None,
    said: list[str],
    answering: bool = False,
) -> Changes:
    """The positions the plan adds and renames. `said`: the manager's own messages, this one first; a name that is
    not in them is asked about. `answering`: the message answers a question about a position (`is_ours`)."""
    out = Changes()
    rows = answer.position_changes if answer else []
    if not rows:
        return out
    if ctx is None or not ctx.managed_locations().filter(pk=location.pk).exists():
        out.refuse(ONLY_MANAGER)
        return out
    positions = rates._positions(location)
    taken = {fold(name): name for name in positions}
    # As with rates: in a message that is not about positions nobody asked for one, so it is left out without a word.
    asked = answering or bool(_ABOUT.search(said[0] if said else ""))

    def missing(question: str) -> None:
        if asked:
            out.question = question
        else:
            logger.warning("a position that the manager's message did not ask for was left out")

    for row in rows:
        if len(out.entries) == MAX_CHANGES:
            out.notes.append(TOO_MANY.format(limit=MAX_CHANGES))
            break
        if row.action == ADD:
            new = _tidy(row.name)
            if not new or not written.has_name(new, said):
                missing(NAME_IT)
                continue
            if fold(new) in taken:
                out.already.append(f"stanowisko „{taken[fold(new)]}” już jest")
                continue
            taken[fold(new)] = new
            out.entries.append({"action": ADD, "name": new})
            out.lines.append(f"Nowe stanowisko: „{new}”.")
            if NEW_NOTE not in out.notes:
                out.notes.append(NEW_NOTE)
            continue
        now: Position | None = _match(row.name, positions) if row.name.strip() else None
        if now is None or not written.names_thing(now.name, said):
            missing(WHICH.format(names=", ".join(positions) or "brak"))
            continue
        new = _tidy(row.new_name)
        if not new or not written.has_name(new, said):
            missing(NEW_NAME.format(name=now.name))
            continue
        if new == now.name:
            out.already.append(f"stanowisko nazywa się „{new}”")
            continue
        if fold(new) in taken and fold(new) != fold(now.name):
            if asked:
                out.refuse(f"Stanowisko „{taken[fold(new)]}” już jest w tym lokalu.")
            continue
        taken.pop(fold(now.name), None)
        taken[fold(new)] = new
        out.entries.append({"action": RENAME, "position_id": str(now.pk), "was": now.name, "name": new})
        out.lines.append(f"Stanowisko „{now.name}” zmieni nazwę na „{new}”.")
        if RENAME_NOTE not in out.notes:
            out.notes.append(RENAME_NOTE)
    if out.question or out.rejected:
        out.entries, out.lines = [], []
    return out


def apply(ctx: TenantContext, location: Location, entries: list[dict[str, Any]]) -> None:
    """Save the accepted positions as the screen would; 409 when one is no longer what the manager saw."""
    ctx.require_manager_of(location)
    ctx.require_writable()
    for entry in entries:
        try:
            if entry["action"] == ADD:
                saving.add(ctx, location, entry["name"])
                continue
            position = (
                ctx.qs(Position)
                .select_for_update()
                .filter(pk=entry["position_id"], location=location, removed_at__isnull=True)
                .first()
            )
            if position is None or position.name != entry["was"]:
                raise HttpError(409, STALE)
            saving.rename(position, entry["name"])
        except HttpError as exc:
            raise HttpError(409, f"{exc.message} Napisz polecenie jeszcze raz.") from exc
