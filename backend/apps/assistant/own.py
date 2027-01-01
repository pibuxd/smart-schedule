"""A manager who works on shifts writes about themselves in the manager's chat (docs/plan.md 100).

The assistant is told who writes, so "nie mogę w piątek" becomes an ordinary change of that person's availability.
Their own wish about the schedule is not an instruction of a manager, which would outrank everybody's requests: it is
passed on as the request of an employee, word for word, and saved through the function behind the employee's own chat
once the plan is accepted. The employee's part of the assistant reads it there; the two chats share no history.

The request's text is only ever a fragment of the manager's own message: the part that proposes it reads what other
people wrote, so nothing it words itself is saved.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from ninja.errors import HttpError

from apps.assistant import llm
from apps.deletions.words import span
from apps.scheduling.models import SchedulePeriod
from apps.staffing.models import EmployeeProfile
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location

CONTEXT = (
    "Pisze kierownik, który sam pracuje w tym lokalu na zmianach: {name}. „Ja”, „mnie”, „moja zmiana” w jego "
    "wiadomości to ta osoba (punkt 16)."
)
LINE = (
    "Wyślę Twoją własną prośbę jako pracownika: „{text}”. Trafi do Twojej rozmowy pracownika w „Kiedy mogę” "
    "({where}) i tam odczyta ją asystent. Liczy się tak samo jak prośby innych osób."
)
AFTER = "Twoja prośba jest wysłana. Odpowiedź asystenta zobaczysz w „Kiedy mogę”, w rozmowie z asystentem."
NOT_A_WORKER = "Nie pracujesz w tym lokalu na zmianach, więc nie ma tu Twoich próśb jako pracownika."
LEFT_OUT = "Twojej własnej prośby jako pracownika nie ma w tym planie. Napisz ją w osobnej wiadomości."
CHANGED = "Nie pracujesz już w tym lokalu na zmianach albo coś się zmieniło od tej propozycji. Napisz jeszcze raz."

_PLAIN = str.maketrans("ąćęłńóśźż", "acelnoszz")


@dataclass
class Own:
    """The manager's own request in the plan, and the app's words about it."""

    entry: dict[str, Any] | None = None
    lines: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)  # never filled: this part leaves itself out, it blocks nothing
    rejected: bool = False


def profile_of(ctx: TenantContext | None, location: Location) -> EmployeeProfile | None:
    """The profile the writer works on shifts with in this location, or None. The Grafikomat team's hidden membership
    never has one."""
    if ctx is None or ctx.membership.hidden:
        return None
    profile = (
        EmployeeProfile.objects.for_company(location.company_id)
        .filter(membership=ctx.membership, removed_at__isnull=True, is_active=True)
        .select_related("membership__user")
        .first()
    )
    return profile if profile is not None and profile.works_in(location) else None


def context_line(ctx: TenantContext | None, location: Location) -> str:
    """Who writes, by the name on the list of people, when they work on shifts here; else ''."""
    from apps.assistant.services import _people

    profile = profile_of(ctx, location)
    if profile is None:
        return ""
    name = next((label for label, pk in _people(location).items() if pk == str(profile.pk)), "")
    return CONTEXT.format(name=name) if name else ""


def _plain(word: str) -> str:
    return word.casefold().translate(_PLAIN)


def as_written(wanted: str, message: str) -> str:
    """The fragment of the manager's message that `wanted` repeats, in the manager's own letters; '' when its words do
    not stand there one after another (letter case, Polish marks and punctuation aside), or it is a single word."""
    words = [_plain(word) for word in re.findall(r"\w+", wanted)]
    found = [(at.start(), at.end(), _plain(at.group())) for at in re.finditer(r"\w+", message)]
    if len(words) < 2:
        return ""
    for first in range(len(found) - len(words) + 1):
        last = first + len(words) - 1
        if [word for *_, word in found[first : last + 1]] == words:
            return message[found[first][0] : found[last][1]]
    return ""


def _month_words(month: date) -> str:
    from apps.assistant.tools import MONTH_NAMES

    return f"{MONTH_NAMES[month.month - 1]} {month.year}"


def check(
    ctx: TenantContext | None,
    location: Location,
    answer: llm.CommandPlan,
    message: str,
    period: SchedulePeriod | None,
    today: date,
    alone: bool,
) -> Own:
    """The manager's own request as a part of the plan. `message`: the manager's message (never longer than a request
    may be); `period`: the period of the agreements; `alone`: the answer proposes nothing else, so the whole message is
    the request."""
    from apps.assistant.services import chat_month

    out = Own()
    wanted = (answer.own_request or "").strip()
    if not wanted:
        return out
    profile = profile_of(ctx, location)
    if profile is None:
        out.notes.append(NOT_A_WORKER)
        return out
    text = as_written(wanted, message) or (message.strip() if alone else "")
    if not text:
        out.notes.append(LEFT_OUT)  # the rest of the plan stays
        return out
    collecting = (
        period is not None
        and period.status == SchedulePeriod.Status.COLLECTING
        and period.location_id in profile.location_ids()
    )
    month = None if collecting else chat_month(profile, today)
    where = f"okres {span(period.start, period.end)}" if collecting else _month_words(month)
    out.entry = {
        "text": text,
        "employee_id": str(profile.pk),
        "period_id": str(period.pk) if collecting else None,
        "month": month.isoformat() if month else None,
    }
    out.lines.append(LINE.format(where=where, text=text))
    return out


def apply(ctx: TenantContext, location: Location, plan: dict[str, Any]) -> None:
    """Send the accepted request the way the employee's own chat does: the same limits, the same refusal for a period
    that stopped collecting availability, and the assistant reads it in the worker."""
    from apps.availability.api import send_request

    entry = plan["own_request"]
    profile = profile_of(ctx, location)
    if profile is None or str(profile.pk) != entry["employee_id"]:
        raise HttpError(409, CHANGED)
    month = date.fromisoformat(entry["month"]) if entry.get("month") else None
    send_request(ctx, profile, entry["text"], entry.get("period_id"), month)
