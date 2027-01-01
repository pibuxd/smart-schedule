"""Hourly rates from the chat (docs/plan.md 93): a position's rate and a person's own rate on a position, from a day on.

The part of the assistant that prepares them (`llm.plan_people`) reads only what the manager wrote and the names of
positions and people. Here the app decides: who is meant, the amount that counts now and the new one, which earlier
shifts the rate reaches and by how much their pay changes. An amount, a person and a position count only when they
stand in the manager's own words (`written`); else the app asks. Each rate is an entry with a button of its own
(`actions.sensitive_entry`) and is saved by the functions of the screens (`pay.rates`).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.db.models import F, Q
from ninja.errors import HttpError

from apps.assistant import llm, readings, written
from apps.history.pay import money
from apps.pay import rates as saving
from apps.pay.models import PersonalRate, PositionRate
from apps.pay.services import Pay, PayRules, Steps, step_on
from apps.scheduling.models import Assignment, ScheduleVersion
from apps.staffing.models import EmployeeProfile, Position, works_in_q
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location
from apps.tenancy.people_list import _match, fold
from apps.worktime.services import worked_hours

logger = logging.getLogger(__name__)
MAX_DAYS_AWAY = 366
WHEN = (
    "Od którego dnia ma się liczyć nowa stawka? Napisz dzień, np. „od 1 lutego”, albo „od początku”, jeśli ma objąć "
    "także zmiany, które już były."
)
WHICH_POSITION = "Na którym stanowisku ma się zmienić stawka? Stanowiska w tym lokalu: {names}."
AMOUNT_IN_DIGITS = (
    "Nie widzę tej kwoty w Twojej wiadomości. Napisz stawkę cyframi, w złotych za godzinę, np. „{example}”."
)
NAME_THE_PERSON = "Nie widzę w Twojej wiadomości, o którą osobę chodzi. Napisz jej imię i nazwisko."
NAME_THE_POSITION = "Nie widzę w Twojej wiadomości, o które stanowisko chodzi. Napisz jego nazwę."
STALE = "Ta stawka zmieniła się od czasu tej propozycji."
GONE = "Tego stanowiska albo tej osoby nie ma już w lokalu."
FAR = "Stawkę od dnia odległego o ponad rok ustaw w „Ustawieniach lokalu”, w części „Stanowiska i stawki”."
NO_BASE = "{who} nie ma jeszcze stawki, więc nie ma do czego dodać ani od czego odjąć. Napisz całą kwotę."
ONLY_MANAGER = "Stawki zmienia tylko kierownik tego lokalu."
TOO_MANY = "Naraz zmieniam najwyżej {limit} stawek. Resztę napisz w następnej wiadomości."
NOT_YET = "Stawkę i dodatki stanowiska „{name}” ustawisz, gdy już będzie: zatwierdź ten plan i napisz je jeszcze raz."


def not_yet(name: str, adding: frozenset[str], out: Changes) -> bool:
    """The position is only being added by this plan: say so instead of refusing the plan."""
    if fold(" ".join(name.split())) not in adding:
        return False
    note = NOT_YET.format(name=" ".join(name.split())[:60])
    if note not in out.notes:
        out.notes.append(note)
    return True


@dataclass
class Changes:
    """The plan's rates and its words about them."""

    entries: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    already: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    question: str = ""
    rejected: bool = False

    def refuse(self, text: str) -> None:
        if text not in self.reasons:
            self.reasons.append(text)
        self.rejected = True


def is_ours(question: str | None) -> bool:
    """The question is one this module asks, so the next message answers it ("od początku")."""
    starts = (WHEN, NAME_THE_PERSON, NAME_THE_POSITION, WHICH_POSITION.split("{")[0], AMOUNT_IN_DIGITS.split("{")[0])
    return bool(question) and question.startswith(starts)


def _positions(location: Location) -> dict[str, Position]:
    rows = Position.objects.for_company(location.company_id).filter(location=location, removed_at__isnull=True)
    return {position.name: position for position in rows.order_by("name")}


def _people(location: Location) -> dict[str, EmployeeProfile]:
    """label -> profile of everyone who works in the location (switched-off people have rates too)."""
    profiles = list(
        EmployeeProfile.objects.for_company(location.company_id)
        .filter(works_in_q(location), removed_at__isnull=True)
        .select_related("membership__user")
        .prefetch_related("positions")
    )
    by_id = {str(p.pk): p for p in profiles}
    labels = readings.labels((str(p.pk), p.membership.user.first_name, p.membership.user.last_name) for p in profiles)
    return {label: by_id[pk] for label, pk in labels.items()}


def context_lines(location: Location) -> list[str]:
    """What the part for rates needs to name a position and a person. No rates: the app finds them itself."""
    positions = _positions(location)
    here = {position.pk for position in positions.values()}
    people = [
        f"{label} ({', '.join(sorted(p.name for p in profile.positions.all() if p.pk in here)) or 'bez stanowiska'})"
        for label, profile in _people(location).items()
    ]
    return [
        f"Lokal, z którego jest rozmowa: {location.name}.",
        f"Stanowiska: {', '.join(positions) or 'brak'}.",
        f"Osoby (w nawiasie stanowiska): {'; '.join(people) or 'brak'}.",
    ]


def _since(value: str, today: date) -> tuple[bool, date | None, str]:
    """(whether a day was given, the day or None for "from the start", why it cannot be used)."""
    value = (value or "").strip().casefold()
    if not value:
        return False, None, ""
    if value == "start":
        return True, None, ""
    day = readings._parse_date(value)
    if day is None:
        return False, None, ""
    if abs((day - today).days) > MAX_DAYS_AWAY:
        return True, day, FAR
    return True, day, ""


def _steps(position: Position, employee: EmployeeProfile | None) -> Steps:
    rows = (
        PersonalRate.objects.for_company(position.company_id).filter(employee=employee)
        if employee
        else PositionRate.objects.for_company(position.company_id)
    )
    first = F("valid_from").asc(nulls_first=True)
    return list(rows.filter(position=position).order_by(first).values_list("valid_from", "hourly_rate"))


def counts_on(steps: Steps, since: date | None) -> Decimal | None:
    """The amount of the step that counts on the day (None: from the start), or None without one."""
    if since is None:
        return next((rate for day, rate in steps if day is None), None)
    step = step_on(steps, since)
    return step[1] if step is not None else None


def _with_step(steps: Steps, since: date | None, rate: Decimal | None) -> Steps:
    kept = [step for step in steps if step[0] != since]
    return sorted([*kept, (since, rate)], key=lambda step: (step[0] is not None, step[0] or date.min))


def _short(day: date) -> str:
    return f"{day:%d.%m.%Y}"


def _since_words(since: date | None) -> str:
    return f"od {_short(since)}" if since else "od początku"


def effect(
    position: Position, employee: EmployeeProfile | None, since: date | None, rate: Decimal | None, today: date
) -> tuple[int, Decimal]:
    """(how many shifts that have already been get another pay, by how many złoty together): the same hours and rules
    as the report, with the new step only in memory. Nothing is saved."""
    if since is not None and since > today:
        return 0, Decimal(0)
    rows = list(
        Assignment.objects.for_company(position.company_id)
        .filter(
            Q(shift__date__gte=since) if since else Q(),
            *([Q(employee=employee)] if employee else []),
            shift__version__status=ScheduleVersion.Status.PUBLISHED,
            shift__position=position,
            shift__date__lte=today,
            employee__isnull=False,
        )
        .select_related("shift__version", "shift__position", "shift__location")
    )
    if not rows:
        return 0, Decimal(0)
    worked = worked_hours(rows)

    def amounts(rules: PayRules) -> dict:
        result = {}
        for assignment in rows:
            pay = Pay()
            rules.add(pay, assignment, worked[assignment.pk])
            result[assignment.pk] = Decimal(str(pay.amount)) if pay.amount is not None else None
        return result

    rules = PayRules(rows)
    before = amounts(rules)
    if employee:
        key = (employee.pk, position.pk)
        rules.personal_steps[key] = _with_step(rules.personal_steps.get(key, []), since, rate)
    else:
        rules.position_steps[position.pk] = _with_step(rules.position_steps.get(position.pk, []), since, rate)
    after = amounts(rules)
    changed = [pk for pk in before if before[pk] != after[pk]]
    return len(changed), sum(((after[pk] or Decimal(0)) - (before[pk] or Decimal(0)) for pk in changed), Decimal(0))


def _shifts_word(count: int) -> str:
    if count == 1:
        return "1 zmianę, która już była"
    few = count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14)
    return f"{count} {'zmiany' if few else 'zmian'}, które już były"


def _signed(value: Decimal) -> str:
    return f"{'+' if value >= 0 else '−'}{money(abs(value))}"


def _line(position: Position, label: str, since: date | None) -> str:
    """What changes; the amounts stand right under it ("Teraz: … Po zmianie: …")."""
    if label:
        return f"Własna stawka za godzinę: {label}, {position.name}, {_since_words(since)}."
    return f"Stawka za godzinę na stanowisku {position.name}, {_since_words(since)}."


def check(
    ctx: TenantContext | None,
    location: Location,
    answer: llm.PeoplePlan | None,
    said: list[str],
    today: date,
    answering: bool = False,
    adding: frozenset[str] = frozenset(),
) -> Changes:
    """The rates the plan proposes, each as an entry to confirm on its own. `said`: the manager's own messages, this
    one first; an amount, a person or a position that is not in them is asked about instead of proposed.
    `answering`: the message answers a question about a rate (`is_ours`). `adding`: positions the same plan adds."""
    from apps.assistant.actions import MAX_SENSITIVE, sensitive_entry

    out = Changes()
    rows = answer.rate_changes if answer else []
    if not rows:
        return out
    if ctx is None or not ctx.managed_locations().filter(pk=location.pk).exists():
        out.refuse(ONLY_MANAGER)
        return out
    positions, people = _positions(location), _people(location)
    seen: set[tuple] = set()
    # What is missing or wrong in a message about pay is asked for or said. In any other message nobody asked for a
    # rate, so one that cannot be saved as it stands came from somewhere else and is left out without a word.
    asked = answering or written.about_pay(said[0] if said else "")

    def missing(question: str) -> None:
        if asked:
            out.question = question
        else:
            logger.warning("a rate that the manager's message did not ask for was left out")

    def refuse(reason: str) -> None:
        if asked:
            out.refuse(reason)
        else:
            logger.warning("a rate that the manager's message did not ask for was left out")

    for row in rows:
        if len(out.entries) == MAX_SENSITIVE:
            out.notes.append(TOO_MANY.format(limit=MAX_SENSITIVE))
            break
        label, profile = "", None
        if row.person.strip():
            found = readings.find_person(row.person, {name: name for name in people})
            if found is None:
                refuse(f"Nie znam osoby „{row.person.strip()[:80]}” w tym lokalu albo pasuje do niej kilka osób.")
                continue
            label, profile = found, people[found]
            if not written.names_person(label, said):
                missing(NAME_THE_PERSON)
                continue
        position = _match(row.position, positions) if row.position.strip() else None
        here = [p for p in profile.positions.all() if p.pk in {x.pk for x in positions.values()}] if profile else []
        if position is None and profile is not None and len(here) == 1 and not row.position.strip():
            position = here[0]  # the person's only position here: nothing else can be meant
        elif position is None:
            if not_yet(row.position, adding, out):
                pass
            elif row.position.strip():
                refuse(f"Nie ma stanowiska „{row.position.strip()[:60]}” w tym lokalu.")
            else:
                missing(WHICH_POSITION.format(names=", ".join(sorted(p.name for p in here) or positions)))
            continue
        elif not written.names_thing(position.name, said) and not (profile is not None and here == [position]):
            missing(NAME_THE_POSITION)
            continue
        if profile is not None and position not in here:
            refuse(f"{label}: {saving.NOT_THEIR_POSITION}")
            continue
        given, since, problem = _since(row.since, today)
        if problem:
            refuse(problem)
            continue
        if not given:
            missing(WHEN)
            continue
        steps = _steps(position, profile)
        now = counts_on(steps, since)
        base = now if now is not None or profile is None else counts_on(_steps(position, None), since)
        who = f"{label} ({position.name})" if label else f"Stanowisko {position.name}"
        if row.how == "none":
            new = None
        else:
            try:
                amount = saving.rate(row.amount)
            except (HttpError, ArithmeticError, ValueError):
                amount = None
            if amount is None:
                refuse(saving.BAD_RATE)
                continue
            if not written.has_amount(amount, said):
                missing(AMOUNT_IN_DIGITS.format(example="34 zł" if row.how == "set" else "o 2 zł więcej"))
                continue
            if row.how == "set":
                new = amount
            elif base is None:
                refuse(NO_BASE.format(who=who))
                continue
            else:
                new = base + amount if row.how == "more" else base - amount
                if not Decimal("0.01") <= new <= saving.MAX_AMOUNT:
                    refuse(saving.BAD_RATE)
                    continue
        key = (position.pk, profile.pk if profile else None, since)
        if key in seen:
            refuse(f"{who}: ta sama stawka jest w poleceniu dwa razy. Napisz ją raz.")
            continue
        seen.add(key)
        nothing = "taka jak na stanowisku" if profile else "bez stawki"
        was_words, new_words = (money(value) if value is not None else nothing for value in (now, new))
        if now == new:
            out.already.append(f"{who}: {new_words} {_since_words(since)}")
            continue
        line = _line(position, label, since)
        later = min((day for day, _ in steps if day is not None and (since is None or day > since)), default=None)
        if later is not None:
            until = _short(later - timedelta(days=1))
            line += f" Od {_short(later)} liczy się już inna stawka, więc ta obejmie dni do {until}."
        count, difference = effect(position, profile, since, new, today)
        if count:
            line += f" Obejmie też {_shifts_word(count)}: wypłaty za nie zmienią się razem o {_signed(difference)}."
        out.entries.append(
            sensitive_entry(
                line,
                before=was_words,
                after=new_words,
                position_id=str(position.pk),
                employee_id=str(profile.pk) if profile else None,
                since=since.isoformat() if since else None,
                rate=str(new) if new is not None else None,
                was=str(now) if now is not None else None,
            )
        )
    if out.question or out.rejected:
        out.entries = []
    return out


def apply(ctx: TenantContext, location: Location, entry: dict[str, Any]) -> None:
    """Save one confirmed rate as the screen would, or refuse with 409 when it is no longer what the manager saw."""
    ctx.require_manager_of(location)
    ctx.require_writable()
    position = ctx.qs(Position).filter(pk=entry["position_id"], location=location, removed_at__isnull=True).first()
    profile = None
    if entry.get("employee_id"):
        profile = (
            ctx.qs(EmployeeProfile)
            .filter(works_in_q(location), pk=entry["employee_id"], removed_at__isnull=True, positions=position)
            .first()
        )
    if position is None or (entry.get("employee_id") and profile is None):
        raise HttpError(409, f"{GONE} Napisz polecenie jeszcze raz.")
    since = date.fromisoformat(entry["since"]) if entry.get("since") else None
    rate = Decimal(entry["rate"]) if entry.get("rate") is not None else None
    was = Decimal(entry["was"]) if entry.get("was") is not None else None
    # The same lock as the saving takes: the amount read here is the one it replaces.
    ctx.qs(Position).select_for_update(no_key=True).get(pk=position.pk)
    if counts_on(_steps(position, profile), since) != was:
        raise HttpError(409, f"{STALE} Napisz polecenie jeszcze raz.")
    if profile is not None:
        saving.set_personal_rate(ctx, profile, position, rate, since)
    else:
        saving.set_position_rate(ctx, position, rate, since)
