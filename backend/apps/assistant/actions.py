"""Everything a plan of the manager's assistant can do, in one list (docs/plan.md 88).

An `Action` names the part of the assistant that may propose it, the fields of the model's answer that ask for it, the
keys of the checked plan (`AssistantCommand.plan`) that hold it, and the function that saves it. Whether a plan has
anything to accept, what the screens say and the order of saving all come from `ACTIONS`, so a new action is a row here
and a module with its `check` and `apply`.

The two parts (`Part`): `everyday` answers questions and prepares changes of the schedule and of a period; `settings`
prepares settings of the company's locations (rules for good, closed days, the staffing of a date). Each part's answer
schema has only its own fields, so the everyday part cannot express a change of settings, whatever a message says.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from apps.assistant import calendars, claims, collecting, companywide, location_days, reminders, services, shifts
from apps.assistant.models import AssistantCommand
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location


class Part(StrEnum):
    EVERYDAY = "everyday"
    SETTINGS = "settings"


@dataclass
class Saving:
    """One accepted plan while it is being saved, inside the transaction of `services.apply_command`."""

    ctx: TenantContext
    command: AssistantCommand  # locked
    location: Location  # locked
    plan: dict[str, Any]
    notes: list[str] = field(default_factory=list)  # what could not be saved as planned, for the manager


@dataclass(frozen=True)
class Action:
    name: str
    answers: tuple[str, ...]
    plan: tuple[str, ...]
    save: Callable[[Saving], None]
    part: Part = Part.EVERYDAY
    # Saved in the agreements of a period, so publishing that period closes the plan.
    in_agreements: bool = False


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
    Action("reminder", ("remind_availability",), ("reminder",), lambda s: reminders.apply(s.ctx, s.location, s.plan)),
    Action("ask", ("ask_availability",), ("ask",), lambda s: collecting.apply(s.ctx, s.location, s.plan)),
    Action("claims", ("claim_decisions",), ("claims",), lambda s: claims.apply(s.ctx, s.location, s.plan)),
    # Last, because it locks people.
    Action("availability", ("availability_changes",), ("availability",), _availability),
)
BY_NAME = {action.name: action for action in ACTIONS}


def has(plan: dict[str, Any] | None, name: str) -> bool:
    """The checked plan does this when it is accepted."""
    return any((plan or {}).get(key) for key in BY_NAME[name].plan)


def in_plan(plan: dict[str, Any] | None) -> list[Action]:
    return [action for action in ACTIONS if has(plan, action.name)]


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
    for action in in_plan(saving.plan):
        action.save(saving)
