"""The manager's chat asks for availability for the first time ("poproś o dyspozycje na luty", docs/plan.md 80).

`check` (worker) picks the period, or the dates of a new one, and the deadline; `apply` (the manager accepted the plan)
adds the period when needed and sends the same request as the button "Poproś o dyspozycje" (`scheduling.asking`).
Whoever is asked about a period already asked about gets a reminder instead (`reminders`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from ninja.errors import HttpError

from apps.assistant import calendars, llm, readings, reminders, services
from apps.scheduling import asking
from apps.scheduling.models import SchedulePeriod
from apps.scheduling.periods import add_period, check_dates, check_deadline, month_end, move_deadline, next_dates
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location

SENT_NOTE = "Prośbę wyślę od razu po zatwierdzeniu. To powiadomienie w Grafikomacie, nie SMS."
ASKED_BEFORE = (
    "Prośba o dyspozycje na okres {label} już poszła, więc przypomnę tylko osobom, które ich nie wysłały. Gdy chodzi "
    "o inny miesiąc, napisz, o jaki."
)
REMINDS_REPLY = "Proponuję przypomnieć o dyspozycjach tym, którzy ich nie wysłali."
ARRANGED = "Grafik na okres {label} jest już ułożony, więc nie zbieramy na niego dyspozycji."
BAD_DATES = (
    "Te dni już się zaczęły albo minęły. Daty takiego okresu ustawisz w zakładce „Dyspozycje” przyciskiem „Nowy okres "
    "grafiku”."
)
NOBODY = "Nie ma kto dostać prośby: w tym lokalu nie ma jeszcze pracowników, którzy przyjęli zaproszenie."
NOT_ACCEPTED = (
    "Bez prośby, bo nie przyjęli jeszcze zaproszenia i nie mają gdzie jej przeczytać: {names}. Powiedz im o tym "
    "osobiście."
)
ARRANGE_LATER = (
    "Grafiku na ten okres jeszcze nie ułożę, bo dopiero prosisz o dyspozycje. Gdy je wyślą, napisz „ułóż grafik”."
)
USUAL_DEADLINE = "Do kiedy mają wysłać dyspozycje na okres {label}? Zwykły termin ({deadline:%d.%m}) już minął."
PAST_DEADLINE = "Termin {deadline:%d.%m.%Y} już minął. Do kiedy mają wysłać dyspozycje na okres {label}?"
LATE_DEADLINE = (
    "Termin może być najpóźniej w pierwszym dniu okresu, czyli {start:%d.%m}. Do kiedy mają wysłać dyspozycje na okres "
    "{label}?"
)
DEADLINE_SAID = re.compile(r"\b(?:do|termin\w*|przed)\b", re.I)


@dataclass
class Asking:
    """What the plan does about asking for availability, and the plan's words about it. `period`: the one meant, for
    a reminder when it was asked about before (`remind`)."""

    entry: dict[str, Any] | None = None
    period: SchedulePeriod | None = None
    remind: bool = False
    question: str = ""
    lines: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    rejected: bool = False

    def refuse(self, text: str) -> None:
        self.notes.append(text)
        self.reasons.append(text)
        self.rejected = True


def check(
    ctx: TenantContext,
    location: Location,
    wanted: list[llm.AvailabilityToAsk],
    reminding: list[str],
    people: dict[str, str],
    text: str,
    today: date,
    screen: SchedulePeriod | None,
) -> Asking:
    """`reminding`: the names of a reminder. For everyone and about a period nobody was asked about, it is the first
    request. `screen`: the period on the manager's screen."""
    result = Asking()
    everyone = reminders.EVERYONE in reminding
    if not wanted and not reminding:
        return result
    asked = wanted[0] if wanted else llm.AvailabilityToAsk(start="", end="", deadline="")
    span = _span(asked, text, today)
    periods = list(ctx.qs(SchedulePeriod).filter(location=location, end__gte=today).select_related("location"))
    if span is not None:
        over = [p for p in periods if p.start <= span[1] and p.end >= span[0]]
        result.period = max(over, key=lambda p: min(p.end, span[1]) - max(p.start, span[0]), default=None)
    else:
        result.period = _without_dates(periods, screen, remind=not wanted)
    period = result.period
    if not wanted and (not everyone or period is None or period.availability_requested_at is not None):
        return result  # an ordinary reminder
    if period is not None and period.status != SchedulePeriod.Status.COLLECTING:
        result.refuse(ARRANGED.format(label=services._period_label(period)))
        return result
    if period is not None and period.availability_requested_at is not None:
        result.remind = True
        result.notes.append(ASKED_BEFORE.format(label=services._period_label(period)))
        return result
    if period is None:
        start, end = span or next_dates(location, today)
        if start <= today:
            result.refuse(BAD_DATES)
            return result
        try:
            check_dates(start, end)
        except HttpError as exc:
            result.refuse(exc.message)
            return result
        period = SchedulePeriod(company=ctx.company, location=location, start=start, end=end)
    _propose(ctx, result, period, _deadline(asked, text), people, today)
    return result


def _span(asked: llm.AvailabilityToAsk, text: str, today: date) -> tuple[date, date] | None:
    """The days the manager means: the model's, unless one month is written and they are not in it."""
    start, end = readings._parse_date(asked.start), readings._parse_date(asked.end)
    span = (start, end or month_end(start)) if start is not None else None
    months = calendars.months_asked(text)
    if len(months) == 1:
        [month] = months
        if span is None or not span[0].month == span[1].month == month:
            first = date(today.year + (month < today.month), month, 1)
            return first, month_end(first)
    return span


def _without_dates(
    periods: list[SchedulePeriod], screen: SchedulePeriod | None, *, remind: bool
) -> SchedulePeriod | None:
    """The period of "poproś o dyspozycje" alone: the one on the screen, else the nearest nobody was asked about; when
    all were asked, the last of them. A reminder starts with those that were asked."""
    waiting = [p for p in periods if p.status == SchedulePeriod.Status.COLLECTING]
    waiting.sort(key=lambda p: (p.start, str(p.pk)))
    if screen is not None and screen in waiting:
        return next(p for p in waiting if p == screen)
    silent = [p for p in waiting if p.availability_requested_at is None]
    if remind:
        return None if len(silent) < len(waiting) else next(iter(silent), None)
    return next(iter(silent), None) or next(reversed(waiting), None)


def _deadline(asked: llm.AvailabilityToAsk, text: str) -> date | None:
    return readings._parse_date(asked.deadline) if DEADLINE_SAID.search(text) else None


def _propose(
    ctx: TenantContext, result: Asking, period: SchedulePeriod, said: date | None, people: dict[str, str], today: date
) -> None:
    label, deadline = services._period_label(period), said or period.deadline
    if deadline < today:
        words = PAST_DEADLINE if said else USUAL_DEADLINE
        result.question = words.format(label=label, deadline=deadline)
        return
    if deadline > period.start:
        result.question = LATE_DEADLINE.format(label=label, start=period.start)
        return
    try:
        check_deadline(deadline, period.start)
    except HttpError as exc:
        result.refuse(exc.message)
        return
    names = {pid: name for name, pid in people.items()}
    rows = asking.people_asked(ctx, period).values_list("pk", "membership__user__invited_phone")
    accepted = {str(pk): phone == "" for pk, phone in rows}
    count = sum(accepted.values())
    if not count:
        result.refuse(NOBODY)
        return
    result.entry = {
        "period_id": str(period.pk) if not period._state.adding else None,
        "start": period.start.isoformat(),
        "end": period.end.isoformat(),
        "deadline": deadline.isoformat(),
    }
    what = (
        f"Dodam nowy okres grafiku {label} i poproszę o dyspozycje"
        if period._state.adding
        else f"Poproszę o dyspozycje na okres {label}"
    )
    result.lines.append(f"{what}, termin {deadline:%d.%m}. Prośbę {get_it(count)}.")
    result.notes.append(SENT_NOTE)
    if unreachable := [name for pid, name in names.items() if accepted.get(pid) is False]:
        result.notes.append(NOT_ACCEPTED.format(names=reminders.listed(unreachable)))


def get_it(count: int) -> str:
    """ "dostaną 3 osoby", "dostanie 12 osób"."""
    people = readings._plural(count, "osoba", "osoby", "osób")
    return f"{'dostaną' if people.endswith('osoby') else 'dostanie'} {people}"


def without_the_request(reply: str) -> str:
    """The model's answer about a request that became a reminder: its sentences about asking people go."""
    kept = [x for x in readings.sentences(reply) if not re.search(r"\b(?:popro[sś]|prośb)", x, re.I)]
    return " ".join([*kept, REMINDS_REPLY])


def apply(ctx: TenantContext, location: Location, plan: dict[str, Any]) -> None:
    """Send the accepted request (inside the caller's transaction, after the plan's agreements, so they join the
    period). A period asked about, arranged or removed meanwhile refuses the plan."""
    entry = plan.get("ask")
    if not entry:
        return
    start, end, deadline = (date.fromisoformat(entry[key]) for key in ("start", "end", "deadline"))
    try:
        if entry["period_id"] is None:
            period = add_period(ctx, location, start, end, deadline)
        else:
            period = ctx.qs(SchedulePeriod).filter(pk=entry["period_id"], location=location).first()
            if period is None:
                raise HttpError(409, "Okresu z tego planu już nie ma.")
            if period.availability_requested_at is not None:
                raise HttpError(409, "O dyspozycje na ten okres ktoś już poprosił.")
            move_deadline(period, deadline)
        asking.ask(ctx, period)
    except HttpError as exc:
        raise HttpError(409, f"{exc.message} {services.NOTHING_SAVED}") from exc
