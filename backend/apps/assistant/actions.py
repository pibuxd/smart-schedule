"""Everything a plan of the manager's assistant can do, in one list (docs/plan.md 88).

An `Action` names the part of the assistant that may propose it, the fields of the model's answer that ask for it, the
keys of the checked plan (`AssistantCommand.plan`) that hold it, and the function that saves it. Whether a plan has
anything to accept, what the screens say and the order of saving all come from `ACTIONS`, so a new action is a row here
and a module with its `check` and `apply`.

The parts (`Part`): `everyday` answers questions and prepares changes of the schedule and of a period; `settings`
prepares settings of the company's locations (rules for good, closed days, the staffing of a date); `people` prepares
hourly rates, supplements to them and positions, and what is deleted or restored (98), and reads nothing but the
manager's own words (docs/plan.md 93). Each
part's answer schema has only its own fields, so the everyday part cannot express a change of settings or of pay,
whatever a message says.

A sensitive action (`Action.button`: who manages a location, rates, deleting and restoring, later publishing) never
hides in a longer plan: "Zatwierdź zmiany" leaves it alone, and each of its entries has a button of its own
(docs/plan.md 90).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from django.utils import timezone
from ninja.errors import HttpError

from apps.assistant import (
    calendars,
    claims,
    collecting,
    companywide,
    leaves,
    location_days,
    positions,
    rates,
    reminders,
    removals,
    services,
    shifts,
    supplements,
)
from apps.assistant.models import AssistantCommand
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location


class Part(StrEnum):
    EVERYDAY = "everyday"
    SETTINGS = "settings"
    PEOPLE = "people"


@dataclass
class Saving:
    """One accepted plan while it is being saved, inside the transaction of `services.apply_command`."""

    ctx: TenantContext
    command: AssistantCommand  # locked
    location: Location  # locked
    plan: dict[str, Any]
    notes: list[str] = field(default_factory=list)  # what could not be saved as planned, for the manager
    entry: dict[str, Any] = field(default_factory=dict)  # of a sensitive action: the one being confirmed


@dataclass(frozen=True)
class Action:
    name: str
    answers: tuple[str, ...]
    plan: tuple[str, ...]
    save: Callable[[Saving], None]
    part: Part = Part.EVERYDAY
    # Saved in the agreements of a period, so publishing that period closes the plan.
    in_agreements: bool = False
    # Sensitive: the words on the button that confirms one entry. Its one key of the plan is a list of `to_confirm`
    # entries, and `save` saves `Saving.entry` or refuses with HttpError 409.
    button: str = ""
    saved: str = "Zapisane."  # what the chat says once it is confirmed


def _shifts(s: Saving) -> None:
    # The locks first, and the days before the people: in the order they were tried out in, so nothing else of this
    # plan changes what stood in the way.
    shifts.lock(s.ctx, s.plan["shifts"])
    calendars.apply(s.ctx, s.location, s.plan)
    shifts.apply(s.ctx, s.location, s.plan)


def _arrange(s: Saving) -> None:
    s.command.generation_run = services._apply_arrange(s.ctx, s.command, s.location, s.plan["arrange"])


def _invites(s: Saving) -> None:
    if left_out := services._apply_invites(s.ctx, s.location, s.plan):
        s.notes.append(left_out)


def _availability(s: Saving) -> None:
    if not has(s.plan, "shifts"):  # else saved together with them
        calendars.apply(s.ctx, s.location, s.plan)


# More than this in one plan is a mistake or an attack; the rest goes into another message.
MAX_SENSITIVE = 10


def sensitive_entry(line: str, before: str = "", after: str = "", **data) -> dict[str, Any]:
    """One entry of a sensitive action: what happens in a sentence of the app, the old and the new value when there
    are such, and the data `save` needs. `number` names it in its plan (`numbered`); `button` in the data replaces
    the action's words on its button."""
    return {"number": 0, "line": line, "before": before, "after": after, "confirmed_at": None, **data}


def button_of(action: Action, entry: dict[str, Any]) -> str:
    return entry.get("button") or action.button


# In the order they are saved. Arranging only queues a job, which starts after everything is saved.
ACTIONS = (
    Action("shifts", ("shift_changes",), ("shifts",), _shifts),
    Action(
        "agreements",
        ("rule_changes", "new_instructions", "remove_instructions"),
        ("rule_changes", "new_instructions", "remove_instructions"),
        lambda s: services._apply_agreements(s.ctx, s.command, s.location, s.plan),
        in_agreements=True,
    ),
    Action(
        "company_rules",
        ("company_rules",),
        ("company_rules",),
        lambda s: companywide.apply(s.ctx, s.plan),
        part=Part.SETTINGS,
    ),
    Action(
        "days",
        ("closed_days", "day_staffing"),
        ("closed_days", "day_staffing"),
        lambda s: location_days.apply(s.ctx, s.plan),
        part=Part.SETTINGS,
    ),
    Action(
        "hours",
        ("hours_changes", "hours_decisions"),
        ("hours_changes", "hours_decisions"),
        lambda s: services._apply_hours(s.ctx, s.location, s.plan),
    ),
    Action("arrange", ("arrange",), ("arrange",), _arrange),
    Action("invites", ("invitations",), ("invites",), _invites),
    Action(
        "manager_invites",
        ("invitations",),
        ("manager_invites",),
        lambda s: services._apply_manager_invite(s.ctx, s.location, s.entry),
        button="Zaproś kierownika",
        saved="Zaproszenie zapisane. SMS-a nie wysyłamy: powiedz tej osobie, żeby zalogowała się w Grafikomacie swoim "
        "numerem.",
    ),
    Action(
        "positions",
        ("position_changes",),
        ("positions",),
        lambda s: positions.apply(s.ctx, s.location, s.plan["positions"]),
        part=Part.PEOPLE,
    ),
    Action(
        "rates",
        ("rate_changes",),
        ("rates",),
        lambda s: rates.apply(s.ctx, s.location, s.entry),
        part=Part.PEOPLE,
        button="Zmień stawkę",
        saved="Stawka zapisana.",
    ),
    Action(
        "supplements",
        ("supplement_changes",),
        ("supplements",),
        lambda s: supplements.apply(s.ctx, s.location, s.entry),
        part=Part.PEOPLE,
        button="Zmień dodatek",  # each entry names its own: "Dodaj dodatek", "Zakończ dodatek"
        saved="Dodatek zapisany.",
    ),
    Action(
        "removals",
        ("removals",),
        ("removals",),
        lambda s: removals.apply(s.ctx, s.location, s.entry),
        part=Part.PEOPLE,
        button=removals.DELETE_BUTTON,
        saved=removals.DELETED,
    ),
    Action(
        "restores",
        ("restores",),
        ("restores",),
        lambda s: removals.restore(s.ctx, s.entry, s.notes),
        part=Part.PEOPLE,
        button=removals.RESTORE_BUTTON,
        saved=removals.RESTORED,
    ),
    Action("reminder", ("remind_availability",), ("reminder",), lambda s: reminders.apply(s.ctx, s.location, s.plan)),
    Action("ask", ("ask_availability",), ("ask",), lambda s: collecting.apply(s.ctx, s.location, s.plan)),
    Action("claims", ("claim_decisions",), ("claims",), lambda s: claims.apply(s.ctx, s.location, s.plan)),
    # Each decision takes the person's lock, so with the calendars at the end.
    Action("leaves", ("leave_decisions",), ("leaves",), lambda s: leaves.apply(s.ctx, s.location, s.plan)),
    # Last, because it locks people.
    Action("availability", ("availability_changes",), ("availability",), _availability),
)
BY_NAME = {action.name: action for action in ACTIONS}


def has(plan: dict[str, Any] | None, name: str) -> bool:
    """The checked plan does this when it is accepted."""
    return any((plan or {}).get(key) for key in BY_NAME[name].plan)


def in_plan(plan: dict[str, Any] | None) -> list[Action]:
    return [action for action in ACTIONS if has(plan, action.name)]


def ordinary(plan: dict[str, Any] | None) -> list[Action]:
    """What "Zatwierdź zmiany" saves."""
    return [action for action in in_plan(plan) if not action.button]


def to_confirm(plan: dict[str, Any] | None) -> list[tuple[Action, dict[str, Any]]]:
    """The entries with buttons of their own, confirmed ones too."""
    return [(action, entry) for action in in_plan(plan) if action.button for entry in plan[action.plan[0]]]


def entry_numbered(plan: dict[str, Any] | None, number: int) -> dict[str, Any] | None:
    """The sensitive entry with this number, before anything is locked."""
    return next((entry for _, entry in to_confirm(plan) if entry.get("number") == number), None)


def numbered(plan: dict[str, Any]) -> dict[str, Any]:
    for number, (_, entry) in enumerate(to_confirm(plan), start=1):
        entry["number"] = number
    return plan


def asked_for(answer: Any) -> bool:
    """The model's answer (of either part) proposes at least one change."""
    given = (getattr(answer, name, None) for action in ACTIONS for name in action.answers)
    return any(value and value != "no" for value in given)


def outside_agreements(plan: dict[str, Any] | None) -> bool:
    """Nothing in the plan depends on the agreements of a period, so publishing that period's schedule does not close
    it. Each of these is checked against the data itself when it is saved. Arranging again does depend on them, a first
    schedule does not (docs/plan.md 36 and 80)."""
    found = in_plan(plan)
    again = has(plan, "arrange") and not plan["arrange"].get("first")
    return bool(found) and not again and not any(action.in_agreements for action in found)


def save(saving: Saving) -> None:
    """ "Zatwierdź zmiany": everything but the sensitive entries."""
    for action in ordinary(saving.plan):
        action.save(saving)


def confirm(saving: Saving, number: int) -> None:
    """The button of one sensitive entry: saves only this one, as long as it is still true."""
    found = next(((action, entry) for action, entry in to_confirm(saving.plan) if entry["number"] == number), None)
    if found is None:
        raise HttpError(404, "Nie znaleziono tej zmiany w planie.")
    action, saving.entry = found
    if saving.entry["confirmed_at"]:
        raise HttpError(409, "Ta zmiana jest już zapisana.")
    action.save(saving)
    saving.entry["confirmed_at"] = timezone.now().isoformat()
