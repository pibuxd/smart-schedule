"""The manager's chat reminds people about their availability ("przypomnij tym, co nie wysłali", docs/plan.md 77).

`check` (worker) picks the period and the people; `apply` (the manager accepted the plan) sends the same in-app notice
as the button "Przypomnij" (`scheduling.asking`), only to the plan's people who still have not finished.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from ninja.errors import HttpError

from apps.assistant import readings, services
from apps.scheduling import asking
from apps.scheduling.models import SchedulePeriod
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location

# What the model writes for "everyone who has not sent it".
EVERYONE = "*"
SENT_NOTE = "Przypomnienie wyślę od razu po zatwierdzeniu. To powiadomienie w Grafikomacie, nie SMS."
NOBODY_COLLECTS = "Ten lokal nie zbiera teraz dyspozycji, więc nie ma o czym przypominać."
NOT_ASKED = (
    "O dyspozycje na okres {label} jeszcze nie było prośby, a pierwsza idzie do wszystkich. Napisz „poproś "
    "o dyspozycje”, a ją przygotuję."
)
ALL_SENT = "wszyscy wysłali już dyspozycje na okres {label}"
NOT_ACCEPTED = (
    "Bez przypomnienia, bo nie przyjęli jeszcze zaproszenia i nie mają gdzie go przeczytać: {names}. Powiedz im o tym "
    "osobiście."
)
MAX_LISTED = 12


@dataclass
class Reminder:
    """What the plan does about reminding people: whom about which period, and the plan's words about it."""

    entry: dict[str, Any] | None = None
    lines: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    already: list[str] = field(default_factory=list)
    rejected: bool = False

    def refuse(self, text: str) -> None:
        self.notes.append(text)
        self.reasons.append(text)
        self.rejected = True


def check(
    ctx: TenantContext,
    location: Location,
    wanted: list[str],
    people: dict[str, str],
    today: date,
    periods: list[SchedulePeriod | None],
) -> Reminder:
    """`wanted`: the names the manager gave, or `EVERYONE`. `periods`: on the manager's screen, then of the agreements;
    without one of them that collects availability, the nearest that does."""
    result = Reminder()
    if not wanted:
        return result
    waiting = list(
        ctx.qs(SchedulePeriod)
        .filter(location=location, status=SchedulePeriod.Status.COLLECTING, end__gte=today)
        .select_related("location")
        .order_by("start")
    )
    near = [p.pk for p in periods if p is not None]
    waiting.sort(key=lambda p: near.index(p.pk) if p.pk in near else len(near))
    if not waiting:
        result.refuse(NOBODY_COLLECTS)
        return result
    period = next((p for p in waiting if p.availability_requested_at is not None), None)
    if period is None:  # the names of some people; for everyone it would be the first request (`collecting`)
        result.refuse(NOT_ASKED.format(label=services._period_label(waiting[0])))
        return result
    label = services._period_label(period)
    missing = {
        str(pk): phone == ""
        for pk, phone in asking.people_asked(ctx, period, only_missing=True).values_list(
            "pk", "membership__user__invited_phone"
        )
    }
    names = {pid: name for name, pid in people.items()}
    if EVERYONE in wanted:
        chosen = [pid for pid in names if pid in missing]
        if not chosen:
            result.already.append(ALL_SENT.format(label=label))
            return result
    else:
        chosen = []
        for name in wanted:
            employee = readings.find_person(name, people)
            if employee is None:
                result.refuse(services._unknown_person(name, people))
            elif employee not in missing:
                result.already.append(f"{names[employee]} ma już wysłane dyspozycje na okres {label}")
            elif employee not in chosen:
                chosen.append(employee)
    if result.rejected or not chosen:
        return result
    unreachable = [names[pid] for pid in chosen if not missing[pid]]
    chosen = [pid for pid in chosen if missing[pid]]
    if unreachable:
        words = NOT_ACCEPTED.format(names=listed(unreachable))
        if not chosen:
            result.refuse(words)
            return result
        result.notes.append(words)
    result.entry = {"period_id": str(period.pk), "employees": chosen}
    result.lines.append(
        f"Przypomnę o dyspozycjach na okres {label} (termin {period.deadline:%d.%m}): "
        f"{listed([names[pid] for pid in chosen])}."
    )
    result.notes.insert(0, SENT_NOTE)
    return result


def listed(names: list[str]) -> str:
    more = f" i {len(names) - MAX_LISTED} innych" if len(names) > MAX_LISTED else ""
    return ", ".join(names[:MAX_LISTED]) + more


def apply(ctx: TenantContext, location: Location, plan: dict[str, Any]) -> None:
    """Send the accepted reminder (inside the caller's transaction). Whoever has sent their availability meanwhile gets
    none; a period that is arranged by now refuses the plan."""
    entry = plan.get("reminder")
    if not entry:
        return
    try:
        period = ctx.qs(SchedulePeriod).filter(pk=entry["period_id"], location=location).first()
        if period is None:
            raise HttpError(409, "Okresu z tego planu już nie ma.")
        asking.ask(ctx, period, only_missing=True, among=entry["employees"])
    except HttpError as exc:
        raise HttpError(409, f"{exc.message} {services.NOTHING_SAVED}") from exc
