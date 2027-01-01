"""Supplements to the rates from the chat (docs/plan.md 93): a new one, a change from a day on, the end of one.

The same part of the assistant as for rates prepares them and the same rule holds: the number, the hours, the days
and the positions count only when they stand in the manager's own words (`written`), else the app asks. Each change
is an entry with a button of its own, tried out with the screens' functions (`pay.supplements`) in a transaction that
is undone, so the entry says the terms as they will be and by how much pay already counted changes.
"""

from __future__ import annotations

import logging
import re
from datetime import date, time
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from django.db import transaction
from django.db.models import Q
from ninja.errors import HttpError

from apps.assistant import llm, rates, readings, written
from apps.assistant.rates import Changes
from apps.history import pay as history
from apps.pay import supplements as saving
from apps.pay.models import PaySupplement
from apps.pay.services import Pay, PayRules
from apps.scheduling.models import Assignment, ScheduleVersion
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location
from apps.tenancy.people_list import _match, fold
from apps.worktime.services import worked_hours

logger = logging.getLogger(__name__)
ADD, CHANGE, END = "add", "change", "end"
BUTTONS = {ADD: "Dodaj dodatek", CHANGE: "Zmień dodatek", END: "Zakończ dodatek"}
WHEN = {
    ADD: "Od którego dnia ma się liczyć dodatek? Napisz dzień, np. „od 1 lutego”, albo „od początku”, jeśli ma objąć "
    "także zmiany, które już były.",
    CHANGE: "Od którego dnia ma się liczyć zmiana dodatku? Napisz dzień, np. „od 1 lutego”.",
    END: "Od którego dnia dodatek ma się już nie liczyć? Napisz dzień, np. „od 1 lutego”.",
}
HOURS = "W jakich godzinach ma się liczyć dodatek? Napisz je, np. „od 22:00 do 6:00” albo „cały dzień”."
WHICH = "Którego dodatku dotyczy zmiana? Dodatki w tym lokalu: {names}."
VALUE_IN_DIGITS = "Nie widzę tej liczby w Twojej wiadomości. Napisz dodatek cyframi, np. „8 zł za godzinę” albo „50%”."
ZLOTY_OR_PERCENT = (
    "Czy dodatek ma być w złotych za godzinę, czy w procentach stawki? Napisz np. „8 zł za godzinę” albo „50%”."
)
WHICH_DAYS = "W które dni tygodnia ma się liczyć dodatek? Napisz je, np. „w soboty i niedziele”, albo „codziennie”."
ON_SCREEN = (
    "Usunąć dodatek całkiem albo zmienić go także za zmiany, które już były, możesz w „Ustawieniach lokalu”, w części "
    "„Dodatki do stawek”. Tu podaj dzień, od którego ma się liczyć zmiana."
)
SEVERAL = "Dodatków o nazwie „{name}” jest kilka: zmień go w „Ustawieniach lokalu”, w części „Dodatki do stawek”."
NONE_HERE = "W tym lokalu nie ma jeszcze żadnego dodatku."
STALE = "Ten dodatek zmienił się od czasu tej propozycji."
TOO_MANY = "Naraz zmieniam najwyżej {limit} dodatków. Resztę napisz w następnej wiadomości."
_EVERY_DAY = re.compile(r"\bcodzienn|\bka[zż]d\w+ dni|\bca[lł]\w* tydzie|\bwszystkie dni", re.I)
_WHOLE_DAY = re.compile(r"\bca[lł]\w* (?:dzie|dob|niedziel|sobot|[sś]wi)|\bprzez ca[lł]", re.I)
# The end of a supplement goes through `pay.removal`, like "Zakończ dodatek" on the screen (docs/plan.md 87).
CAN_UNDO = "Przez 24 godziny cofniesz to w „Usunięte”."


def is_ours(question: str | None) -> bool:
    starts = (*WHEN.values(), HOURS, WHICH.split("{")[0], VALUE_IN_DIGITS, ZLOTY_OR_PERCENT, WHICH_DAYS)
    return bool(question) and question.startswith(starts)


def _live(location: Location, today: date) -> list[PaySupplement]:
    """The supplements that still count today or later."""
    return list(
        PaySupplement.objects.for_company(location.company_id)
        .filter(Q(valid_until__isnull=True) | Q(valid_until__gte=today), location=location)
        .prefetch_related("positions")
        .order_by("name", "start_time")
    )


def context_lines(location: Location, today: date) -> list[str]:
    """Only names: the app finds the terms itself."""
    names = sorted({supplement.name for supplement in _live(location, today)})
    return [f"Dodatki do stawek: {'; '.join(names) or 'brak'}."]


def _clock(value: str) -> time | None:
    try:
        return time.fromisoformat(value.strip()).replace(second=0, microsecond=0) if value.strip() else None
    except ValueError:
        return None


def _days_written(said: list[str]) -> set[int] | None:
    """Weekdays 1–7 the manager named; None when they said "every day"."""
    found: set[int] = set()
    for text in said:
        if _EVERY_DAY.search(text or ""):
            return None
        named = readings._written_weekdays(text or "")
        if len(named) == 2 and re.search(r"\bod\b.*\bdo\b|\d?\s*[-–—]\s*\D", text):
            named = set(range(min(named), max(named) + 1))  # "od poniedziałku do piątku"
        if "weekend" in fold(text or ""):
            named |= {6, 7}
        found |= named
    return found


def _snapshot(supplement: PaySupplement) -> str:
    return "|".join(
        [supplement.name, history.terms(supplement), str(supplement.valid_from), str(supplement.valid_until)]
    )


def _paid(location: Location, since: date | None, today: date) -> dict:
    """assignment id -> the pay of each shift of the location that has already been, from `since` on."""
    rows = list(
        Assignment.objects.for_company(location.company_id)
        .filter(
            Q(shift__date__gte=since) if since else Q(),
            shift__version__status=ScheduleVersion.Status.PUBLISHED,
            shift__location=location,
            shift__date__lte=today,
            employee__isnull=False,
        )
        .select_related("shift__version", "shift__position", "shift__location")
    )
    worked, rules, result = worked_hours(rows), PayRules(rows), {}
    for assignment in rows:
        pay = Pay()
        rules.add(pay, assignment, worked[assignment.pk])
        result[assignment.pk] = Decimal(str(pay.amount)) if pay.amount is not None else None
    return result


def _carry_out(ctx: TenantContext, location: Location, entry: dict[str, Any]) -> PaySupplement | None:
    """Make the change with the screen's own function; the supplement that counts afterwards (None: it ended)."""
    day = date.fromisoformat(entry["day"]) if entry.get("day") else None

    def payload(schema, **more):
        return schema(
            name=entry["name"],
            start_time=time.fromisoformat(entry["start_time"]),
            end_time=time.fromisoformat(entry["end_time"]),
            weekdays=entry["weekdays"],
            kind=entry["kind"],
            value=float(entry["value"]),
            all_positions=entry["all_positions"],
            position_ids=[UUID(pk) for pk in entry["position_ids"]],
            **more,
        )

    if entry["action"] == ADD:
        return saving.create(ctx, location, payload(saving.SupplementIn, valid_from=day))
    supplement = ctx.qs(PaySupplement).filter(pk=entry["supplement_id"], location=location).first()
    if supplement is None or _snapshot(supplement) != entry["was"] or day is None:
        raise HttpError(409, f"{STALE} Napisz polecenie jeszcze raz.")
    if entry["action"] == CHANGE:
        return saving.update(ctx, supplement, location, payload(saving.SupplementChangeIn, change_from=day))
    saving.end(ctx, supplement, location, day, via="assistant")  # waits a day in "Usunięte" (docs/plan.md 87)
    return None


def check(
    ctx: TenantContext | None,
    location: Location,
    answer: llm.PeoplePlan | None,
    said: list[str],
    today: date,
    answering: bool = False,
    adding: frozenset[str] = frozenset(),
) -> Changes:
    """The supplements the plan proposes, each as an entry to confirm on its own. `said`: the manager's own
    messages, this one first. `answering`: the message answers a question about pay. `adding`: positions the same
    plan adds."""
    from apps.assistant.actions import MAX_SENSITIVE, sensitive_entry

    out = Changes()
    rows = answer.supplement_changes if answer else []
    if not rows:
        return out
    if ctx is None or not ctx.managed_locations().filter(pk=location.pk).exists():
        out.refuse(rates.ONLY_MANAGER)
        return out
    live = _live(location, today)
    positions = rates._positions(location)
    asked = answering or written.about_pay(said[0] if said else "")

    def missing(question: str) -> None:
        if asked:
            out.question = question
        else:
            logger.warning("a supplement that the manager's message did not ask for was left out")

    def refuse(reason: str) -> None:
        if asked:
            out.refuse(reason)
        else:
            logger.warning("a supplement that the manager's message did not ask for was left out")

    for row in rows:
        if len(out.entries) == MAX_SENSITIVE:
            out.notes.append(TOO_MANY.format(limit=MAX_SENSITIVE))
            break
        now = None
        if row.action != ADD:
            if not live:
                refuse(NONE_HERE)
                continue
            names = sorted({s.name for s in live})
            found = _match(row.name, {s.name: s.name for s in live}) if row.name.strip() else None
            if found is None or not written.names_thing(found, said):
                missing(WHICH.format(names=", ".join(names)))
                continue
            same = [s for s in live if s.name == found]
            if len(same) > 1:
                refuse(SEVERAL.format(name=found))
                continue
            now = same[0]
        given, day, problem = rates._since(row.since, today)
        if problem:
            refuse(problem)
            continue
        if not given:
            missing(WHEN[row.action])
            continue
        if row.action != ADD and (day is None or (now.valid_from is not None and day <= now.valid_from)):
            refuse(ON_SCREEN)
            continue
        if row.action == END and now.valid_until is not None and day > now.valid_until:
            out.already.append(f"dodatek „{now.name}” kończy się {now.valid_until:%d.%m.%Y}")
            continue
        entry: dict[str, Any] = {"action": row.action, "day": day.isoformat() if day else None}
        if row.action == END:
            entry |= {"supplement_id": str(now.pk), "was": _snapshot(now), "name": now.name}
            terms_after = "bez dodatku"
        else:
            start, end = _clock(row.start_time), _clock(row.end_time)
            if (start is None) != (end is None) or (now is None and start is None):
                missing(HOURS)
                continue
            if start is not None:
                whole = start == end == time(0)
                hours_said = (
                    any(_WHOLE_DAY.search(text or "") for text in said)
                    if whole
                    else all(written.has_hour(value.hour, value.minute, said) for value in (start, end))
                )
                if not hours_said:
                    missing(HOURS)
                    continue
            kind = row.kind if row.kind != "same" else (now.kind if now else "amount")
            value = now.value if now is not None and row.value is None else None
            if row.value is not None:
                try:
                    value = Decimal(str(row.value))
                except InvalidOperation:
                    value = None
                if value is None or not written.has_amount(value, said):
                    missing(VALUE_IN_DIGITS)
                    continue
            if value is None:
                missing(VALUE_IN_DIGITS)
                continue
            if row.value is not None or row.kind != "same":
                # "50%" is never 50 zł and "8 zł" never 8%; a new percent supplement has to be written as one.
                percent, zloty = written.has_unit(value, "%|proc", said), written.has_unit(value, "z[lł]", said)
                other, must = (zloty, percent) if kind == "percent" else (percent, zloty)
                if (other and not must) or (now is None and kind == "percent" and not percent):
                    missing(ZLOTY_OR_PERCENT)
                    continue
            days = sorted({d for d in row.weekdays if 1 <= d <= 7})
            if days:
                allowed = _days_written(said)
                if allowed is not None and not set(days) <= allowed:
                    missing(WHICH_DAYS)
                    continue
            chosen = []
            for name in row.positions:
                position = _match(name, positions)
                if position is None:
                    if not rates.not_yet(name, adding, out):
                        refuse(f"Nie ma stanowiska „{name.strip()[:60]}” w tym lokalu.")
                    break
                if not written.names_thing(position.name, said):
                    missing(rates.NAME_THE_POSITION)
                    break
                chosen.append(position)
            else:
                chosen = chosen or None
            if chosen is not None and len(chosen) != len(row.positions):
                continue
            name = now.name if now else row.name.strip()[:60]
            if now is None and not (name and written.names_thing(name, said)):
                name = "Dodatek"  # a name the manager did not write is not theirs: the screen can rename it
            entry |= {
                "name": name,
                "start_time": f"{(start or now.start_time):%H:%M}",
                "end_time": f"{(end or now.end_time):%H:%M}",
                "weekdays": [d - 1 for d in days] if days else (now.weekday_list() if now else list(range(7))),
                "kind": kind,
                "value": str(value),
                "all_positions": chosen is None and (now.all_positions if now else True),
                "position_ids": [str(p.pk) for p in chosen]
                if chosen is not None
                else ([str(p.pk) for p in now.positions.all()] if now and not now.all_positions else []),
            }
            if now is not None:
                entry |= {"supplement_id": str(now.pk), "was": _snapshot(now)}
            terms_after = ""
        try:
            with transaction.atomic():
                before = _paid(location, day, today)
                result = _carry_out(ctx, location, entry)
                after = _paid(location, day, today)
                terms_after = history.terms(result) if result is not None else terms_after
                transaction.set_rollback(True)
        except HttpError as exc:
            refuse(exc.message)
            continue
        terms_now = history.terms(now) if now is not None else ""
        if terms_now == terms_after:
            out.already.append(f"dodatek „{entry['name']}”: {terms_now}")
            continue
        when = rates._since_words(day)
        line = {
            ADD: f"Nowy dodatek „{entry['name']}”, {when}.",
            CHANGE: f"Dodatek „{entry['name']}”, zmiana {when}.",
            END: f"Dodatek „{entry['name']}” przestanie się liczyć {when}. {CAN_UNDO}",
        }[row.action]
        changed = [pk for pk in before if before[pk] != after.get(pk)]
        if changed:
            difference = sum(((after.get(pk) or Decimal(0)) - (before[pk] or Decimal(0)) for pk in changed), Decimal(0))
            line += (
                f" Obejmie też {rates._shifts_word(len(changed))}: wypłaty za nie zmienią się razem o "
                f"{rates._signed(difference)}."
            )
        out.entries.append(
            sensitive_entry(line, before=terms_now, after=terms_after, button=BUTTONS[row.action], **entry)
        )
    if out.question or out.rejected:
        out.entries = []
    return out


def apply(ctx: TenantContext, location: Location, entry: dict[str, Any]) -> None:
    """Save one confirmed change as the screen would, or refuse with 409 when the supplement is no longer what the
    manager saw."""
    ctx.require_manager_of(location)
    ctx.require_writable()
    try:
        _carry_out(ctx, location, entry)
    except HttpError as exc:
        if exc.status_code == 409:
            raise
        raise HttpError(409, f"{exc.message} Napisz polecenie jeszcze raz.") from exc
