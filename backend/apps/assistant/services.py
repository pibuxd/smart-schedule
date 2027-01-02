"""What happens around a call to the assistant: what is sent, how the answer is checked, what is saved.

Employee requests: `queue_request` (API, same transaction as saving the request) and `interpret_request`
(worker). Manager commands: `submit_command` (API), `run_command` (worker) and `apply_command` (API, after the
manager accepts the plan). The assistant's answer is only a proposal; every name and number in it is checked
against the location's own data, and the sentences the manager sees are built here, not by the model.
"""

from __future__ import annotations

import logging
import re
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts.models import POLISH_PREFIX, phone_for_text
from apps.assistant import agreements, costs, giveaway, leave_asking, llm, marking, readings, takeover, tools
from apps.assistant import context as facts
from apps.assistant.models import AssistantCommand, AssistantUsage, ManagerInstruction
from apps.assistant.privacy import redact_accounts
from apps.availability.models import AvailabilityDay, AvailabilityState, TextRequest
from apps.core.holidays import holidays_line
from apps.history.services import through_assistant
from apps.notifications.services import tell_managers_of_request
from apps.rules.services import NUMBER_PARAMS
from apps.scheduling.models import SchedulePeriod
from apps.staffing.models import (
    EmployeeProfile,
    LocationClosure,
    Position,
    ShiftType,
    SpareStaffingRule,
    StaffingException,
    StaffingRule,
    works_in_q,
)
from apps.tenancy import invitations, people_list
from apps.tenancy.context import TenantContext, has_access
from apps.tenancy.models import Location, Membership, Role
from engine.rules_catalog import RULES_BY_CODE

logger = logging.getLogger(__name__)

NOT_ANY_MORE = "Tego planu nie można już zastosować. Napisz polecenie jeszcze raz."
COMMAND_MAX_AGE = timedelta(hours=24)
# A message still "being read" after this long lost its job (worker down, deploy): it is failed, never left waiting.
STALE_AFTER = timedelta(minutes=15)
UNRELATED_REPLY = (
    "Pomagam w sprawach pracy i Grafikomatu: odpowiadam na pytania o grafik, dyspozycje, godziny, wypłaty, święta "
    "i zasady pracy oraz ustawiam zasady układania grafiku. Na to pytanie nie odpowiem. Nic się nie zmieniło."
)
UNRELATED_REQUEST_REPLY = (
    "Odpowiadam w sprawach pracy: Twojego grafiku, dyspozycji, godzin, wypłaty, świąt, zasad pracy i próśb "
    "o układanie grafiku. Na to pytanie nie odpowiem."
)
# Kept for messages saved before 19.11.2026 (same marker in `interpretation["type"]`).
OUT_OF_SCOPE_REPLY = UNRELATED_REPLY
OUT_OF_SCOPE_REQUEST_REPLY = UNRELATED_REQUEST_REPLY
LIMIT_REPLY = (
    "Masz już {limit} próśb na ten okres, więc tej nie zapisałem. Usuń albo popraw którąś w „Twoich prośbach” "
    "i napisz jeszcze raz. Na pytania odpowiadam dalej."
)
NOT_UNDERSTOOD_REPLY = "Nie wiem, jak na to odpowiedzieć. Napisz to inaczej albo zapytaj kierownika."
MAX_PREFERENCES = 5  # wishes saved from one message; the manager reads the rest
PARTIAL_NOTE = "Części tej wiadomości nie da się zamienić na ustawienie. Kierownik przeczyta ją sam."
# Questions in a row about one request (the assistant's or the app's) before the manager reads it (Piotr, 22.11.2026:
# the assistant asks until it is sure, at most three times so a person is not asked forever).
MAX_QUESTIONS = 3
# The app's own question when the assistant doubts its reading (confidence below ASSISTANT_MIN_CONFIDENCE).
CONFIRM_QUESTION = "Czy dobrze rozumiem: {what}? Odpisz „tak” albo napisz, co poprawić."
# A plain "yes" to a confirmation question settles the doubt: the reading is saved, never asked about again
# (Prelint on #68). Any other word ("tak, ale tylko w soboty") is a correction and is read as usual.
YES_STARTERS = frozenset({"tak", "dokładnie", "zgadza", "ok", "okej", "dobrze", "jasne", "racja", "potwierdzam"})
YES_STARTERS |= {"zgoda", "dobra", "pewnie", "oczywiście", "super", "zapisz"}
YES_WORDS = YES_STARTERS | {"się", "o", "to", "mi", "chodzi", "właśnie", "no", "proszę", "dzięki", "dziękuję"}
YES_SIGNS = ("👍", "👌", "✅")
# An answer to the last question that is still not clear: the manager reads it, and the person is told why.
STILL_UNSURE_REPLY = "Nadal nie wiem na pewno, o co chodzi, więc tego nie zapisuję. Kierownik przeczyta całą rozmowę."

WEEKDAY_NAMES = ("poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela")
WEEKDAY_SHORT = ("pon.", "wt.", "śr.", "czw.", "pt.", "sob.", "niedz.")
MAX_ACTIONS = 30  # changes of one kind one command may propose ("kelnerzy bez nocek" is one per person)
# Decisions on waiting reports of other hours in one command: "zatwierdź wszystkie" in a big location is more than
# MAX_ACTIONS (17 in the 28.11.2026 test), and each is checked like the "Godziny" screen checks it.
MAX_HOURS_DECISIONS = 50
# A wish about days of a published schedule: the generator will not run for them again.
PUBLISHED_REPLY = (
    "Grafik na te dni jest już opublikowany, więc generator nie użyje tej prośby. Przekazuję ją kierownikowi. "
    "Jeśli nie możesz przyjść na zmianę, oddaj ją w „Mój grafik” („Oddaj zmianę”)."
)
# The same for someone who offers to work ("mogę przyjść 30.12, jakby kogoś brakowało"): giving a shift away is no help.
PUBLISHED_OFFER_REPLY = (
    "Grafik na te dni jest już opublikowany, więc sama ta wiadomość go nie zmieni. Przekazuję ją kierownikowi. "
    "Wolne zmiany, które możesz wziąć, są w „Mój grafik”, w części „Zmiany do wzięcia”."
)
PUBLISHED_NOTE = (
    "Grafik na {days} jest już opublikowany, więc tę część przekazuję kierownikowi. Zmianę oddasz w „Mój grafik”."
)
PUBLISHED_LASTING_NOTE = "Grafik na ten miesiąc jest już opublikowany, więc ta prośba zacznie działać w kolejnym."
CALENDAR_MONTHS_AHEAD = 3  # "Kiedy mogę" goes this many months forward (the website's and the app's `MONTHS_AHEAD`)
FAR_MONTH_NOTE = "Dni {days} nie zapisuję: kalendarz sięga trzech miesięcy naprzód. Napisz o nich bliżej tego terminu."
OTHER_MONTH_NOTE = "Dni {days} nie zapisuję tutaj: w „Kiedy mogę” przejdź strzałką do tamtego miesiąca i napisz to tam."
ONE_MONTH_NOTE = (
    "Tutaj zapisuję to tylko na {month}. Na inne miesiące napisz to w ich rozmowach albo wybierz „Na stałe”."
)
PUBLISHED_OFFER_NOTE = (
    "Grafik na {days} jest już opublikowany, więc tę część przekazuję kierownikowi. Wolne zmiany są w „Mój grafik”, "
    "w części „Zmiany do wzięcia”."
)
OFFERS = ("chce_pracowac", "cel_godzin")  # wishes to work, not to have time off
SWITCHED_OFF_NOTE = "Pomijam osobę {name}: jest na liście „Wyłączeni z grafiku” w „Pracownicy”, więc nie dostaje zmian."
PAST_NOTE = "Dni {days} już minęły, więc ich nie zapisuję."
MANY_NOTE = f"Zapisuję {MAX_PREFERENCES} pierwszych próśb z tej wiadomości. Resztę przeczyta kierownik."
# Namesakes the app lists in its own question; more than that and it asks for the full name.
MAX_NAMESAKES = 10


# --------------------------------------------------------------------------------------------- what is sent


def _people(location: Location, exclude_id=None, active: bool = True) -> dict[str, str]:
    """label -> employee id for the active people of a location (full names; see `readings.labels`), or, with
    `active=False`, for those the manager switched off."""
    profiles = (
        EmployeeProfile.objects.for_company(location.company_id)
        .filter(works_in_q(location), is_active=active, removed_at__isnull=True)
        .select_related("membership__user")
    )
    return readings.labels(
        (str(p.pk), p.membership.user.first_name, p.membership.user.last_name) for p in profiles if p.pk != exclude_id
    )


def _shift_types(location: Location) -> list[ShiftType]:
    rows = ShiftType.objects.for_company(location.company_id).filter(location=location)
    return list(rows.order_by("start_time", "name"))


def _shift_lines(shift_types: list[ShiftType]) -> str:
    def hours(shift: ShiftType) -> str:
        if shift.start_time is None or shift.end_time is None:
            return "dowolne godziny"
        return f"{shift.start_time:%H:%M}–{shift.end_time:%H:%M}"

    def label(shift: ShiftType) -> str:
        return f"{shift.name} ({hours(shift)}{', zamyka lokal' if shift.is_closing else ''})"

    return ", ".join(label(s) for s in shift_types) or "(brak)"


def own_positions(employee: EmployeeProfile) -> dict[str, list[str]]:
    """The person's live positions: name -> ids (the same name in several locations of the person is one choice)."""
    result: dict[str, list[str]] = {}
    for position in employee.positions.all():
        if position.removed_at is not None:
            continue
        name = next((n for n in result if n.casefold() == position.name.casefold()), position.name)
        result.setdefault(name, []).append(str(position.pk))
    return result


def own_locations(employee: EmployeeProfile) -> dict[str, list[str]]:
    """The person's live locations (main and extra): name -> ids, for "tylko w Rynku" (reading type `lokal`)."""
    result: dict[str, list[str]] = {}
    rows = Location.objects.for_company(employee.company_id).filter(
        pk__in=employee.location_ids(), archived_at__isnull=True
    )
    for pk, name in rows.order_by("name").values_list("pk", "name"):
        label = next((n for n in result if n.casefold() == name.casefold()), name)
        result.setdefault(label, []).append(str(pk))
    return result


def _today_line(today: date) -> str:
    return f"Dzisiaj: {today.isoformat()} ({WEEKDAY_NAMES[today.weekday()]})."


def _now_line(location: Location, written_at) -> str:
    """The wall-clock time of the location ("wychodzę teraz" in a report of other hours)."""
    return f"Teraz: {written_at.astimezone(ZoneInfo(location.timezone)):%H:%M} (czas lokalu)."


def request_span(text_request: TextRequest) -> tuple[date, date]:
    """The days a request can be about: its period, or its whole month when there is no period yet."""
    if text_request.period_id:
        return text_request.period.start, text_request.period.end
    first = text_request.month
    return first, (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)


def request_context(
    text_request: TextRequest,
    today: date,
    previous: list[TextRequest] | None = None,
    asked: list[TextRequest] | None = None,
) -> tuple[str, dict[str, str], dict[str, str]]:
    location = text_request.location
    start, end = request_span(text_request)
    people = _people(location, exclude_id=text_request.employee_id)
    shift_types = _shift_types(location)
    positions = sorted(own_positions(text_request.employee))
    locations = sorted(own_locations(text_request.employee))
    if text_request.period_id:
        span = (
            f"Okres tej wiadomości (kierownik prosi o dyspozycje): od {start.isoformat()} do {end.isoformat()}, "
            f"period_id={text_request.period_id}."
        )
    else:
        span = (
            f"Miesiąc tej wiadomości (bez okresu grafiku; prośba będzie czekać na niego): od {start.isoformat()} "
            f"do {end.isoformat()}."
        )
    span += " Prośba z lasting=true obowiązuje od tego okresu także we wszystkich kolejnych."
    context = "\n".join(
        [
            _today_line(today),
            _now_line(location, text_request.written_at),
            f"Lokal tej wiadomości: {location.name}.",
            span,
            _published_line(text_request, today),
            _draft_line(text_request, today),
            _closed_line(text_request, today),
            f"Twoje stanowiska: {', '.join(positions) or '(brak)'}.",
            f"Twoje lokale: {', '.join(locations)}." if len(locations) > 1 else "",
            f"Współpracownicy: {', '.join(people) or '(brak)'}.",
            f"Zmiany w lokalu: {_shift_lines(shift_types)}.",
            holidays_line([today, start, end]),
            facts.request_history(
                previous if previous is not None else facts.prior_requests(text_request),
                text_request,
            ),
            facts.conversation(text_request),
            facts.open_questions(asked, MAX_QUESTIONS) if asked else "",
        ]
    )
    return context, people, {s.name: str(s.pk) for s in shift_types}


def _published_line(row: TextRequest, today: date) -> str:
    lines = []
    if days := [d for d in sorted(published_days(row)) if d >= today]:
        lines.append(
            f"Grafik jest już opublikowany na dni: {readings._date_words(days)}. Prośba o te dni niczego w nim nie "
            "zmieni: powiedz to w answer i wskaż „Oddaj zmianę” w „Mój grafik”; aplikacja sama przekaże tę prośbę "
            "kierownikowi, więc o jej szczegóły nie dopytuj (question puste; czego nie da się zapisać bez pytania, "
            "to leave_to_manager=true)."
        )
    if days := sorted(_published_elsewhere(row, today)):
        lines.append(
            f"Poza okresem tej wiadomości grafik jest już opublikowany na dni: {readings._date_words(days)}. "
            "Dyspozycje i prośby już go nie zmienią. Gdy wiadomość dotyczy tych dni, nie odsyłaj do kalendarza po "
            "„Nie mogę”: powiedz, że grafik jest gotowy, i wskaż „Oddaj zmianę” w „Mój grafik”."
        )
    return "\n".join(lines)


def _draft_line(row: TextRequest, today: date) -> str:
    """Days the manager has arranged and not published: "Kiedy mogę" is locked there (for all the person's locations),
    and "Mój grafik" says only that the schedule is being prepared."""
    last = today + timedelta(days=CALENDAR_DAYS_AHEAD)
    drafts = SchedulePeriod.objects.for_company(row.company_id).filter(
        location__in=row.employee.location_ids(), status=SchedulePeriod.Status.DRAFT, start__lte=last, end__gte=today
    )
    days = set()
    for start, end in drafts.values_list("start", "end"):
        start = max(start, today)
        days |= {start + timedelta(days=n) for n in range((end - start).days + 1)}
    if not days:
        return ""
    return (
        f"Grafik jest już ułożony, ale jeszcze nie opublikowany na dni: {readings._date_words(sorted(days))}. Tych "
        "dni ta osoba nie zmieni już w „Kiedy mogę” (kalendarz jest zamknięty), więc jej tam nie odsyłaj. Prośbę "
        "zapisz jak zwykle, ale powiedz, że kierownik weźmie ją pod uwagę tylko, gdy ułoży grafik jeszcze raz, więc "
        "pilną sprawę najlepiej powiedzieć mu od razu."
    )


def _closed_line(row: TextRequest, today: date) -> str:
    """Days nobody works because the location is closed: the calendar shows them like any other day."""
    start, end = request_span(row)
    closures = (
        LocationClosure.objects.for_company(row.company_id)
        .filter(location__in=row.employee.location_ids(), date__range=(max(start, today), end))
        .order_by("date")
        .values_list("location__name", "date")
    )
    days: dict[str, list[date]] = {}
    for name, day in closures:
        days.setdefault(name, []).append(day)
    return "\n".join(
        f"Lokal {name} jest zamknięty (nikt wtedy nie pracuje): {readings._date_words(rows)}."
        for name, rows in days.items()
    )


def published_days(row: TextRequest) -> set[date]:
    """Days a request can be about whose schedule is out in every location where the person works: the generator
    does not run for them again by itself, so a wish about them changes nothing."""
    if row.period_id:
        return set()  # a period takes requests only while it collects availability
    return _published_between(row.employee, *request_span(row))


# "Kiedy mogę" reaches three months ahead.
CALENDAR_DAYS_AHEAD = 100


def _published_elsewhere(row: TextRequest, today: date) -> set[date]:
    """Published days from today on that the period or month of the message does not have."""
    first, last = request_span(row)
    days = _published_between(row.employee, today, today + timedelta(days=CALENDAR_DAYS_AHEAD))
    return {d for d in days if not first <= d <= last}


def chat_month(employee, today: date) -> date:
    """The month of a chat opened away from "Kiedy mogę" when the manager asks for no period now: the first one (from
    this month) with a day ahead whose schedule is not out yet, because a wish about a published month changes nothing
    (27.12.2026: in December everyone's wishes went to the finished December)."""
    first = today.replace(day=1)
    for _ in range(12):
        following = (first + timedelta(days=32)).replace(day=1)
        start, end = max(first, today), following - timedelta(days=1)
        if len(_published_between(employee, start, end)) <= (end - start).days:
            return first
        first = following
    return today.replace(day=1)


def _published_between(employee, start: date, end: date) -> set[date]:
    left = [str(pk) for ids in own_locations(employee).values() for pk in ids]
    if not left:
        return set()
    covered: dict[str, set[date]] = {pk: set() for pk in left}
    periods = SchedulePeriod.objects.for_company(employee.company_id).filter(
        location_id__in=left, status=SchedulePeriod.Status.PUBLISHED, start__lte=end, end__gte=start
    )
    for location_id, first, last in periods.values_list("location_id", "start", "end"):
        first, last = max(first, start), min(last, end)
        covered[str(location_id)] |= {first + timedelta(days=n) for n in range((last - first).days + 1)}
    return set.intersection(*covered.values())


# --------------------------------------------------------------------------------------------- employee requests


def queue_request(text_request: TextRequest) -> None:
    """Call inside the transaction that saves the request. Without a key the manager reads it as written."""
    if not llm.is_enabled():
        text_request.status = TextRequest.Status.NEEDS_MANAGER
        text_request.interpretation = None
        text_request.unread_reason = TextRequest.UnreadReason.OFF
        text_request.save(update_fields=["status", "interpretation", "unread_reason", "updated_at"])
        return
    from apps.assistant.tasks import interpret_text_request  # tasks import this module

    TextRequest.objects.for_company(text_request.company_id).filter(pk=text_request.pk).update(
        processing_started_at=None
    )
    interpret_text_request.defer(request_id=str(text_request.pk), written_at=text_request.written_at.isoformat())


def saved_requests(row: TextRequest):
    """The person's requests that count toward `TEXT_REQUESTS_PER_PERIOD` in the scope of `row` (itself excluded)."""
    scope = {"period_id": row.period_id} if row.period_id else {"period__isnull": True, "month": row.month}
    return (
        TextRequest.objects.for_company(row.company_id)
        .filter(employee_id=row.employee_id, status__in=TextRequest.COUNTED, **scope)
        .exclude(pk=row.pk)
    )


def may_be_read(row: TextRequest) -> bool:
    """The person who wrote could still send this message: they work here (in the period's location too), are not
    switched off and can log in. The rule of `POST /me/requests`, asked again because a message waits in a queue."""
    person = row.employee
    if not (person.is_active and person.membership.user.is_active and has_access(person.membership)):
        return False
    return row.period_id is None or person.works_in(row.period.location_id)


def interpret_request(
    request_id: str, text: str | None = None, today: date | None = None, *, written_at: str | None = None
) -> str:
    """Worker: read one message, answer it and save the preferences in it. Returns the new status (or "skipped")."""
    row = (
        TextRequest.objects.select_related(  # worker: by id
            "period__location", "employee__home_location", "employee__membership__user"
        )
        .filter(pk=request_id)
        .first()
    )
    if row is None or row.status != TextRequest.Status.NEW or (text is not None and row.text != text):
        return "skipped"  # deleted, already read, or edited since (the newer job reads it)
    if written_at is not None and row.written_at.isoformat() != written_at:
        return "skipped"
    started = timezone.now()
    claimed = (
        TextRequest.objects.for_company(row.company_id)
        .filter(
            pk=row.pk,
            status=TextRequest.Status.NEW,
            text_edited_at=row.text_edited_at,
            processing_started_at__isnull=True,
        )
        .update(processing_started_at=started)
    )
    if not claimed:
        return "skipped"
    today = today or row.written_at.astimezone(ZoneInfo(row.location.timezone)).date()
    outcome = _Outcome(TextRequest.Status.NEEDS_MANAGER, reason=TextRequest.UnreadReason.OFF)
    if llm.is_enabled() and not may_be_read(row):
        # Nothing of it goes to the model. The managers keep the words, as with any message the assistant did not read.
        logger.info("request %s not read: the person no longer has access", row.pk)
        outcome.reason = TextRequest.UnreadReason.FAILED
        outcome.answer = {"error": "no access"}
    elif llm.is_enabled():
        outcome.reason = TextRequest.UnreadReason.FAILED
        toolbox = tools.employee_toolbox(row.employee.membership.user, row.company_id)
        usage = llm.Usage()
        try:
            previous = facts.prior_requests(row)
            asked = waiting_questions(row)
            context, people, shift_types = request_context(row, today, previous, asked)
            toolbox.check = lambda reply: (
                tools.check_answer(toolbox, reply.answer_source, reply.answer, row.text, context).problem
                if _only_answers(reply)
                else ""
            )
            reply = _confirmed_reading(row, asked)
            if reply is None:
                with llm.tracking(usage):
                    reply = llm.read_request(row.text, context, toolbox)
            if _only_answers(reply):
                reply.answer = tools.verified_answer(toolbox, reply.answer_source, reply.answer, row.text, context)
            outcome = _checked_reply(reply, row, people, shift_types, previous, today, asked)
        except llm.AssistantError as exc:
            logger.warning("request %s left to the manager: %s", row.pk, exc)
            outcome.answer = {"error": str(exc)}
        except Exception as exc:
            # Whatever goes wrong, the request must not stay "being read" forever: the manager reads it.
            logger.exception("request %s left to the manager after an unexpected error", row.pk)
            outcome.answer = {"error": type(exc).__name__}
        if outcome.answer is not None and toolbox.calls:
            outcome.answer["tools"] = toolbox.calls
        if outcome.status == TextRequest.Status.NEEDS_MANAGER and _month_is_out(row, today):
            outcome.tell_managers = True  # nobody looks through the requests of a month whose schedule is out
        # Paid for even when the answer is not used (failed, or the message was changed meanwhile).
        location = row.location
        costs.record(
            usage,
            kind=AssistantUsage.Kind.EMPLOYEE,
            company_id=row.company_id,
            location_id=location.pk if location is not None else None,
            user_id=row.employee.membership.user_id,
            message_id=row.pk,
        )
    with transaction.atomic():
        rows = TextRequest.objects.for_company(row.company_id)
        locked = (
            rows.select_for_update()
            .filter(pk=row.pk, status=TextRequest.Status.NEW, text=row.text, processing_started_at=started)
            .first()
        )
        if locked is None:
            return "skipped"
        replacement = outcome.replacement
        lasting = locked.lasting if outcome.lasting is None else outcome.lasting
        locked.pauses = None
        # A lasting request from an earlier month is not replaced but ended from this one, or paused when the new
        # wish is only for this one: it still counts there.
        carried = replacement is not None and not facts.same_chat(replacement, row)
        pausing = (carried or outcome.pausing) and not lasting
        if replacement is not None:
            first_day = request_span(row)[0]
            in_force = carried or pausing or outcome.only_days
            same = {"lasting": True, "status__in": TextRequest.SAVED} if in_force else {}
            old = (
                rows.select_for_update(of=("self",))
                .select_related("period")
                .filter(pk=replacement.pk, employee_id=row.employee_id, updated_at=replacement.updated_at, **same)
                .exclude(
                    status__in=[TextRequest.Status.SUPERSEDED, TextRequest.Status.NEW, TextRequest.Status.ANSWERED]
                )
                .first()
            )
            if old is not None and not carried and not facts.same_chat(old, row):
                old = None
            if (
                old is not None
                and carried
                and (old.starts_on >= first_day or (old.ends_from is not None and old.ends_from <= first_day))
            ):
                old = None
            if old is None:
                outcome.status, outcome.interpretation = TextRequest.Status.NEEDS_MANAGER, None
                outcome.reason = TextRequest.UnreadReason.UNSURE
                outcome.answer = {"why": "wcześniejsza prośba zmieniła się podczas odczytu", **(outcome.raw or {})}
                replacement = None
            elif outcome.only_days:
                locked.supersedes = old  # it stays in force on the other days (`problem_builder`)
            else:
                locked.supersedes = old
                locked.employee_corrected = True
                if locked.updated_at == row.updated_at:
                    # A newer manager decision on the correction itself takes precedence.
                    locked.manager_priority = old.manager_priority
                    locked.manager_rejected = old.manager_rejected or old.status == TextRequest.Status.REJECTED
                if pausing:
                    locked.pauses = old
                elif carried:
                    old.ends_from, old.ended_by = first_day, row.employee.membership.user
                    old.save(update_fields=["ends_from", "ended_by", "updated_at"])
                else:
                    old.status = TextRequest.Status.SUPERSEDED
                    old.save(update_fields=["status", "updated_at"])
                    locked.pauses_id = old.pauses_id
                    rows.filter(pauses=old).update(pauses=locked)  # its exceptions are now exceptions to this one
        limit = settings.TEXT_REQUESTS_PER_PERIOD
        if (
            limit
            and outcome.status in TextRequest.COUNTED
            and replacement is None
            and llm.is_enabled()
            and saved_requests(row).count() >= limit
        ):
            # Questions keep working at the limit; a new request does not take a place that is not free.
            outcome.status, outcome.interpretation = TextRequest.Status.ANSWERED, None
            outcome.reason = TextRequest.UnreadReason.NONE
            outcome.reply = readings.joined(outcome.reply, LIMIT_REPLY.format(limit=limit))
        locked.status = outcome.status
        locked.interpretation = outcome.interpretation
        locked.lasting = lasting and outcome.status in TextRequest.SAVED
        if not locked.lasting:
            locked.ends_from, locked.ended_by = None, None
        elif outcome.ends_from is not None:
            locked.ends_from, locked.ended_by = outcome.ends_from, row.employee.membership.user
        locked.unread_reason = outcome.reason
        locked.assistant_answer = outcome.answer
        locked.reply = right_words(tools.right_weekdays(outcome.reply, today))[:2000]
        locked.hours_reports = outcome.hours_reports or None
        locked.cards = outcome.cards or None
        locked.question = outcome.question[:500]
        # The question may have been taken back (deleted) while the answer was being read.
        answer_to = outcome.answer_to
        locked.answer_to = answer_to if answer_to is not None and rows.filter(pk=answer_to.pk).exists() else None
        locked.save(
            update_fields=[
                "hours_reports",
                "cards",
                "question",
                "answer_to",
                "status",
                "interpretation",
                "unread_reason",
                "assistant_answer",
                "reply",
                "updated_at",
                "supersedes",
                "pauses",
                "employee_corrected",
                "manager_priority",
                "manager_rejected",
                "lasting",
                "ends_from",
                "ended_by",
            ]
        )
        if outcome.tell_managers:
            tell_managers_of_request(locked)
    return outcome.status


def _confirmed_reading(row: TextRequest, asked: list[TextRequest]) -> llm.EmployeeReply | None:
    """The reading the app asked about ("Czy dobrze rozumiem: …?") when the person's next message only says "yes" to
    it: saved as it was shown, without asking the model again (it could read the same words differently)."""
    if not asked or not confirmed(asked[-1], row.text):
        return None
    question = asked[-1]
    newest = (
        TextRequest.objects.for_company(row.company_id)
        .filter(facts.chat_q(row), employee_id=row.employee_id, created_at__lt=row.created_at)
        .order_by("-created_at", "-pk")
        .first()
    )
    stored = question.assistant_answer or {}
    if newest is None or newest.pk != question.pk or request_span(question) != request_span(row):
        return None
    if not stored.get("preferences") or stored.get("replaces_request") is not None:
        return None  # the model's own question, or a correction (its number may mean another request by now)
    try:
        reply = llm.EmployeeReply.model_validate({k: stored[k] for k in llm.EmployeeReply.model_fields if k in stored})
    except ValueError:
        return None
    # Hours reports and the cards with buttons were shown under the question itself.
    shown = {key: [] for key in ("hours_changes", "give_away", "take_shift", "calendar_changes", "leave_days")}
    return reply.model_copy(update={"question": None, "answer": "", "answers_question": len(asked), **shown})


def _only_answers(reply: llm.EmployeeReply) -> bool:
    """A reply with nothing but words: its figures are checked against the data (`tools.check_answer`)."""
    return bool(
        reply.topic == "app"
        and reply.answer.strip()
        and not (reply.preferences or reply.hours_changes or reply.question or reply.leave_to_manager)
        and not (reply.give_away or reply.take_shift or reply.calendar_changes or reply.leave_days)
    )


def _only_replies(plan: llm.CommandPlan) -> bool:
    """The same for the manager: a plan without a single change."""
    from apps.assistant import actions

    return bool(
        plan.topic == "app"
        and plan.reply.strip()
        and not (plan.question or plan.settings_request.strip() or plan.people_request.strip())
        and not actions.asked_for(plan)  # the manager's own request too (`own_request`)
    )


class _Outcome:
    """What reading one message gives: the new status and what is saved with it."""

    def __init__(self, status, *, reason=TextRequest.UnreadReason.NONE):
        self.status = status
        self.reason = reason
        self.interpretation: dict[str, Any] | None = None
        self.reply = ""
        self.answer: dict[str, Any] | None = None  # for the list of misses (`assistant_answer`)
        self.raw: dict[str, Any] | None = None  # the model's own answer
        self.replacement: TextRequest | None = None
        # What becomes of a lasting `replacement` from the same period or month: a pause in it, or only single days
        # left out (it stays in force); otherwise the new message replaces it.
        self.pausing = False
        self.only_days = False
        # Reports of other hours to show with "Wyślij kierownikowi" (checked; nothing is sent by itself).
        self.hours_reports: list[dict[str, Any]] = []
        # What to show under the answer with a button that does it (`TextRequest.cards`; nothing happens by itself).
        self.cards: list[dict[str, Any]] = []
        # The assistant's question back to the person (nothing of the message is saved until they answer).
        self.question = ""
        # The earlier message whose question this one answers.
        self.answer_to: TextRequest | None = None
        # "Na stałe" as read from the message; None keeps what the request had (a rewrite left to the manager).
        self.lasting: bool | None = None
        # The first day a lasting wish no longer counts, when the message says so ("do końca czerwca").
        self.ends_from: date | None = None
        # The managers get a notification: they would not look for a request about a schedule that is already out.
        self.tell_managers = False


def waiting_questions(row: TextRequest) -> list[TextRequest]:
    """The assistant's questions waiting for an answer, oldest first: on the person's earlier messages of the same
    chat (period or month) that the assistant still remembers (`context.MAX_CONVERSATION`), when no other message
    answered them. A question waits while the person writes about other things (Piotr, 22.11.2026)."""
    rows = (
        TextRequest.objects.for_company(row.company_id)
        .filter(facts.chat_q(row), employee_id=row.employee_id, created_at__lt=row.created_at)
        .order_by("-created_at", "-pk")
        .prefetch_related("answers")[: facts.MAX_CONVERSATION]
    )
    return [
        r
        for r in reversed(rows)
        if r.status == TextRequest.Status.ANSWERED and r.question and all(a.pk == row.pk for a in r.answers.all())
    ]


def exchange(asked: TextRequest | None) -> list[TextRequest]:
    """The messages the assistant asked about that led to `asked` (its `answer_to`, then theirs), with `asked` last:
    one per question in a row about the same request (at most `MAX_QUESTIONS`)."""
    rows: list[TextRequest] = []
    while asked is not None and asked.question and len(rows) < MAX_QUESTIONS and asked not in rows:
        rows.append(asked)
        asked = asked.answer_to
    return rows[::-1]


def confirmed(answered: TextRequest | None, text: str) -> bool:
    """True when `text` only says "yes" to a "Czy dobrze rozumiem: …?" question (the app's or the model's)."""
    if answered is None or not answered.question.startswith(CONFIRM_QUESTION.split("{", 1)[0]):
        return False
    words = set(re.findall(r"\w+", text.casefold()))
    if not words:
        return any(sign in text for sign in YES_SIGNS)
    return bool(words & YES_STARTERS) and words <= YES_WORDS


# A question goes to the manager only when the person says so: they see the message word for word (27.12.2026, "Nikt
# mnie o to nie pytał. Czy ja muszę przyjść?" was on the manager's list).
ASK_TO_PASS_ON = "Mam przekazać to pytanie kierownikowi?"  # noqa: S105 (a question, not a password)
ASKING = re.compile(r"^\W*(?:a|no|hej|to)?\s*(?:czy|czemu|dlaczego|ile|kiedy|jak|gdzie|kto|kogo|komu|co)\b", re.I)
TO_THE_MANAGER = re.compile(r"\bprzeka[zż]|\bkierowni|\bszef|\bpowiedz(?:cie)?\b|\bzapytaj|\bspytaj|\bdaj znać", re.I)


def _only_asks(text: str) -> bool:
    """A question that names nobody to pass it on to."""
    asks = text.strip().endswith("?") or bool(ASKING.search(text))
    return asks and not TO_THE_MANAGER.search(text)


def _passes_on(answered: TextRequest | None, text: str) -> bool | None:
    """The answer to `ASK_TO_PASS_ON`: yes, no, or None when it was another question (or is not clear)."""
    if answered is None or answered.question != ASK_TO_PASS_ON:
        return None
    words = re.findall(r"\w+", text.casefold())
    if "nie" in words[:2]:
        return False
    return True if set(words[:2]) & YES_STARTERS or TO_THE_MANAGER.search(text) else None


# Words of a sentence that says something was (will be) done: "Zapisałem…", "Uwzględnię to", "Przekażę kierownikowi".
_PROMISE = re.compile(
    r"\bgenerator\w*\s+(?:\w+\s+)?(?:spróbuj|postara|weźmie|będzie)|\bweźmie\b[^.!?]*\bpod uwagę"
    r"|\b(?:zapis|zapam|uwzgl|dodał|dodaj[ęe]|dodam|ustawi|przyj[ąę]ł|przyjmuj|przekaz|przekaż|zgłos|przygotow|wyśl|wysł)",
    re.I,
)


# "Nic więcej nie trzeba." above a button that still has to be pressed ("Zapisz w kalendarzu").
NOTHING_MORE = re.compile(r"\s*\bnic więcej nie (?:trzeba|musisz|potrzeba)\b[^.!?,;–]*[.!?,;–]?\s*(?P<next>\w?)", re.I)


def without_promises(answer: str) -> str:
    """The model's words without the sentences saying the wish is (will be) saved or passed on, and those that went on
    about it ("Sprawdzisz to w…"), for a message of which the app saved nothing: "Zapisałem Twoją prośbę." above
    "O którą osobę chodzi?" would not be true."""
    return readings.without(answer, _PROMISE.search)


UNCLEAR_QUESTION = "Nie wiem na pewno, o co chodzi. Napisz dokładniej: kogo, kiedy albo której zmiany to dotyczy?"


def model_question(text: str | None, strict: bool = True) -> str:
    """The model's question as a person will read it, or "". Anything from the first "<" on is the tail of a broken
    call ("…?</question></answer>", 28.11.2026), never part of the question. `strict` (the employee's chat, where a
    question stops the saving): a question mark or a sentence of three words or more; a bare "Tomek" is neither."""
    text = (text or "").split("<", 1)[0].strip()[:300]
    if text.casefold().strip(" .!-–—\"'") in ("", "brak", "null", "none", "nie", "nie dotyczy"):
        return ""  # "no question" said in words
    if strict and "?" not in text and len(re.findall(r"\w+", text)) < 3:
        return ""
    return text


def _namesake_question(reply: llm.EmployeeReply, people: dict[str, str]) -> str:
    """A question the app asks by itself when a preference names someone several co-workers may be ("Anna" or
    "Anna K." with Anna Kamińska and Anna Kowalska on the list): never guess which one."""
    for preference in reply.preferences:
        wanted = (preference.person or "").strip()
        if not wanted or readings.find_person(wanted, people) is not None:
            continue
        namesakes = readings.candidates(wanted, people)
        if len(namesakes) > 1:
            return _which_person(namesakes)
    return ""


def _which_person(names: list[str]) -> str:
    if len(names) > MAX_NAMESAKES:
        return "O którą osobę chodzi? Pasuje tu wiele osób, więc napisz imię i nazwisko."
    return f"O którą osobę chodzi: {_or_words(names, MAX_NAMESAKES)}?"


def _unknown_person(name: str, people: dict[str, str]) -> str:
    """The manager's plan names someone the app cannot pick: nobody, or several people."""
    namesakes = readings.candidates(name, people)
    if len(namesakes) > MAX_NAMESAKES:
        return f"„{name}” może oznaczać wiele osób. Napisz imię i nazwisko."
    if len(namesakes) > 1:
        listed = f"{', '.join(namesakes[:-1])} i {namesakes[-1]}"
        return f"„{name}” może oznaczać kilka osób: {listed}. Napisz imię i nazwisko."
    return f"Nie znalazłem w tym lokalu osoby „{name}”."


def _or_words(names: list[str], limit: int = 6) -> str:
    """ "Ranna, Popołudniowa czy Nocna" (at most `limit` names)."""
    names = names[:limit]
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} czy {names[-1]}"


def _similar_people(name: str, people: dict[str, str]) -> list[str]:
    """Co-workers whose first name starts like the name written ("Tomek" -> every Tomasz)."""
    first = name.split()[0].casefold() if name.split() else ""
    return [label for label in people if len(first) >= 2 and label.casefold()[:2] == first[:2]]


def _unknown_name_question(reply: llm.EmployeeReply, people: dict[str, str], shift_types: dict[str, str]) -> str:
    """A question the app asks by itself when a preference is about a person or a shift the location does not have
    (the model wrote a name that is not on the lists): never hand such a request to the manager unasked."""
    for preference in reply.preferences[:MAX_PREFERENCES]:
        if preference.type in ("unikaj_osoby", "preferuj_osobe"):
            name = (preference.person or "").strip()[:40]
            if not name:
                return "O którą osobę chodzi? Napisz jej imię i nazwisko tak, jak są w grafiku."
            if readings.find_person(name, people) is None:
                similar = readings.candidates(name, people) or _similar_people(name, people)
                if len(similar) > 1:
                    return _which_person(similar)
                if len(similar) == 1:
                    return f"Czy chodzi o tę osobę: {similar[0]}? Odpisz „tak” albo napisz, o kogo."
                return f"Nie ma w lokalu osoby „{name}”. O kogo chodzi? Napisz imię i nazwisko tak, jak są w grafiku."
        for shift, typed in (
            ((preference.shift_type or "").strip()[:40], preference.type in readings.SHIFT_TYPED),
            (preference.next_shift_type.strip()[:40], preference.type == "po_zmianie"),
        ):
            if shift and shift_types and typed and readings._lookup(shift, shift_types) is None:
                return f"Nie ma w lokalu zmiany „{shift}”. O którą zmianę chodzi: {_or_words(list(shift_types))}?"
    return ""


def _location_question(reply: llm.EmployeeReply, locations: dict[str, list[str]]) -> str:
    """A question the app asks by itself about a location wish naming none of the person's locations."""
    for preference in reply.preferences[:MAX_PREFERENCES]:
        known = readings._lookup(preference.location.strip()[:60], locations)
        if preference.type == "lokal" and len(locations) > 1 and not known:
            return f"O który lokal chodzi: {_or_words(list(locations))}?"
    return ""


def _position_question(reply: llm.EmployeeReply, positions: dict[str, list[str]]) -> str:
    """A question the app asks by itself about a position wish: which of several positions, or, for someone with one
    position, whether "not on it" means days off (without it there would be no shifts at all)."""
    for preference in reply.preferences[:MAX_PREFERENCES]:
        if preference.type != "stanowisko":
            continue
        known = readings._lookup(preference.position.strip()[:40], positions)
        if not known and len(positions) > 1:
            return f"O które stanowisko chodzi: {_or_words(list(positions))}?"
        if known and len(positions) == 1 and preference.avoid_position:
            return (
                f"Masz tylko jedno stanowisko: „{next(iter(positions))}”, więc bez niego nie byłoby dla Ciebie "
                "zmian. Chodzi o wolne w te dni? Inne stanowisko może Ci dodać tylko kierownik."
            )
    return ""


def _hours_meaning_question(reply: llm.EmployeeReply) -> str:
    """A question the app asks by itself when someone wants to work some hours and said neither "około" nor "co
    najmniej" (Piotr, 26.11.2026: ask instead of guessing; only fewer hours count with "co najmniej")."""
    unsaid = [
        p.target_hours
        for p in reply.preferences[:MAX_PREFERENCES]
        if p.type == "cel_godzin" and p.target_hours > 0 and p.hours_meaning == "unsaid"
    ]
    if not unsaid:
        return ""
    numbers = list(dict.fromkeys(f"{h:g}".replace(".", ",") for h in unsaid))
    shown = numbers[0] if len(numbers) == 1 else f"{', '.join(numbers[:-1])} i {numbers[-1]}"
    return f"Chodzi o około {shown} godz., czy o co najmniej tyle (więcej godzin Ci nie przeszkadza)?"


def _one_position_note(positions: dict[str, list[str]]) -> str:
    return f"Masz tylko jedno stanowisko: „{next(iter(positions))}”, więc i tak pracujesz tylko na nim."


def _other_position_note(positions: dict[str, list[str]]) -> str:
    mine = ", ".join(f"„{name}”" for name in positions)
    have = f"Twoje stanowiska: {mine}." if len(positions) > 1 else f"Twoje stanowisko: {mine}." if mine else ""
    return " ".join(filter(None, [have, "Inne stanowisko może Ci dodać tylko kierownik, więc przekazuję mu to."]))


def _checked_reply(
    reply: llm.EmployeeReply,
    row: TextRequest,
    people: dict[str, str],
    shift_types: dict[str, str],
    previous: list[TextRequest],
    today: date | None = None,
    asked: list[TextRequest] | None = None,
) -> _Outcome:
    raw = reply.model_dump(mode="json")
    answer = reply.answer.strip()[:2000]
    positions = own_positions(row.employee)
    locations = own_locations(row.employee)
    for preference in reply.preferences:
        if preference.type == "stanowisko" and (preference.avoid or preference.avoid_shift_type):
            preference.avoid_position = True  # "not there" said with the flag of another type
    asks_something = reply.preferences or reply.hours_changes or reply.leave_to_manager or reply.question
    has_cards = bool(reply.give_away or reply.take_shift or reply.calendar_changes or reply.leave_days)
    asks_something = asks_something or has_cards
    if reply.topic == "unrelated" and not asks_something:
        outcome = _Outcome(TextRequest.Status.REJECTED)
        outcome.interpretation = {"type": "out_of_scope", "summary": UNRELATED_REQUEST_REPLY}
        outcome.answer, outcome.raw = {"why": "poza tematem", **raw}, raw
        return outcome
    if NOT_PASSED_ON.search(answer):
        return _kept_from_the_manager(reply, answer, raw)
    # A correction or an answer is read with earlier messages, so its weekdays need not be in this one.
    alone = reply.replaces_request is None and reply.answers_question is None
    other_day = alone and readings.weekdays_as_written(reply.preferences, row.text, answer)
    hours, hours_notes = checked_hours(reply.hours_changes, row, today or timezone.localdate())
    leave = leave_asking.check(reply.leave_days, row, today or timezone.localdate())
    if leave.to_manager:
        # Days the button cannot ask for (availability already collected, a schedule arranged): the manager reads the
        # message, as every wish for a leave before there was a button.
        reply.leave_to_manager = True
    prepared = [
        (giveaway, *giveaway.check(reply.give_away, row)),
        (takeover, *takeover.check(reply.take_shift, row)),
        (marking, *marking.check(_marks_asked_for(reply, row, alone), row, today or timezone.localdate())),
        (leave_asking, leave.cards, leave.notes),
    ]
    # Up to MAX_QUESTIONS questions in a row about one request: each answer is read with the earlier messages, and
    # what is still unclear after the last one goes to the manager.
    number = reply.answers_question
    answered = asked[number - 1] if asked and isinstance(number, int) and 1 <= number <= len(asked) else None
    answering = answered is not None
    can_ask = len(exchange(answered)) < MAX_QUESTIONS
    passes_on = _passes_on(answered, row.text)
    if passes_on is not None and not reply.preferences:
        reply.leave_to_manager, reply.question = passes_on, None
    question = model_question(reply.question)
    # The model was unsure but wrote no question to ask ("Tomek", or the tail of a broken call): its answer went
    # with that question ("Jasne, zapiszę…" while nothing is saved), so the app asks instead.
    unclear = bool((reply.question or "").strip()) and not question
    if unclear:
        answer = ""
    why = ""
    if not question and (can_ask or unclear):
        # The app asks by itself when the reading names a person or a shift it cannot tell or find.
        question = _namesake_question(reply, people) or _unknown_name_question(reply, people, shift_types)
        why = "osoba lub zmiana" if question else ""
        if not question:
            question = _position_question(reply, positions)
            why = "stanowisko" if question else ""
        if not question:
            question = _location_question(reply, locations)
            why = "lokal" if question else ""
        if not question:
            question = _hours_meaning_question(reply)
            why = "około czy co najmniej" if question else ""
        if not question and leave.unclear:
            question, why = leave_asking.WHICH_DAYS, "dni urlopu"
        if not question and unclear:
            question, why = UNCLEAR_QUESTION, "niejasne pytanie"
    if question and can_ask:
        # Nothing of this message is saved until the person answers (not even the parts the model was sure of).
        outcome = _asking(question, without_promises(answer) if why else answer, raw, why)
    elif question:
        outcome = _Outcome(TextRequest.Status.NEEDS_MANAGER, reason=TextRequest.UnreadReason.UNSURE)
        outcome.reply = without_promises(answer)
        outcome.answer, outcome.raw = {"why": "za dużo pytań", **raw}, raw
    else:
        sure = confirmed(answered, row.text)
        outcome = _checked_preferences(
            reply,
            row,
            people,
            shift_types,
            previous,
            raw,
            answer,
            HOURS_READY_REPLY if hours else "",
            can_ask=can_ask,
            sure=sure,
            positions=positions,
            locations=locations,
            today=today,
            doubt="" if sure or not other_day else "inny dzień tygodnia niż w wiadomości",
        )
        only_passed_on = reply.leave_to_manager and not (reply.preferences or reply.hours_changes or has_cards)
        waits = outcome.status == TextRequest.Status.NEEDS_MANAGER and passes_on is None and can_ask
        if waits and only_passed_on and _only_asks(row.text):
            outcome = _asking(ASK_TO_PASS_ON, without_promises(answer), raw, "pytanie, nie prośba")
    if answering:
        outcome.answer_to = answered
        if outcome.status == TextRequest.Status.NEEDS_MANAGER and not outcome.reply:
            # The person answered and is still not understood: say why the manager reads it now (Prelint on #68).
            outcome.reply = STILL_UNSURE_REPLY
    outcome.hours_reports = hours
    if hours_notes:
        if not hours:
            outcome.reply = without_promises(outcome.reply)  # "Przygotowałem zgłoszenie…" with no report below
        outcome.reply = readings.joined(outcome.reply, *hours_notes)
        if (
            not hours
            and outcome.status == TextRequest.Status.ANSWERED
            and outcome.reply.startswith(NOT_UNDERSTOOD_REPLY)
        ):
            outcome.reply = " ".join(hours_notes)
    used = [(module, cards, notes) for module, cards, notes in prepared if cards or notes]
    if used:
        said = "" if outcome.reply.startswith(NOT_UNDERSTOOD_REPLY) else outcome.reply
        for module, cards, notes in used:
            said = module.words(said, cards, notes)
            if module is giveaway and cards:
                said = giveaway.with_a_call(said, row.text)
        outcome.cards = [card for _, cards, _ in used for card in cards]
        added = [words for module, cards, notes in used for words in (module.ready(cards), *notes)]
        outcome.reply = readings.joined(said, *added)
    if leave.to_manager and outcome.status == TextRequest.Status.NEEDS_MANAGER:
        outcome.reply = readings.joined(outcome.reply, leave_asking.TO_MANAGER)
        outcome.tell_managers = outcome.tell_managers or leave.arranged
    return outcome


def _marks_asked_for(reply: llm.EmployeeReply, row: TextRequest, alone: bool) -> list[llm.CalendarMark]:
    """The days to mark in the calendar, without "nie mogę" that is also saved as a request: the request has a button
    of its own for the same days."""
    if alone:
        readings.weekdays_as_written(reply.calendar_changes, row.text, reply.answer)
    if any(p.type == "wolne_dni" and p.cannot for p in reply.preferences):
        return [mark for mark in reply.calendar_changes if mark.state != AvailabilityState.CANNOT]
    return reply.calendar_changes


# The model's own words about a complaint ("nie przekazuję tej wiadomości kierownikowi"): the app keeps them true.
NOT_PASSED_ON = re.compile(r"\bnie (?:przekaż|przekazuj|przekaza)\w*[^.!?]{0,40}\bkierowni", re.I)
COMPLAINT_NOTE = (
    "Z tej wiadomości nic nie zapisuję, bo kierownik widzi treść wiadomości z prośbami. Prośbę do grafiku napisz "
    "osobno."
)


def _kept_from_the_manager(reply: llm.EmployeeReply, answer: str, raw: dict[str, Any]) -> _Outcome:
    """A complaint about the manager: only an answer, which managers never see. A saved wish or a question whose
    answer goes to the manager would show them the whole message (24.12.2026)."""
    outcome = _Outcome(TextRequest.Status.ANSWERED)
    said = readings.kept(answer, lambda x: NOT_PASSED_ON.search(x) or not _PROMISE.search(x))
    has_cards = reply.give_away or reply.take_shift or reply.calendar_changes or reply.leave_days
    asked = reply.preferences or reply.hours_changes or has_cards or reply.question
    outcome.reply = readings.joined(said, COMPLAINT_NOTE) if asked else said
    outcome.raw = raw
    return outcome


_ASKS_TOO = re.compile(r"(?:napisz|podaj|powiedz|wskaż|daj znać|odpowiedz)\b", re.I)


def _without_the_question(answer: str, question: str) -> str:
    """The model's words above a question, without the sentences that ask it too: "Nie widzę nikogo o imieniu Krzyś.
    Podaj imię i nazwisko." stood above "Nie widzę nikogo o imieniu Krzyś. Kogo masz na myśli?" (29.12.2026)."""
    asked = set(re.findall(r"\w{4,}", question.lower()))

    def repeats(sentence: str) -> bool:
        words = re.findall(r"\w{4,}", sentence.lower())
        return len(words) > 4 and sum(word in asked for word in words) * 2 >= len(words)

    return readings.kept(answer, lambda x: not (_ASKS_TOO.match(x) or repeats(x)))


def _asking(question: str, answer: str, raw: dict[str, Any], why: str = "") -> _Outcome:
    """A question back to the person instead of a reading: nothing of the message is saved until they answer.
    `why`: set when the app asks by itself (kept in `assistant_answer` to see why it asked)."""
    outcome = _Outcome(TextRequest.Status.ANSWERED)
    outcome.question, outcome.reply, outcome.raw = question, _without_the_question(answer, question), raw
    if why:
        outcome.answer = {"why": why, **raw, "question": question}
    return outcome


def _clause(summary: str) -> str:
    """A summary inside a sentence: no full stop, lower case unless it starts with "Ty"."""
    summary = summary.strip().rstrip(".")
    return summary if summary.startswith("Ty ") else summary[:1].lower() + summary[1:]


def _checked_preferences(
    reply: llm.EmployeeReply,
    row: TextRequest,
    people: dict[str, str],
    shift_types: dict[str, str],
    previous: list[TextRequest],
    raw: dict[str, Any],
    answer: str,
    ready: str,
    can_ask: bool = False,
    sure: bool = False,
    positions: dict[str, list[str]] | None = None,
    locations: dict[str, list[str]] | None = None,
    today: date | None = None,
    doubt: str = "",
) -> _Outcome:
    """`can_ask`: the app may ask the person to confirm a reading the assistant doubts (fewer than `MAX_QUESTIONS`
    questions in a row so far). `sure`: the person has just said "yes" to such a question, so a doubt is settled.
    `positions` / `locations`: the person's own positions / locations (name -> ids), the only ones a wish may name."""
    span = request_span(row)
    today = today or timezone.localdate()
    positions, locations = positions or {}, locations or {}
    parts, why, notes = [], "", []
    # Part of the message the manager reads although the rest is saved, and days that belong to another month.
    partial, other_days, offered = reply.leave_to_manager, set(), set()
    # "W czerwcu wolę poranki" in February's chat: only June's days, which this chat cannot save.
    named = _other_month(row.text, span, today)
    if named and reply.only_pauses and not reply.preferences:
        other_days |= named
    if len(reply.preferences) > MAX_PREFERENCES:
        partial = True
        notes.append(MANY_NOTE)
    for preference in reply.preferences[:MAX_PREFERENCES]:
        if why:
            break
        if (
            preference.type == "stanowisko"
            and len(positions) == 1
            and not preference.avoid_position
            and readings._lookup(preference.position, positions)
        ):
            notes.append(_one_position_note(positions))  # "only as a seller" for a seller only: nothing to keep
            continue
        if preference.type == "lokal" and len(locations) < 2:
            notes.append(ONE_LOCATION_NOTE)  # one location: nothing to choose
            continue
        if not preference.weekdays and preference.min_days is None:
            preference.dates = readings.range_as_written(preference.dates, row.text)
        outside = _outside(preference.dates, span)
        if outside:
            other_days |= outside
            offered |= outside if preference.type in OFFERS else set()
            preference.dates = [d for d in preference.dates if readings._parse_date(d) not in outside]
            if not preference.dates and not preference.weekdays:
                continue  # a wish about another month: the person writes it there
        if named and not preference.dates:
            other_days |= named
            offered |= named if preference.type in OFFERS else set()
            continue
        data, problem = _checked_preference(
            preference, span, people, shift_types, row.text, positions, locations, today
        )
        if data is None:
            why = problem
        else:
            parts.append(data)
            doubt = doubt or ("" if sure else problem)
    if doubt and not can_ask:
        why = why or doubt  # asked enough times: the manager reads it
    replacement, pausing, only_days = None, False, False
    if parts and not why and reply.replaces_request is not None:
        number = reply.replaces_request
        if 1 <= number <= len(previous):
            replacement = previous[number - 1]
            only_days = _only_single_days(replacement, parts, row.text)
            pausing = not only_days and _is_exception(replacement, parts, row)
            notes += _replacing_notes(replacement, parts, row, pausing=pausing, only_days=only_days)
        else:
            why = "niejednoznaczna korekta"
    if (
        not parts
        and not why
        and not named
        and reply.only_pauses
        and (paused := _paused_by(reply, previous, row)) is not None
    ):
        when = "okresie" if row.period_id else "miesiącu"
        what = _clause(str((paused.interpretation or {}).get("summary") or paused.text[:120]))
        outcome = _Outcome(TextRequest.Status.INTERPRETED)
        outcome.interpretation = {
            "type": TextRequest.PAUSE,
            "lasting": False,
            "summary": f"W tym {when} przerwa w prośbie na stałe („{what}”), potem znów obowiązuje.",
        }
        if reply.leave_to_manager:
            outcome.interpretation["partial"] = True
            notes.append(PARTIAL_NOTE)
        if notes:
            outcome.interpretation["notes"] = notes
        outcome.lasting, outcome.replacement, outcome.pausing = False, paused, True
        outcome.reply, outcome.raw = answer, raw
        return outcome
    if why:
        # The model believed it understood, the app could not check it: the manager reads the text as written.
        outcome = _Outcome(TextRequest.Status.NEEDS_MANAGER, reason=TextRequest.UnreadReason.UNSURE)
        outcome.answer, outcome.raw = {"why": why, **raw}, raw
        # What the person also asked about is still answered; words about saving would not be true.
        outcome.reply = without_promises(answer)
        if why == OTHER_POSITION:
            outcome.reply = _other_position_note(positions)
        return outcome
    if doubt:
        # The reading may be right, but the assistant itself doubts it: the person confirms or corrects it first.
        what = _clause(_combined(parts, row)["summary"])
        return _asking(CONFIRM_QUESTION.format(what=what), without_promises(answer), raw, doubt)
    out = _published_elsewhere(row, today) & other_days if other_days else set()
    far = {d for d in other_days - out if (d.year - today.year) * 12 + d.month - today.month > CALENDAR_MONTHS_AHEAD}
    partial = partial or bool(out)
    for note, days in (
        (PAST_NOTE, [d for d in other_days if d < today]),
        (PUBLISHED_NOTE, out - offered),
        (PUBLISHED_OFFER_NOTE, out & offered),
        (OTHER_MONTH_NOTE, [d for d in other_days if d >= today and d not in out | far]),
        (FAR_MONTH_NOTE, far),
    ):
        if days:
            notes.append(note.format(days=readings._date_words(days)))
    closed = published_days(row) if parts else set()
    late = [part for part in parts if _all_published(part, closed, span, today)]
    parts = [part for part in parts if part not in late]
    if late and not parts:
        outcome = _Outcome(TextRequest.Status.NEEDS_MANAGER, reason=TextRequest.UnreadReason.UNSURE)
        said = "" if "opublikowan" in answer.casefold() else without_promises(answer)
        offer = all(part["type"] in OFFERS for part in late)
        outcome.reply = readings.joined(said, PUBLISHED_OFFER_REPLY if offer else PUBLISHED_REPLY, *notes)
        outcome.answer, outcome.raw = {"why": "grafik już opublikowany", **raw}, raw
        outcome.tell_managers = True
        return outcome
    if parts:
        outcome = _Outcome(TextRequest.Status.INTERPRETED)
        outcome.interpretation = _combined(parts, row)
        outcome.lasting = any(part["lasting"] for part in parts)
        if (until := _until_month(row.text, span)) and TextRequest.part_can_last(parts[0]):
            # "Do końca czerwca": it goes on by itself and ends with June.
            for part in (part for part in parts if TextRequest.part_can_last(part)):
                part["lasting"] = True
            outcome.interpretation, outcome.lasting, outcome.ends_from = _combined(parts, row), True, until
        elif not outcome.lasting and _more_months(row.text, span):
            notes.append(ONE_MONTH_NOTE.format(month=tools.MONTH_NAMES[span[0].month - 1]))
        if reply.leave_to_manager:
            notes.append(PARTIAL_NOTE)
        if days := sorted(_published_part([*late, *parts], closed, span, today)):
            # Some of these days are in a schedule that is already out: the manager decides about them.
            partial = outcome.tell_managers = True
            offer = all(
                part["type"] in OFFERS for part in [*late, *parts] if _published_part([part], closed, span, today)
            )
            notes.append((PUBLISHED_OFFER_NOTE if offer else PUBLISHED_NOTE).format(days=readings._date_words(days)))
        elif closed and all(part["lasting"] for part in parts) and _days_ahead({}, span, today) <= closed:
            notes.append(PUBLISHED_LASTING_NOTE)
        if partial:
            # Part of the message is no setting: what could be set is saved, the rest the manager reads.
            outcome.interpretation["partial"] = True
        if notes := list(dict.fromkeys([*outcome.interpretation.get("notes", []), *notes])):
            outcome.interpretation["notes"] = notes
        outcome.tell_managers = outcome.tell_managers or bool(out)
        if _one_month_only(row.text) and any(p.lasting for p in reply.preferences):
            answer = _without_lasting(answer)
        buttons = any(part.get("cannot") for part in parts)
        outcome.reply = NOTHING_MORE.sub(lambda m: f" {m['next'].upper()}", answer).strip() if buttons else answer
        outcome.replacement, outcome.pausing, outcome.only_days = replacement, pausing, only_days
        outcome.raw = raw
        return outcome
    if reply.leave_to_manager or out:
        outcome = _Outcome(TextRequest.Status.NEEDS_MANAGER, reason=TextRequest.UnreadReason.UNSURE)
        outcome.reply = readings.joined(without_promises(answer) if notes else answer, *notes)
        outcome.tell_managers = bool(out)
        outcome.answer, outcome.raw = {"why": "nie pasuje do żadnego typu", **raw}, raw
        return outcome
    outcome = _Outcome(TextRequest.Status.ANSWERED)
    outcome.reply = answer or ready or ("" if notes else NOT_UNDERSTOOD_REPLY)
    outcome.raw = raw
    if reply.only_pauses or reply.replaces_request is not None:
        outcome.reply = without_promises(outcome.reply)  # "Zapisałem przerwę" with nothing saved
        outcome.reply = outcome.reply or ("" if notes else NOT_UNDERSTOOD_REPLY)
    if notes:
        outcome.reply = without_promises(outcome.reply)
        saved = [] if other_days else ["Tej prośby nie zapisuję."]
        outcome.reply = readings.joined(outcome.reply, *notes, *saved)
    return outcome


def _outside(dates: list[str], span: tuple[date, date]) -> set[date]:
    """The days of a wish outside the period or month of the message."""
    days = {d for d in map(readings._parse_date, dates) if d is not None}
    return {d for d in days if not span[0] <= d <= span[1]}


def _month_is_out(row: TextRequest, today: date) -> bool:
    """Whether every day from today on in the period or month of the message is in a published schedule."""
    ahead = _days_ahead({}, request_span(row), today)
    return bool(ahead) and ahead <= published_days(row)


def _days_ahead(part: dict[str, Any], span: tuple[date, date], today: date) -> set[date]:
    """The days from today on a wish is about; all of them for one without days."""
    start = max(span[0], today)
    if readings.has_days(part):
        return readings.dates_in(part, start, span[1])
    return {start + timedelta(days=n) for n in range(max(0, (span[1] - start).days + 1))}


def _all_published(part: dict[str, Any], closed: set[date], span: tuple[date, date], today: date) -> bool:
    """Whether the generator will never use the wish: only for this month, and all its days are published."""
    days = _days_ahead(part, span, today)
    return bool(closed) and not part["lasting"] and bool(days) and days <= closed


def _published_part(parts: list[dict[str, Any]], closed: set[date], span: tuple[date, date], today: date) -> set[date]:
    """Concrete days of the wishes that are in a published schedule."""
    named = [part for part in parts if part.get("dates") or (part.get("weekdays") and not part["lasting"])]
    return closed & {day for part in named for day in _days_ahead(part, span, today)}


def _paused_by(reply: llm.EmployeeReply, previous: list[TextRequest], row: TextRequest) -> TextRequest | None:
    """The lasting request that the message only switches off for its own period or month (also one written for the
    same month: until 27.12.2026 such a pause saved nothing)."""
    number = reply.replaces_request
    if number is None or not 1 <= number <= len(previous):
        return None
    old = previous[number - 1]
    return old if old.lasting and old.status in TextRequest.SAVED else None


EXCEPTION_WORDS = re.compile(r"\bwyj[ąa]tk|\bprzerw|\bjednorazow|\btym razem|\bna razie", re.I)


def _only_single_days(old: TextRequest, parts: list[dict[str, Any]], text: str) -> bool:
    """An exception for single days of a lasting request ("w kwietniu wyjątkowo mogę w piątek 16.04"): the request
    stays, only those days are left out. "Zamiast piątków 16.04 i 23.04" takes its place for the whole month."""
    return (
        old.lasting
        and old.status in TextRequest.SAVED
        and all(part.get("dates") and not part.get("weekdays") and not part["lasting"] for part in parts)
        and not re.search(r"\bzamiast", text, re.I)
    )


def _is_exception(old: TextRequest, parts: list[dict[str, Any]], row: TextRequest) -> bool:
    """A new wish only for this period or month next to a lasting request: the request comes back afterwards. The same
    wish said again only for this month ("te piątki to jednak tylko w lutym") is a correction."""
    if not old.lasting or old.status not in TextRequest.SAVED or any(part["lasting"] for part in parts):
        return False
    if not facts.same_chat(old, row):
        return True
    reading = old.interpretation or {}

    def wishes(rows: list[dict[str, Any]]) -> list[str]:
        words = [str(part.get("part_summary") or part.get("summary") or "") for part in rows]
        return sorted(word.casefold().strip(" .") for word in words)

    if wishes(parts) == wishes([reading, *(reading.get("more") or [])]):
        return False
    return _one_month_only(row.text) or bool(EXCEPTION_WORDS.search(row.text))


def _replacing_notes(
    old: TextRequest, parts: list[dict[str, Any]], row: TextRequest, *, pausing: bool, only_days: bool
) -> list[str]:
    """What a correction takes away beyond what the person may expect: the rest of a request with more wishes; and
    that a lasting request comes back when the new wish is only for this month."""
    reading = old.interpretation or {}
    summary = _clause(str(reading.get("summary") or old.text[:120]))
    if only_days:
        return [f"Prośba na stałe („{summary}”) zostaje, poza tymi dniami."]
    if pausing:
        return [
            f"Prośba na stałe („{summary}”) ma teraz przerwę, a po tym {'okresie' if row.period_id else 'miesiącu'} "
            "znów obowiązuje."
        ]
    if len(parts) < 1 + len(reading.get("more") or []):
        return [
            f"To zastępuje całą wcześniejszą prośbę („{summary}”). Jeśli coś z niej ma zostać, napisz to jeszcze raz."
        ]
    return []


MAX_HOURS_REPORTS = 3
HOURS_READY_REPLY = "Przygotowałem zgłoszenie innych godzin. Sprawdź je niżej i wyślij kierownikowi."


def _hours_problem(day: date | None, text: str) -> str:
    where = f" na {WEEKDAY_SHORT[day.weekday()]} {day:%d.%m}" if day else ""
    return f"Nie przygotowałem zgłoszenia godzin{where}: {text}"


def _runs_into(moments, shift) -> bool:
    return moments[0] < shift.end_at and moments[1] > shift.start_at


def _clock(text: str):
    """'' -> None (the hour does not change); "GG:MM" -> time; anything else raises a Polish HttpError."""
    from apps.worktime.services import parse_time

    text = (text or "").strip()
    if text in ("24:00", "24.00"):
        text = "0:00"  # midnight as an end
    return parse_time(text) if text else None


def _given_hours(assignments: list, start, end) -> list[tuple[Any, Any, Any]]:
    """(assignment, start, end) for published shifts of one person on one day; a missing hour is the one that
    counts now. With two shifts that day, only the one the hours run into."""
    from apps.worktime import services as worktime

    current = worktime.worked_hours(assignments)
    rows = []
    for assignment in assignments:
        tz = ZoneInfo(assignment.shift.location.timezone)
        worked = current[assignment.pk]
        rows.append(
            (
                assignment,
                start or worked.start_at.astimezone(tz).time().replace(second=0, microsecond=0),
                end or worked.end_at.astimezone(tz).time().replace(second=0, microsecond=0),
            )
        )
    if len(rows) > 1:
        rows = [r for r in rows if _runs_into(worktime.resolve(r[0].shift, r[1], r[2]), r[0].shift)]
    if len(rows) > 1 and (start is None) != (end is None):
        # "został do 22" after 6–10 and 14–20: the shift that ends (starts) nearest to the hour given.
        def distance(row) -> float:
            shift, (begins, ends) = row[0].shift, worktime.resolve(row[0].shift, row[1], row[2])
            return abs((ends - shift.end_at if start is None else begins - shift.start_at).total_seconds())

        nearest = min(map(distance, rows))
        rows = [r for r in rows if distance(r) == nearest]
    return rows


def checked_hours(
    items: list[llm.HoursReport], row: TextRequest, today: date
) -> tuple[list[dict[str, Any]], list[str]]:
    """The assistant's reports of other hours, checked against the person's published shifts as the endpoint
    checks them: (proposals to show with "Wyślij kierownikowi", sentences about the ones that cannot be sent)."""
    from apps.scheduling.models import Assignment, ScheduleVersion
    from apps.worktime import services as worktime

    proposals: dict[str, dict[str, Any]] = {}
    notes: list[str] = []
    for item in items[:MAX_HOURS_REPORTS]:
        day = readings._parse_date(item.date)
        try:
            start, end = _clock(item.start_time), _clock(item.end_time)
        except HttpError:
            notes.append(_hours_problem(day, "nie rozumiem godzin. Zgłoś je w „Mój grafik” przy zmianie."))
            continue
        if day is None or (start is None and end is None):
            notes.append(_hours_problem(day, "nie rozumiem dnia albo godzin. Zgłoś je w „Mój grafik” przy zmianie."))
            continue
        candidates = list(
            Assignment.objects.for_company(row.company_id)
            .filter(
                employee_id=row.employee_id,
                shift__version__status=ScheduleVersion.Status.PUBLISHED,
                shift__date=day,
            )
            .select_related("shift__version", "shift__location", "shift__position")
        )
        if not candidates:
            notes.append(_hours_problem(day, "nie widzę Twojej zmiany tego dnia w opublikowanym grafiku."))
            continue
        found = _given_hours(candidates, start, end)
        if len(found) != 1:
            notes.append(_hours_problem(day, "masz tego dnia kilka zmian. Zgłoś godziny w „Mój grafik”."))
            continue
        assignment, start, end = found[0]
        try:
            start_at, end_at = worktime.check_report(assignment, start, end, today=today)
        except HttpError as exc:
            notes.append(_hours_problem(day, exc.message[:1].lower() + exc.message[1:]))
            continue
        shift = assignment.shift
        tz = ZoneInfo(shift.location.timezone)
        planned_start, planned_end = worktime.planned_hours(assignment)
        proposals[str(assignment.pk)] = {
            "assignment_id": str(assignment.pk),
            "period_id": str(shift.version.period_id),
            "slot_key": shift.slot_key,
            "date": day.isoformat(),
            "start_time": worktime.local_time(start_at, tz),
            "end_time": worktime.local_time(end_at, tz),
            "planned_start_time": worktime.local_time(planned_start, tz),
            "planned_end_time": worktime.local_time(planned_end, tz),
            "difference": round(((end_at - start_at) - (planned_end - planned_start)).total_seconds() / 60),
            "location_name": shift.location.name,
            "position_name": shift.position.name,
            "reason": item.reason.strip()[: worktime.REASON_MAX],
        }
    if len(items) > MAX_HOURS_REPORTS:
        notes.append(f"Przygotowałem najwyżej {MAX_HOURS_REPORTS} zgłoszenia. Resztę zgłoś w „Mój grafik”.")
    return list(proposals.values()), notes


OTHER_POSITION = "stanowisko spoza stanowisk tej osoby"
ONE_LOCATION_NOTE = (
    "Pracujesz w jednym lokalu, więc nie ma czego wybierać. O pracy w innym lokalu decyduje kierownik: napisz do niego."
)


def _checked_preference(
    preference: llm.Preference,
    span: tuple[date, date],
    people: dict[str, str],
    shift_types: dict[str, str],
    text: str,
    positions: dict[str, list[str]] | None = None,
    locations: dict[str, list[str]] | None = None,
    today: date | None = None,
) -> tuple[dict[str, Any] | None, str]:
    """(checked part of an interpretation, "") or (None, why it cannot be used). A reading the assistant itself
    doubts (confidence below `ASSISTANT_MIN_CONFIDENCE`) comes with why as well, (data, "pewność 0.40"): the person is
    asked to confirm it. `span`: the days it can be about."""
    start, end = span[0].isoformat(), span[1].isoformat()
    confidence = min(1.0, max(0.0, float(preference.confidence)))
    if any(not start <= d <= end for d in preference.dates):
        return None, "dni spoza okresu"
    if preference.type != "wolne_weekendy":
        preference.dates, preference.weekdays = readings.weekdays_in_ranges(preference.dates, preference.weekdays, span)
    data = readings.clean(
        type=preference.type,
        person=preference.person,
        shift_type=preference.shift_type,
        avoid=preference.avoid_shift_type or preference.avoid,
        max_hours=preference.max_hours,
        max_shifts=preference.max_shifts,
        target_hours=preference.target_hours or None,
        at_least=preference.hours_meaning == "at_least",
        prefer_weekdays=preference.prefer_weekdays,
        hours_period=readings.hour_scope(
            preference.hours_period,
            text,
            preference.target_hours if preference.type == "cel_godzin" else preference.max_hours,
        ),
        dates=preference.dates,
        weekdays=preference.weekdays,
        min_days=preference.min_days,
        shifts_per_day=preference.shifts_per_day,
        position=preference.position,
        avoid_position=preference.avoid_position,
        rather=preference.rather,
        from_time=preference.from_time,
        to_time=preference.to_time,
        count=preference.count,
        out_of=preference.out_of,
        next_shift_type=preference.next_shift_type,
        location=preference.location,
        same_day=preference.same_day,
        closing=preference.closing,
        shift_hours=preference.shift_hours,
        people=people,
        shift_types=shift_types,
        positions=positions,
        locations=locations,
    )
    if data is None:
        if preference.type == "stanowisko":
            return None, OTHER_POSITION
        return None, "osoba, zmiana, godziny lub dni nie pasują do lokalu"
    doubt = f"pewność {confidence:.2f}" if confidence < settings.ASSISTANT_MIN_CONFIDENCE else ""
    if data["weekdays"] and data["dates"]:
        _join_days(data, span, today)
    # Concrete days belong to their month: only a wish without them carries over to later periods.
    lasting = bool(preference.lasting) and not data["dates"] and not _one_month_only(text)
    if preference.cannot and data["type"] == "wolne_dni" and not data.get("min_days"):
        # Days the calendar can mark: dates, weekdays of this period, or (lasting, since 27.11.2026) weekdays of every
        # later month too, offered again in each. "Albo 24, albo 31" (min_days) is no day to mark.
        data["cannot"] = True
    if readings.calendar_only(data) and not data.get("cannot"):
        # Hours are kept only for "nie mogę", marked in the calendar as "mogę" outside them; a softer "wolę nie od 9
        # do 11" is pora_dnia.
        return None, "godziny bez „nie mogę”"
    data["lasting"] = lasting
    summary = readings.describe(
        data,
        "Ty" if data["type"] in ("unikaj_osoby", "preferuj_osobe") else "",
        {pid: name for name, pid in people.items()},
        {sid: name for name, sid in shift_types.items()},
    ).lstrip(": ")
    data.update(level=preference.level, confidence=round(confidence, 2), summary=_sentence(summary))
    return data, doubt


LASTING_WORDS = re.compile(
    r"\bsta[łl][aey]|\bzawsze|\bnigdy|\bodt[ąa]d|\bod teraz|\bdo odwo[łl]ania|\bka[żz]dym miesi[ąa]c|\bco miesi[ąa]c"
    r"|\bzaczynam\b|\bzaczynaj[ąa] mi",  # "w marcu zaczynam studia, więc w piątki nie mogę"
    re.I,
)


def _one_month_only(text: str) -> bool:
    """The person names one month for the wish ("w lutym wolę popołudnia"), whatever the model made of it: it read
    such words once as lasting, once not (24.12.2026). "Od lutego" starts something that goes on."""
    if LASTING_WORDS.search(text):
        return False
    before = [text[: match.start()].casefold().split()[-1:] for match in tools.MONTH_WORD.finditer(text)]
    if ["od"] in before:
        return False
    return any(word in (["w"], ["we"], ["na"]) for word in before) or "w tym miesiącu" in text.casefold()


def _months_named(text: str) -> list[tuple[str, int]]:
    """Months written in the text, each with the word before it: [("w", 6)] for "w czerwcu"."""
    return [
        ((text[: match.start()].casefold().split() or [""])[-1], int(match.lastgroup[1:]))
        for match in tools.MONTH_WORD.finditer(text)
    ]


def _other_month(text: str, span: tuple[date, date], today: date) -> set[date]:
    """The days ahead of the one month the person names when it is not the month of the chat ("w czerwcu wolę
    poranki" written in February's); empty when they name none, this one too, something that goes on, or a month
    that has just passed ("w listopadzie było ciężko, więc…")."""
    named = _months_named(text)
    months = {month for _, month in named}
    if len(months) != 1 or months & {span[0].month, span[1].month} or LASTING_WORDS.search(text):
        return set()
    if any(word not in ("w", "we", "na") for word, _ in named):
        return set()
    [month] = months
    first = date(today.year + (month < today.month), month, 1)
    if first > today + timedelta(days=270):
        return set()
    days = {first + timedelta(days=n) for n in range(31)}
    return {day for day in days if day.month == month and day >= today}


def _more_months(text: str, span: tuple[date, date]) -> bool:
    """The month of the chat named together with others ("w lutym i w marcu")."""
    named = [month for word, month in _months_named(text)]
    here = {span[0].month, span[1].month}
    return bool(here & set(named) and set(named) - here) and not LASTING_WORDS.search(text)


def _until_month(text: str, span: tuple[date, date]) -> date | None:
    """ "Do końca czerwca" (a month after the chat's): the first day the wish no longer counts, 1 July."""
    named = _months_named(text)
    if len(named) != 1 or not re.search(r"\bdo\s+końca\s+\w+", text, re.I) or named[0][0] != "końca":
        return None
    month, here = named[0][1], span[1]
    if month == here.month:
        return None
    last = date(here.year + (month < here.month), month, 1)
    return (last + timedelta(days=32)).replace(day=1)


def _without_lasting(answer: str) -> str:
    """The model's sentences without those saying a wish goes on after the month, when the app saved it for one."""
    lasting = re.compile(r"\bna stałe|\b(?:kolejn|następn)\w* miesi", re.I)
    return readings.kept(answer, lambda x: not lasting.search(x))


def _join_days(data: dict[str, Any], span: tuple[date, date], today: date | None) -> None:
    """Weekdays and dates in one wish. "w piątki" with every Friday listed too: the weekdays already say it. With only
    some Fridays listed the person means those ("w piątki 5.02 i 12.02"), so the weekday goes."""
    first = max(span[0], today) if today else span[0]
    listed = {d for d in map(readings._parse_date, data["dates"]) if d is not None}
    repeated = {d for d in listed if d.weekday() in data["weekdays"]}
    if not repeated:
        return  # "w piątki i 24.12": both
    if readings.dates_in({"weekdays": data["weekdays"]}, first, span[1]) <= repeated:
        data["dates"] = [d.isoformat() for d in sorted(listed - repeated)]
    else:
        data["weekdays"] = [w for w in data["weekdays"] if all(d.weekday() != w for d in repeated)]


def _sentence(text: str) -> str:
    text = text.strip().rstrip(".")
    return f"{text[:1].upper()}{text[1:]}." if text else ""


def _combined(parts: list[dict[str, Any]], row: TextRequest) -> dict[str, Any]:
    """The first part at the top (as single readings always were), the others in `more`, one summary for all."""
    first = dict(parts[0])
    notes = shift_notes(parts, row)
    if own := readings.weeks_with_own_number(parts, *request_span(row)):
        days = readings._date_words(own)
        notes.append(f"W dniach {days} obowiązuje osobna liczba z tej prośby, a w pozostałych ta ogólna.")
    if len(parts) > 1:
        first["more"] = [dict(part) for part in parts[1:]]
        first["part_summary"] = first["summary"]

        def clause(n: int, summary: str) -> str:
            summary = summary.rstrip(".")
            return summary if n == 0 or summary.startswith("Ty ") else summary[:1].lower() + summary[1:]

        first["summary"] = _sentence("; ".join(clause(n, part["summary"]) for n, part in enumerate(parts)))
    if notes:
        first["notes"] = notes
    return first


def shift_notes(parts: list[dict[str, Any]], row: TextRequest) -> list[str]:
    """A shift preference about a shift the person's positions never staff changes nothing: say so."""
    shift_ids = {
        part["shift_type"]
        for part in parts
        if part.get("type") in ("typ_zmiany", "limit_zmian") and part.get("shift_type")
    }
    if not shift_ids:
        return []
    staffed = {
        str(pk)
        for model in (StaffingRule, SpareStaffingRule)
        for pk in model.objects.for_company(row.company_id)
        .filter(position__in=row.employee.positions.all(), count__gt=0)
        .values_list("shift_type_id", flat=True)
    }
    names = {
        str(pk): name
        for pk, name in ShiftType.objects.for_company(row.company_id).filter(pk__in=shift_ids).values_list("pk", "name")
    }
    # "Only this shift" leaves nothing the generator could give; "not this one" or a limit is met anyway.
    only = {part["shift_type"] for part in parts if part.get("type") == "typ_zmiany" and not part.get("avoid")}
    return [
        f"Na Twoim stanowisku nie ma zmiany „{names.get(pk, '?')}”, więc "
        + ("tej prośby nie da się spełnić. Popraw ją." if pk in only else "ta prośba niczego nie zmieni.")
        for pk in sorted(shift_ids)
        if pk not in staffed
    ] + [
        f"Na Twoim stanowisku są tylko zmiany „{names.get(pk, '?')}”, więc ta prośba niczego nie zmieni."
        for pk in sorted(only)
        if staffed == {pk}
    ]


def fail_stale_messages(now=None) -> int:
    """Messages whose job was lost: employee requests go to the manager (who can hand them over again), manager
    commands fail with a message. Run by a periodic job; it never generates or changes a schedule."""
    now = now or timezone.now()
    cutoff = now - STALE_AFTER
    requests = TextRequest.objects.filter(  # periodic job over all companies
        Q(processing_started_at__lt=cutoff) | Q(processing_started_at__isnull=True, updated_at__lt=cutoff),
        status=TextRequest.Status.NEW,
    ).update(
        status=TextRequest.Status.NEEDS_MANAGER,
        unread_reason=TextRequest.UnreadReason.FAILED,
        assistant_answer={"error": "stale"},
        updated_at=now,
    )
    stale = AssistantCommand.objects.filter(  # periodic job over all companies
        Q(processing_started_at__lt=cutoff) | Q(processing_started_at__isnull=True, created_at__lt=cutoff),
        status=AssistantCommand.Status.QUEUED,
    )
    for row in stale.filter(attachment__has_key="text").only("pk", "attachment"):
        AssistantCommand.objects.filter(pk=row.pk).update(attachment=drop_file_text(row.attachment))
    commands = stale.update(status=AssistantCommand.Status.FAILED, assistant_answer={"error": "stale"})
    return requests + commands


# --------------------------------------------------------------------------------------------- manager commands


def _month_start():
    return timezone.localtime().replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def submit_command(
    ctx: TenantContext,
    location: Location,
    text: str,
    period_id=None,
    attachment: dict | None = None,
    client_message_id=None,
    screen_period_id=None,
) -> AssistantCommand:
    """Save the command and defer the assistant's job in one transaction (or mark it "assistant is off").
    `attachment`: a file the manager sent, as {"name", "text"} (its text, read in the request).
    `screen_period_id`: the period on the manager's screen, which "ten grafik" means."""
    text = text.strip()
    if not text:
        raise HttpError(400, "Napisz, co ma się zmienić.")
    limit = settings.ASSISTANT_COMMANDS_MONTHLY_LIMIT  # 0 = no limit
    with transaction.atomic():
        agreements.lock_location(location)
        if client_message_id is not None:
            existing = (
                ctx.qs(AssistantCommand)
                .filter(location=location, created_by=ctx.user, client_message_id=client_message_id)
                .first()
            )
            if existing is not None:
                return existing
        if limit and ctx.qs(AssistantCommand).filter(created_at__gte=_month_start()).count() >= limit:
            raise HttpError(429, "Wykorzystano miesięczny limit poleceń dla asystenta. Zasady możesz zmienić ręcznie.")
        rule_set = agreements.for_command(location, period_id)
        on_screen = agreements.target_period(location, screen_period_id) if screen_period_id is not None else None
        command = AssistantCommand.objects.for_company(ctx.company).create(
            company=ctx.company,
            location=location,
            text=text,
            created_by=ctx.user,
            rule_set=rule_set,
            screen_period=on_screen,
            attachment=attachment,
            client_message_id=client_message_id,
        )
        if llm.is_enabled():
            from apps.assistant.tasks import plan_assistant_command  # tasks import this module

            plan_assistant_command.defer(command_id=str(command.pk))
        else:
            command.status = AssistantCommand.Status.UNAVAILABLE
            command.attachment = drop_file_text(command.attachment)
            command.save(update_fields=["status", "attachment"])
    return command


def rules_scope(ctx: TenantContext, location: Location, rule_set=None):
    return agreements.scope(ctx, location, rule_set)


def _rule_items(sc) -> list:
    from apps.rules.api import RuleItemIn, _rules_out

    return [
        RuleItemIn(code=i.code, enabled=i.enabled, is_hard=i.is_hard, params=i.params) for i in _rules_out(sc).items
    ]


def _instructions(location: Location, rule_set=None) -> list[ManagerInstruction]:
    rows = ManagerInstruction.objects.for_company(location.company_id).filter(location=location, rule_set=rule_set)
    return list(rows.select_related("employee__membership__user").order_by("position", "created_at"))


def instruction_text(row: ManagerInstruction, names: dict[str, str], shift_names: dict[str, str]) -> str:
    description = readings.describe(
        readings.saved_reading(row.data, row.source_text),
        names.get(str(row.employee_id), "Osoba spoza lokalu"),
        names,
        shift_names,
    )
    return description + readings.legacy_hours_notice(row.data, row.source_text)


def command_context(
    location: Location,
    sc,
    today: date,
    instructions: list[ManagerInstruction],
    reports: list | None = None,
    managed: list[str] | None = None,
    written_at=None,
    volunteers: list | None = None,
) -> str:
    from apps.assistant import claims

    people = _people(location)
    names = {pid: label for label, pid in people.items()}
    shift_types = _shift_types(location)
    shift_names = {str(s.pk): s.name for s in shift_types}
    positions = (
        Position.objects.for_company(location.company_id)
        .filter(location=location, removed_at__isnull=True)
        .order_by("name")
    )
    position_names = {str(p.pk): p.name for p in positions}
    periods = list(
        SchedulePeriod.objects.for_company(location.company_id)
        .filter(location=location, end__gte=today - timedelta(days=62))
        .order_by("start")[:8]
    )
    period_words = (
        "; ".join(
            f"od {p.start.isoformat()} do {p.end.isoformat()} ({p.get_status_display()}, period_id={p.pk})"
            for p in periods
        )
        or "jeszcze żadnych"
    )
    lines = [
        _today_line(today),
        _now_line(location, written_at or timezone.now()),
        f"Bieżący lokal: {location.name}.",
        f"Okresy grafiku lokalu (ostatnie i przyszłe): {period_words}.",
        f"Osoby: {', '.join(people) or '(brak)'}.",
        f"Stanowiska: {', '.join(position_names.values()) or '(brak)'}.",
        *([f"Lokale tego kierownika (do zaproszeń i polecenia lokal): {', '.join(managed)}."] if managed else []),
        f"Zmiany: {_shift_lines(shift_types)}.",
        holidays_line([today, today + timedelta(days=92), *(p.end for p in periods)]),
        "",
        "Zasady z katalogu w tych ustaleniach (kolejność = ważność, 1 = najważniejsza; wyłączone są bez opisu, "
        "przeczytasz go w location_rules):",
    ]
    for place, item in enumerate(_rule_items(sc), start=1):
        rule = RULES_BY_CODE[item.code]
        hard = "bez wyjątków (twarda)" if item.is_hard else "miękka: generator może zrobić wyjątek"
        state = f"włączona, {hard}" if item.enabled else "wyłączona"
        settings_ = []
        for name, value in item.params.items():
            if name in NUMBER_PARAMS:
                settings_.append(f"liczba ({NUMBER_PARAMS[name][2]}): {value}")
            elif name == "position":
                settings_.append(f"stanowisko: {position_names.get(str(value), 'nie wybrano')}")
            elif name == "shift_type":
                settings_.append(f"zmiana: {shift_names.get(str(value), 'nie wybrano')}")
        extra = f"; {'; '.join(settings_)}" if settings_ else ""
        # A switched-off rule goes by its name; its description is a read away (docs/plan.md 94).
        about = f" {rule.description}" if item.enabled else ""
        lines.append(f"{place}. [{rule.code}] {rule.label}: {state}{extra}.{about}")
    lines += ["", "Polecenia o osobach (kolejność = ważność):"]
    for number, row in enumerate(instructions, start=1):
        lines.append(f"{number}. {instruction_text(row, names, shift_names)}")
    if not instructions:
        lines.append("(brak)")
    lines += ["", "Zgłoszenia innych godzin czekające na decyzję w tym lokalu (numery do hours_decisions):"]
    for number, (change, assignment) in enumerate(reports or [], start=1):
        reason = f" Powód: {change.reason}." if change.reason else ""
        lines.append(f"{number}. {_report_words(change, assignment)}.{reason}")
    if not reports:
        lines.append("(brak)")
    lines += ["", "Chętni na oddane zmiany tego lokalu, czekają na decyzję (numery do claim_decisions):"]
    lines += claims.lines_for(volunteers or [])
    return "\n".join(lines)


def agreements_line(rule_set) -> str:
    """Which period the plan changes: instructions about days outside it would change no schedule."""
    if rule_set is None or rule_set.period_id is None:
        return (
            "Ustalenia na okres: czekają na prośbę o dyspozycje (okresu jeszcze nie ma). Polecenia o osobach "
            "zaczną działać w pierwszym okresie, o którego dyspozycje kierownik poprosi."
        )
    period = rule_set.period
    return (
        f"Ustalenia na okres: od {period.start.isoformat()} do {period.end.isoformat()} "
        f"(period_id={period.pk}). Daty w poleceniach o osobach muszą leżeć w tym okresie."
    )


def screen_line(period: SchedulePeriod | None) -> str:
    """What "ten grafik" means: the period on the manager's screen, whatever period the agreements are for."""
    if period is None:
        return ""
    return (
        f"Na ekranie kierownika: okres od {period.start.isoformat()} do {period.end.isoformat()} "
        f"({period.get_status_display()}, period_id={period.pk}). „Ten grafik”, „ten miesiąc”, „tu” i pytania o grafik "
        "bez podanego okresu dotyczą właśnie jego: czytaj narzędziami dane tego okresu."
    )


def run_command(command_id: str, today: date | None = None) -> str:
    """Worker: ask the assistant, check its plan and save it for the manager to accept. Safe to run twice."""
    from apps.assistant import (
        claims,
        companywide,
        draft_button,
        leaves,
        location_days,
        own,
        rates,
        removals,
        supplements,
    )

    command = (
        AssistantCommand.objects.select_related(
            "location", "company", "rule_set__period", "screen_period", "created_by"
        )
        .filter(pk=command_id)  # worker: by id
        .first()
    )
    if command is None or command.status != AssistantCommand.Status.QUEUED:
        return "skipped"
    claimed = AssistantCommand.objects.filter(
        pk=command.pk, status=AssistantCommand.Status.QUEUED, processing_started_at__isnull=True
    ).update(processing_started_at=timezone.now())
    if not claimed:
        return "skipped"
    today = today or command.created_at.astimezone(ZoneInfo(command.location.timezone)).date()
    inviter = manager_context(command)
    if (
        inviter is None
        or not inviter.user.is_active
        or not inviter.managed_locations().filter(pk=command.location_id).exists()
    ):
        AssistantCommand.objects.filter(pk=command.pk, status=AssistantCommand.Status.QUEUED).update(
            status=AssistantCommand.Status.FAILED, attachment=drop_file_text(command.attachment)
        )
        return AssistantCommand.Status.FAILED
    status, plan, raw = AssistantCommand.Status.FAILED, None, None
    # Reads run as the manager who wrote: the assistant sees what they see in the app, nothing more.
    toolbox = (
        tools.manager_toolbox(
            command.created_by,
            command.company_id,
            command.location_id,
            locations={location.name: str(location.pk) for location in companywide.locations_of(inviter)},
        )
        if command.created_by is not None
        else None
    )
    usage = llm.Usage()
    try:
        sc = rules_scope(_SystemContext(command.company), command.location, command.rule_set)
        instructions = _instructions(command.location, command.rule_set)
        # Numbered once: the plan's "report 2" is the report the assistant saw as 2.
        reports = pending_hours(command.location)
        volunteers = claims.waiting(command.location)
        managed = (
            list(inviter.managed_locations().filter(archived_at__isnull=True).values_list("name", flat=True))
            if inviter
            else []
        )
        context = "\n".join(
            [
                agreements_line(command.rule_set),
                screen_line(command.screen_period),
                command_context(
                    command.location, sc, today, instructions, reports, managed, command.created_at, volunteers
                ),
                *companywide.context_lines(inviter),
                own.context_line(inviter, command.location),
                facts.command_history(command),
            ]
        )
        # The model never sees a phone number: they become marks ([TEL1]…) that the plan turns back into numbers.
        mask = people_list.PhoneMask()
        text = mask.hide(redact_accounts(command.text))
        attachment = command.attachment or {}
        if toolbox is not None:
            toolbox.check = lambda plan: (
                tools.check_answer(toolbox, plan.answer_source, plan.reply, command.text, context).problem
                or draft_button.problem(command.location, plan.reply, command.text, command.screen_period, today)
                if _only_replies(plan)
                else ""
            )
        with llm.tracking(usage):
            if attachment.get("text"):
                answer = llm.plan_command(
                    text,
                    context,
                    toolbox,
                    file_text=mask.hide(redact_accounts(attachment["text"]), file=True),
                    file_name=attachment.get("name", ""),
                )
            else:
                answer = llm.plan_command(text, context, toolbox)
            prepared = None
            if answer.topic == "app" and answer.settings_request.strip():
                # The other part of the assistant: only it can propose settings (docs/plan.md 88). A manager who is not
                # the owner changes with it only the rules and the days of their own locations (89, 95).
                rules_too = companywide.may_use(inviter)
                prepared = llm.plan_settings(
                    text,
                    answer.settings_request,
                    "\n".join(
                        [
                            _today_line(today),
                            f"Lokal, z którego jest rozmowa: {command.location.name}.",
                            *location_days.context_lines(inviter, command.location),
                            *companywide.context_lines(inviter),
                            *(companywide.catalog_lines() if rules_too else []),
                            facts.command_history(command),
                        ]
                    ),
                    tools.settings_toolbox(toolbox),
                )
            paid = None
            if answer.topic == "app" and answer.people_request.strip():
                # The part for rates: it gets the manager's own words and names, never what the everyday part read or
                # wrote (docs/plan.md 93), so `people_request` itself only says that it should run.
                paid = llm.plan_people(
                    text,
                    "\n".join(
                        [
                            _today_line(today),
                            *rates.context_lines(command.location),
                            *removals.context_lines(command.location),
                            *supplements.context_lines(command.location, today),
                            facts.people_history(command),
                        ]
                    ),
                )
        raw = answer.model_dump(mode="json")
        if prepared is not None:
            raw["settings"] = prepared.model_dump(mode="json")
        if paid is not None:
            raw["people"] = paid.model_dump(mode="json")
        period = command.rule_set.period if command.rule_set_id and command.rule_set.period_id else None
        status, plan = (
            AssistantCommand.Status.READY,
            check_plan(
                command.location,
                sc,
                answer,
                command.text,
                instructions,
                period=period,
                today=today,
                reports=reports,
                volunteers=volunteers,
                inviter=inviter,
                phones=mask,
                screen=command.screen_period,
                settings=prepared,
                said=facts.said_before(command),
                rate_answer=paid,
                written=[command.text, *facts.written_before(command)],
                asked_before=facts.last_question(command),
                leave_asked=leaves.asked_before(facts.last_plan(command)),
            ),
        )
        expected = attachment.get("csv_people_count")
        asked_to_invite = answer.invitations or re.search(r"zapro|zapraszaj|dodaj", command.text, re.I)
        if expected and asked_to_invite and not (plan.get("blocked") or plan.get("question")):
            invited = [*(plan.get("invites") or []), *(plan.get("manager_invites") or [])]
            included = people_list.count_planned_file_numbers(attachment["text"], invited)
            if included < expected:
                plan.setdefault("notes", []).append(
                    f"W planie uwzględniono {included} z {expected} pozycji rozpoznanych w CSV. "
                    "Przed zatwierdzeniem sprawdź listę zaproszeń."
                )
        if plan.get("informational") and plan.get("reply") and toolbox and _only_replies(answer):
            plan["reply"] = tools.verified_answer(toolbox, answer.answer_source, plan["reply"], command.text, context)
        if plan.get("reply"):
            if toolbox is not None:
                plan["reply"] = tools.right_requests(toolbox, plan["reply"], command.text)
            plan["reply"] = draft_button.without(
                command.location, plan["reply"], command.text, command.screen_period, today
            )
        for key in ("reply", "question"):
            if plan.get(key):
                plan[key] = right_words(tools.right_weekdays(plan[key], today))
    except llm.AssistantError as exc:
        logger.warning("assistant command %s failed: %s", command.pk, exc)
        raw = {"error": str(exc)}
    except Exception as exc:
        # Whatever goes wrong, the manager must get an answer instead of waiting forever.
        logger.exception("assistant command %s failed with an unexpected error", command.pk)
        raw = {**(raw or {}), "error": type(exc).__name__}
    if toolbox is not None and toolbox.calls:
        raw = {**(raw or {}), "tools": toolbox.calls}
    costs.record(
        usage,
        kind=AssistantUsage.Kind.MANAGER,
        company_id=command.company_id,
        location_id=command.location_id,
        user_id=command.created_by_id,
        message_id=command.pk,
    )
    AssistantCommand.objects.for_company(command.company_id).filter(
        pk=command.pk, status=AssistantCommand.Status.QUEUED
    ).update(status=status, plan=plan, assistant_answer=raw, attachment=drop_file_text(command.attachment))
    return status


class _SystemContext:
    """Enough of a tenant context for reading one company's rules in the worker (no user, no permissions)."""

    def __init__(self, company) -> None:
        self.company = company

    def qs(self, model):
        return model.objects.for_company(self.company)


def manager_context(command: AssistantCommand) -> TenantContext | None:
    """The manager who wrote, as they are now (invitations follow their rights at the time of the plan and of the
    acceptance); None when they are no longer a manager of the company."""
    if command.created_by_id is None:
        return None
    membership = (
        Membership.objects.for_company(command.company_id)
        .filter(user_id=command.created_by_id, role__in=[Role.OWNER, Role.MANAGER])
        .select_related("user", "company")
        .first()
    )
    # A hidden membership of an account that is no longer the Grafikomat team's opens nothing.
    return TenantContext(company=membership.company, membership=membership) if has_access(membership) else None


def _number_param(code: str) -> str | None:
    return next((name for name in RULES_BY_CODE[code].params if name in NUMBER_PARAMS), None)


# Like the availability calendar: an instruction about days further ahead is most likely a wrong year.
MAX_DAYS_AHEAD = 366
BLOCKED_REPLY = "Nie mogę tego zapisać. Powód jest niżej. Nic się nie zmieniło."
CHANGES_REPLY = "Proponuję zmiany wymienione niżej. Zapiszę je dopiero, gdy je zatwierdzisz."
NO_INVITES_REPLY = "Nikogo nowego nie zaproszę. Powód jest niżej."


# The model's name for a number it never saw ("Jan Testowy, [TEL1], Sprzedawca"); the plan's lines show the number.
PHONE_MARK = re.compile(r"(?:,\s*|[^\S\n]*\()?[^\S\n]*\[TEL\d+\]\)?")
# "Pominąłem [TEL1] i [TEL2], bo już pracują": people without a name are "te numery".
PHONE_MARKS = re.compile(r"(?<![\w,(])\[TEL\d+\](?:(?:,| i| oraz)\s*\[TEL\d+\])+")
# "zapiszę to w „Zasadach” lokalu": accepted rule changes go to the period's „Ustalenia”, as the note below says.
# Only what the app does ("zapiszę", "zapisze się"), never advice ("stały limit zapiszesz w „Zasadach”").
SAVED_IN_RULES = re.compile(
    r"(\b(?:zapiszę|zapisuję|zapiszą się|zapisze się)\b[^.]{0,40}?)w „Zasadach”(?: lokalu)?", re.I
)


def without_phone_marks(text: str) -> str:
    text = PHONE_MARKS.sub("te numery", text)
    # "(Sprzedawca, [TEL1])" keeps its closing bracket.
    return PHONE_MARK.sub(lambda m: ")" if m[0].endswith(")") and "(" not in m[0] else "", text)


def _without_arranging(reply: str) -> str:
    """The model's sentences without those about arranging a schedule or accepting a plan."""
    arranging = re.compile(r"\bu(?:kład|łoż|łóż)|zatwierdz|propon|przypięt", re.I)
    return readings.kept(reply, lambda x: not arranging.search(x))


def _without_proposals(reply: str) -> str:
    """The model's sentences without those that announce a change, when the app has to ask before it proposes one."""
    announces = r"\b(?:proponuj|przygotowa|zatwierdz|zapi[sz]|wpis|dopis|zamieni|zastąpi|gotowe)"
    return readings.kept(reply, lambda x: not re.search(announces, x, re.I))


# "Od razu mogę wpisać tylko Annę", "Ewa może ją zastąpić", "Do wpisania od razu: Ewa", "Bez przeszkód wpiszesz Ewę",
# "Ewa jest już wpisana": who could take a shift or has it, not a change that is being made.
_COULD = re.compile(
    r"\b(?:wpisać|dopisać|zamienić|zastąpić|zdjąć|(?:wpisan|dopisan|zastąpien)i[aeu]"
    r"|(?:wpisz|dopisz|zastąpi|zamieni|zdejmi)e?sz|(?:jest|są) (?:już )?wpisan\w+)\b",
    re.I,
)


def _about_the_planned(reply: str, people: dict[str, str], writer: str, shown: str) -> str:
    """The model's sentences without a proposal that names somebody the plan is not about: "Proponuję dopisać Annie
    Nowickiej…" stood over the plan's "Anna Wiśniewska", with the surname of the manager who wrote (try-out of
    1.01.2027). An answer to "kto może ją zastąpić?" keeps the people who could (`_COULD`). `people`: the location's
    people by label; `writer`: the full name of who wrote; `shown`: the plan's own lines and the message, where a
    person may be named."""
    surnames = {name.split()[-1] for name in (*people, writer) if len(name.split()) > 1}
    forms = {surname: rf"\b{tools._name_forms(surname)}\b" for surname in surnames}
    # In the answer a surname has its capital letter; the manager may have written it without one.
    others = [re.compile(form) for form in forms.values() if not re.search(form, shown, re.I)]
    announces = r"\b(?:proponuj|przygotowa|zapi[sz]|wpis|dopis|zamieni|zastąpi|zdejm)"

    def is_about_others(sentence: str) -> bool:
        return bool(re.search(announces, _COULD.sub("", sentence), re.I)) and any(
            pattern.search(sentence) for pattern in others
        )

    return readings.kept(reply, lambda sentence: not is_about_others(sentence))


# "Po zatwierdzeniu zapisze się w „Ustaleniach” i ułoży się według niego grafik": accepting arranges nothing by itself.
_ARRANGES = re.compile(r"\bpo zatwierdzeniu\b.*\buł[oó]ż(?:y|ę|ymy|ony zostanie)\b", re.I)


def _without_app_claims(reply: str) -> str:
    """The model's sentences without those about what the app is going to check and where a change of shifts is saved:
    it was checked already, and only the plan knows where ("od razu w opublikowanym grafiku" stood next to the plan's
    "zmienię szkic", 29.12.2026). Nor is there a „Kiedy mogę” in the manager's „Dyspozycje” (1.01.2027)."""
    claims = (
        r"\baplikacja\b.*\b(?:sprawdzi|poka[żz]e|znajdzie|zapisze|zapyta|wpisze|ustali)\b|\bpo zatwierdzeniu\b"
        r"|\b(?:sprawdzisz|zobaczysz)\b.*(?:\bgrafiku?\b|\bplanie|„Kiedy mogę”)|\bopublikowan\w+ grafik\w*.*\bod razu\b"
        r"|\bod razu\b.*\bopublikowan\w+ grafik"
    )
    return readings.kept(reply, lambda x: not re.search(claims, x, re.I))


_DIFFERENCE = r"\b(?:dłużej|krócej) o\b|\bnadgodzin|\bróżnic|\b(?:dłuższ|krótsz)\w+ zmian|\bzmian\w* (?:dłuższ|krótsz)"


def _without_the_difference(reply: str, *, ahead: bool) -> str:
    """Hours to change, without the model's own count of how much longer or shorter they are: the plan's line has it
    when it counts ("na 15:00–23:00 (dłużej o 2 h)" stood next to two shifts of 8 hours, 1.01.2027). `ahead`: every
    shift is still to come, so there is no overtime at all, and the sentences that promise it go too."""
    reply = re.sub(rf"\s*\([^()]*(?:{_DIFFERENCE})[^()]*\)", "", reply, flags=re.I)
    if not ahead:
        return reply
    promises = re.compile(_DIFFERENCE, re.I)
    denies = re.compile(r"\b(?:nie|bez)\b", re.I)
    return readings.without(reply, lambda x: promises.search(x) and not denies.search(x))


# The guide's words, in the form a person can look for: the button is „Wyślij kierownikowi” ("Wyślij kierownikiem" in a
# live answer), the parts of "Ustawienia lokalu" are „Obsada” and „Obsada w wybrane dni” ("Obsada na dni tygodnia" and
# "Obsada w wybór dni" in the try-out of 1.01.2027), and "zmieniasz sam" says a gender nobody told the assistant.
_WORDS = (
    (re.compile(r"„Wyślij kierowni\w+”"), "„Wyślij kierownikowi”"),
    (re.compile(r"„Obsada w wyb\w+ dni\w*”"), "„Obsada w wybrane dni”"),
    (re.compile(r"„Obsada (?:na|w) dni\w* tygodnia”"), "„Obsada”"),
    (
        re.compile(
            r"\b((?:zmieni|poprawi|z?robi|ustawi|układa|decyduj|dopisuj|wpisuj|zatwierdza|opublikuj|publikuj)"
            r"(?:asz|esz|sz)(?: (?:to|go|ją|je))?) sama?\b",
            re.I,
        ),
        r"\1",
    ),
    # A field's name from the data in the middle of a sentence: "chce wziąć change Marty" (try-out of 2.01.2027).
    (re.compile(r"\b(wzi[ąę]\w+|weźmie|bierze|przej[ąęm]\w+|odda\w*)\s+change\b", re.I), r"\1 zmianę"),
)
_OF_MANY = {"prośby": "próśb", "osoby": "osób", "zmiany": "zmian", "miejsca": "miejsc", "godziny": "godzin"}
# "są 5 prośby", "są 5 odczytane prośby"; without the verb only requests: "1.02, 5 zmiany" may be a date.
_MANY = re.compile(
    rf"(?<![\d.,:–-])\b(?P<verb>są\s+)?(?P<number>\d{{1,3}})(?P<kind>\s+[^\W\d_]+[nw]e)?\s+(?P<noun>{'|'.join(_OF_MANY)})\b",
    re.I,
)


def _number_and_noun(match: re.Match) -> str:
    """ "są 5 prośby" → "jest 5 próśb" (16 answers of 20 in the try-out of 2.01.2027)."""
    number = int(match["number"])
    few = number % 10 in (2, 3, 4) and number % 100 not in (12, 13, 14)
    noun = match["noun"].casefold()
    if few or number == 1 or not (match["verb"] or noun == "prośby"):
        return match.group()
    verb = ("Jest " if match["verb"][0] == "S" else "jest ") if match["verb"] else ""
    kind = f"{match['kind'][:-1]}ych" if match["kind"] else ""
    return f"{verb}{number}{kind} {_OF_MANY[noun]}"


def right_words(text: str) -> str:
    for pattern, words in _WORDS:
        text = pattern.sub(words, text)
    return _MANY.sub(_number_and_noun, text)


_INVITING = re.compile(
    r"\bzapro(?:s|ś)|\bzaprasz|\bSMS|\bznala[zź]\w*\b[^.]*\b(?:os[oó]b|list|plik)|\bpomi(?:ną|nę|ja)\w*", re.I
)


def _without_inviting(reply: str, left_out: tuple[str, ...] = ()) -> str:
    """The model's sentences without those about an invitation, for a plan that invites nobody: "Zaproszenie
    kierownika ma w planie własny przycisk „Zaproś kierownika”" stood over a plan without that button, because only
    the owner invites a manager (try-out of 1.01.2027, 3 times of 3). The notes say who was left out and why, so the
    sentences about the people of the list go too: "Znalazłem 1 osobę: Olek Próbny. Niczego nie pominąłem.\""""
    return readings.kept(reply, lambda x: not _INVITING.search(x) and not any(name in x for name in left_out))


def _without_missing_buttons(reply: str, shown: set[str]) -> str:
    """The model's sentences without those that send the manager to a button of the plan which this plan does not
    have. `shown`: the buttons of the entries that wait in it."""
    from apps.assistant import actions

    missing = [f"„{button}”" for button in actions.BUTTONS - shown]
    return readings.kept(
        reply, lambda x: not (re.search(r"\bplan", x, re.I) and any(button in x for button in missing))
    )


def _only_proposes(reply: str) -> bool:
    """The model's words announce a plan ("Proponuję…", "Po zatwierdzeniu zapiszę…")."""
    return bool(re.search(r"\bproponuj|po zatwierdzeniu|\bzapiszę\b|\bzaproszę\b|\bprzygotowałem", reply, re.I))


_POINTS = re.compile(r"(?:sprawdzisz|zobaczysz|znajdziesz) (?:to|je|ją|go)\b", re.I)


def _only_points(reply: str) -> bool:
    """All that is left of the model's words says where to look: "Sprawdzisz to w „Dyspozycjach”, w „Kto kiedy może”."
    was the whole answer over a plan, once the sentence it went on about was dropped (try-out of 1.01.2027)."""
    parts = readings.sentences(reply)
    return bool(parts) and all(_POINTS.match(part) for part in parts)


NO_CHANGES_REPLY = "Nie ma żadnych zmian do zatwierdzenia. Ustawienia i grafik pozostały bez zmian."


def _out_of_scope_plan() -> dict[str, Any]:
    return {
        "scope": "out_of_scope",
        "out_of_scope": True,
        "reply": UNRELATED_REPLY,
        "question": None,
        "rule_changes": [],
        "new_instructions": [],
        "remove_instructions": [],
        "hours_changes": [],
        "hours_decisions": [],
        "lines": [],
        "effects": [],
        "notes": [],
        "informational": False,
    }


def _day_words(days: list[date]) -> str:
    return ", ".join(f"{d.day}.{d.month:02d}" for d in days[:6]) + (" i inne" if len(days) > 6 else "")


# ------------------------------------------------------------------------- arranging again (the manager's chat)

ARRANGE_NO_PERIOD = (
    "Nie ma jeszcze takiego okresu grafiku. Napisz „poproś o dyspozycje” i na jaki miesiąc, a przygotuję okres "
    "i prośbę do pracowników."
)
ARRANGE_PUBLISHED = (
    "Opublikowanego grafiku na okres {label} nie układam z czatu. Inny grafik na ten okres da przycisk „Ułóż inaczej” "
    "w zakładce „Grafik”."
)
ARRANGE_BUSY = "Grafik na ten okres właśnie się układa. Poczekaj na wynik i napisz polecenie jeszcze raz."
STALE_RULES = "Zasady z tego planu ktoś zmienił po jego przygotowaniu. Nic nie zapisałem. Wyślij polecenie ponownie."
KEPT_WHEN_ARRANGED = "Przypięte zmiany, osoby wpisane mimo przeszkód i minione dni zostają bez zmian."
BACK_TO_THE_DRAFT = "Gdy nowy szkic będzie gorszy, usuń go („Grafik”, „Więcej”, „Usuń szkic”), a wróci obecny"
STALE_ARRANGE = "Grafiku z tego planu nie da się już ułożyć. Napisz polecenie jeszcze raz."
NOTHING_SAVED = "Nic z tego planu się nie zapisało."


def _checked_arrange(
    location: Location,
    period: SchedulePeriod | None,
    *,
    different: bool,
    text: str = "",
    screen: SchedulePeriod | None = None,
    with_agreements: bool = False,
):
    """(the plan's entry, its line, its notes, one in a line) when the schedule can be arranged, else (None, "", why
    not): the period of the agreements again or for the first time, another one only for the first time
    (`first_schedule`).
    `with_agreements`: the same plan changes the agreements of `period`."""
    from apps.assistant import calendars, first_schedule
    from apps.scheduling.editing import latest_version, manual_changes
    from apps.scheduling.generation import ACTIVE

    own, period = period, first_schedule.target(location, period, text, screen)
    # "Ułóż inaczej" about nothing by name is about the schedule people see, never the next month's first one.
    named = calendars.months_asked(text)
    if period is None and named and own is not None:
        return None, "", ARRANGE_NO_PERIOD
    if period is None or (different and not named and latest_version(period) is None and _published_hint(location)):
        return None, "", _published_hint(location).strip() or ARRANGE_NO_PERIOD
    if location.archived_at is not None:
        return None, "", f"Lokal {location.name} jest w archiwum. Przywróć go, żeby ułożyć grafik."
    if period.generation_runs.filter(status__in=ACTIVE).exists():
        return None, "", ARRANGE_BUSY
    newest = latest_version(period)
    if newest is None:
        if with_agreements and period != own:
            return None, "", first_schedule.TWO_PERIODS.format(label=_period_label(period))
        return first_schedule.check(location, period)
    if period != own:
        return None, "", first_schedule.OTHER_PERIOD.format(label=_period_label(period))
    if different:
        line = f"Po zatwierdzeniu ułożę nowy grafik na okres {_period_label(period)}, wyraźnie inny niż obecny."
    else:
        line = f"Po zatwierdzeniu ułożę grafik na okres {_period_label(period)} od nowa."
    notes = [KEPT_WHEN_ARRANGED]
    lost = manual_changes(newest)
    if lost:
        notes.append(f"Stracisz ręczne poprawki bez przypięcia: {lost}.")
    # Deleting the new draft makes the current one editable again, with its manual changes (editing.delete_version).
    notes.append(f"{BACK_TO_THE_DRAFT}{' razem z poprawkami' if lost else ''}.")
    return {"period_id": str(period.pk), "different": different}, line, "\n".join(notes)


def _asked_first(location, period, text: str, screen, ask: dict[str, Any]) -> bool:
    """The message asks for the schedule of the period it only now asks people about."""
    from apps.assistant import first_schedule

    meant = first_schedule.target(location, period, text, screen)
    return meant is None or str(meant.pk) == ask["period_id"]


def _published_hint(location: Location) -> str:
    """When the location has a published schedule that has not ended, where the manager arranges it differently: the
    chat cannot (its agreements are closed), the button in "Grafik" can."""
    published = (
        SchedulePeriod.objects.for_company(location.company_id)
        .filter(location=location, status=SchedulePeriod.Status.PUBLISHED, end__gte=timezone.localdate())
        .order_by("start")
        .first()
    )
    return " " + ARRANGE_PUBLISHED.format(label=_period_label(published)) if published else ""


# ------------------------------------------------------------------------- other hours (the manager's chat)

MAX_LISTED_REPORTS = MAX_HOURS_DECISIONS
# From this many decisions on reports the plan starts with a line that sums them up, so a long list that changes
# pay is not accepted unread (Prelint on #96).
HOURS_SUMMARY_FROM = 5
HOURS_NOTE = (
    "Zmiany godzin zapiszę od razu po zatwierdzeniu, także w opublikowanym grafiku. Pracownik dostanie "
    "powiadomienie, a godziny policzą się w zestawieniu."
)
STALE_HOURS = "Grafik tej osoby zmienił się od przygotowania propozycji."


def pending_hours(location: Location) -> list[tuple[Any, Any]]:
    """(report, its published assignment) for reports of other hours waiting in the location, oldest first; only
    reports whose person still has the shift (the others end when the corrected schedule is published)."""
    from apps.worktime.models import HoursChange
    from apps.worktime.services import current_assignments

    rows = list(
        HoursChange.objects.for_company(location.company_id)
        .filter(location=location, status=HoursChange.Status.PENDING)
        .select_related("location", "employee__membership__user")
        .order_by("created_at", "pk")[: MAX_LISTED_REPORTS * 2]
    )
    current = current_assignments(rows)
    return [(row, current[row.pk]) for row in rows if row.pk in current][:MAX_LISTED_REPORTS]


def _report_words(change, assignment) -> str:
    """'Ania Nowak, pt. 20.11, 06:00–12:00 zamiast 06:00–14:00 (krócej o 2 h)'"""
    from apps.worktime.services import payload

    words = payload(change, assignment.shift)
    return f"{words['employee_name']}, {_other_hours(words)}"


def _other_hours(words: dict[str, Any]) -> str:
    """'pt. 20.11, 06:00–15:00 zamiast 06:00–14:00 (nadgodziny: +1 h)': `notifications.hours_words` with the day and the
    hours as everywhere in a plan, which the model reads too."""
    from apps.notifications.services import difference_words

    changed = (
        f"{_short_day(date.fromisoformat(words['date']))}, {words['start_time']}–{words['end_time']} zamiast "
        f"{words['planned_start_time']}–{words['planned_end_time']}"
    )
    return changed if words.get("in_advance") else f"{changed} ({difference_words(words['difference'])})"


def _short_day(day: date) -> str:
    return f"{WEEKDAY_SHORT[day.weekday()]} {day:%d.%m}"


class _ManagerHours:
    """What the plan does with hours: checked decisions and changes, the plan's lines and notes about them."""

    def __init__(self) -> None:
        self.decisions: list[dict[str, Any]] = []
        self.changes: list[dict[str, Any]] = []
        self.lines: list[str] = []
        self.notes: list[str] = []
        self.already: list[str] = []
        self.question = ""  # which shift, when the manager named no day
        self.rejected = False
        # Only shifts that have not started: new plans, without overtime.
        self.ahead = False

    def refuse(self, note: str) -> None:
        if note not in self.notes:
            self.notes.append(note)
        self.rejected = True


def _checked_manager_hours(
    location: Location,
    answer: llm.CommandPlan,
    reports: list[tuple[Any, Any]],
    people: dict[str, str],
    text: str = "",
    said: str = "",
) -> _ManagerHours:
    """The assistant's decisions on waiting reports and its changes of hours, checked as the endpoints check them.
    Nothing is saved: the manager accepts the whole plan or nothing. A change without a day (neither in `text` nor
    earlier in the chat, `said`) is about the person's only recent shift, or the app asks which one."""
    from apps.assistant import which_shift
    from apps.scheduling.models import Assignment, ScheduleVersion
    from apps.worktime import services as worktime

    result = _ManagerHours()
    names = {pid: label for label, pid in people.items()}
    decided: dict[str, dict[str, Any]] = {}
    decision_lines: dict[str, str] = {}
    minutes: dict[str, int] = {}  # report -> minutes more (+) or less (-) than the schedule
    for decision in answer.hours_decisions[:MAX_HOURS_DECISIONS]:
        if not 1 <= decision.report <= len(reports):
            # Most often a report of another location: the tool lists the whole company (28.11 retest).
            result.refuse(
                f"Nie znalazłem zgłoszenia godzin o tym numerze wśród zgłoszeń lokalu {location.name}. Zgłoszenia "
                "innych lokali zatwierdzisz w czacie tamtego lokalu albo w „Godzinach”."
            )
            continue
        change, assignment = reports[decision.report - 1]
        key = str(change.pk)
        if key in decided and decided[key]["approve"] != decision.approve:
            result.refuse("To samo zgłoszenie godzin ma być i zatwierdzone, i odrzucone. Napisz, co z nim zrobić.")
            continue
        problems: list[str] = []
        if decision.approve:
            try:
                worktime.check_approve(change, assignment)
            except HttpError as exc:
                result.refuse(f"Nie zatwierdzę zgłoszenia: {_report_words(change, assignment)}. {exc.message}")
                continue
            problems = worktime.check_rules(assignment, change.start_at, change.end_at)
        decided[key] = {
            "change_id": key,
            "approve": decision.approve,
            "assignment_id": str(assignment.pk),
            "problems": problems,
        }
        verb = "Zatwierdzę" if decision.approve else "Odrzucę"
        decision_lines[key] = f"{verb} zgłoszenie: {_report_words(change, assignment)}.{_in_spite_of(problems)}"
        minutes[key] = int(worktime.payload(change, assignment.shift).get("difference") or 0)

    decided_shifts = {d["assignment_id"] for d in decided.values()}
    changed: dict[str, dict[str, Any]] = {}
    change_lines: dict[str, str] = {}
    unclear: dict[str, list] = {}  # employee -> their recent shifts
    ahead: dict[str, bool] = {}
    for item in answer.hours_changes[:MAX_ACTIONS]:
        employee = readings.find_person(item.person, people)
        if employee is None:
            result.refuse(_unknown_person(item.person, people))
            continue
        name = names[employee]
        day = readings._parse_date(item.date)
        try:
            start, end = _clock(item.start_time), _clock(item.end_time)
            readable = True
        except HttpError:
            start, end, readable = None, None, False
        unnamed = not item.date.strip() if day is None else not which_shift.is_known(day, text, said)
        if unnamed and readable:
            recent = which_shift.recent(location, employee)
            if not recent:
                result.refuse(
                    f"{name} nie ma zmiany z ostatnich {which_shift.RECENT_DAYS} dni w opublikowanym grafiku tego "
                    "lokalu. Napisz, o który dzień chodzi."
                )
                continue
            if len(recent) > 1 or (start is None and end is None):
                unclear.setdefault(employee, recent)
                continue
            day = recent[0].shift.date
        if day is None or (start is None and end is None):
            result.refuse(f"Godziny osoby {name}: nie rozumiem dnia albo godzin. Podaj dzień i godziny od–do.")
            continue
        candidates = list(
            Assignment.objects.for_company(location.company_id)
            .filter(
                employee_id=employee,
                shift__location=location,
                shift__version__status=ScheduleVersion.Status.PUBLISHED,
                shift__date=day,
            )
            .select_related("shift__version", "shift__location", "shift__position", "employee__membership__user")
        )
        if not candidates:
            result.refuse(f"{name} nie ma zmiany w {_short_day(day)} w opublikowanym grafiku tego lokalu.")
            continue
        found = _given_hours(candidates, start, end)
        if len(found) != 1:
            result.refuse(f"{name} ma w {_short_day(day)} kilka zmian. Zmień godziny w zakładce „Grafik”.")
            continue
        assignment, start, end = found[0]
        key = str(assignment.pk)
        if key in decided_shifts:
            result.refuse(
                f"Dla zmiany osoby {name} w {_short_day(day)} jest decyzja o zgłoszeniu i nowe godziny naraz. "
                "Napisz jedno z nich."
            )
            continue
        try:
            start_at, end_at = worktime.check_set(assignment, start, end)
        except HttpError as exc:
            if exc.message == worktime.SAME_HOURS:
                shift, tz = assignment.shift, ZoneInfo(assignment.shift.location.timezone)
                first = f"{start:%H:%M}" if start else worktime.local_time(shift.start_at, tz)
                last = f"{end:%H:%M}" if end else worktime.local_time(shift.end_at, tz)
                result.already.append(f"godziny osoby {name} w {_short_day(day)} to {first}–{last}")
            else:
                result.refuse(f"Godziny osoby {name} w {_short_day(day)}: {exc.message}")
            continue
        shift = assignment.shift
        tz = ZoneInfo(shift.location.timezone)
        in_advance, before = worktime.compared_with(assignment, timezone.now())
        ahead[key] = in_advance
        problems = worktime.check_rules(assignment, start_at, end_at)
        times = {
            "date": shift.date.isoformat(),
            "start_time": worktime.local_time(start_at, tz),
            "end_time": worktime.local_time(end_at, tz),
            "planned_start_time": worktime.local_time(before[0], tz),
            "planned_end_time": worktime.local_time(before[1], tz),
            "difference": round(((end_at - start_at) - (before[1] - before[0])).total_seconds() / 60),
            "in_advance": in_advance,
        }
        changed[key] = {
            "assignment_id": key,
            "employee": employee,
            "period_id": str(shift.version.period_id),
            "slot_key": shift.slot_key,
            "date": times["date"],
            "start_time": times["start_time"],
            "end_time": times["end_time"],
            "reason": item.reason.strip()[: worktime.REASON_MAX],
            # Applying checks that the hours and the waiting report are still what this plan was made for.
            "seen": worktime.Seen.of(assignment).as_dict(),
            # What the plan says it will save in spite of; anything else at acceptance is a refusal.
            "problems": problems,
        }
        # The plan's lines name the person in full, as the lines about waiting reports do.
        full_name = assignment.employee.membership.user.full_name or name
        if (start_at, end_at) == before:
            line = (
                f"Przywrócę poprzednie godziny: {full_name}, {_short_day(shift.date)}, "
                f"{times['planned_start_time']}–{times['planned_end_time']}."
            )
        else:
            line = f"Zmienię godziny: {full_name}, {_other_hours(times)}."
        waiting = worktime.pending_reports([assignment]).get(assignment.pk)
        if waiting is not None and (waiting.start_at, waiting.end_at) == (start_at, end_at):
            line += " Takie samo zgłoszenie już czeka, więc zostanie zatwierdzone."
        elif waiting is not None:
            line += (
                f" Czekające zgłoszenie ({worktime.local_time(waiting.start_at, tz)}–"
                f"{worktime.local_time(waiting.end_at, tz)}) przestanie czekać."
            )
        change_lines[key] = line + _in_spite_of(problems)
    if unclear:
        result.question = which_shift.question(list(unclear.values()))
    keys = ("change_id", "approve", "problems")
    result.decisions = [{key: decision[key] for key in keys} for decision in decided.values()]
    result.changes = list(changed.values())
    result.ahead = bool(ahead) and all(ahead.values()) and not decided
    summary = [_hours_summary(decided, minutes)] if len(decided) >= HOURS_SUMMARY_FROM else []
    result.lines = [*summary, *decision_lines.values(), *change_lines.values()]
    return result


def _in_spite_of(problems: list[str]) -> str:
    return f" Zapiszę to mimo przeszkód: {' '.join(problems)}" if problems else ""


def _hours_summary(decided: dict[str, dict[str, Any]], minutes: dict[str, int]) -> str:
    """'Razem: zatwierdzę 14 zgłoszeń (nadgodziny +14 h, krócej o 2 h) i odrzucę 2 zgłoszenia.'"""
    from apps.notifications.services import length_words

    def reports(count: int) -> str:
        return readings._plural(count, "zgłoszenie", "zgłoszenia", "zgłoszeń")

    approved = [minutes[key] for key, d in decided.items() if d["approve"]]
    rejected = len(decided) - len(approved)
    parts = []
    if approved:
        more, less = sum(m for m in approved if m > 0), -sum(m for m in approved if m < 0)
        detail = [f"nadgodziny +{length_words(more)}"] * bool(more) + [f"krócej o {length_words(less)}"] * bool(less)
        parts.append(f"zatwierdzę {reports(len(approved))}" + (f" ({', '.join(detail)})" if detail else ""))
    if rejected:
        parts.append(f"odrzucę {reports(rejected)}")
    return f"Razem: {' i '.join(parts)}."


@dataclass
class RuleChanges:
    """Checked changes of one list of rules (`_changed_items` makes them), and the plan's words about them."""

    entries: list[dict[str, Any]] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    already: list[str] = field(default_factory=list)
    rejected: bool = False


def checked_rule_changes(
    items: list, changes: list[llm.RuleChange], positions: dict[str, str], shift_types: dict[str, str]
) -> RuleChanges:
    """The model's rule changes against the list `items` and the names of the location's positions and shifts."""
    out = RuleChanges()
    by_code = {item.code: item for item in items}
    for change in changes:
        item = by_code.get(change.code)
        if item is None:
            out.notes.append("Pominąłem zmianę zasady, której nie ma na liście zasad.")
            out.rejected = True
            continue
        rule = RULES_BY_CODE[change.code]
        entry: dict[str, Any] = {"code": rule.code}
        said, same = [], []
        settings_given = (change.number, change.position or None, change.shift_type or None, change.no_exceptions)
        if change.enabled is None and not item.enabled and any(v is not None for v in (*settings_given, change.place)):
            change.enabled = True  # "najwyżej 5 dni z rzędu" about a rule that is off: it has to be on to count
        if change.enabled is not None:
            if change.enabled != item.enabled:
                entry["enabled"] = change.enabled
                said.append("włączę" if change.enabled else "wyłączę")
            else:
                same.append("włączona" if item.enabled else "wyłączona")
        enabled = entry.get("enabled", item.enabled)
        params = {}
        number = _number_param(rule.code)
        if (
            (change.number is not None and number is None)
            or (change.position and "position" not in rule.params)
            or (change.shift_type and "shift_type" not in rule.params)
        ):
            out.notes.append(f"„{rule.label}”: ta zasada nie obsługuje wszystkich podanych ustawień.")
            out.rejected = True
            continue
        if change.number is not None and number:
            before = item.params.get(number)
            if change.number != before:
                params[number] = change.number
                was = f" (teraz {before})" if item.enabled and before is not None else ""
                said.append(f"{NUMBER_PARAMS[number][2]}: {change.number}{was}")
            else:
                same.append(f"{NUMBER_PARAMS[number][2]}: {change.number}")
        for name, given, known, what in (  # a rule has one position and one shift: a new one replaces the old one
            ("position", change.position, positions, "stanowisko"),
            ("shift_type", change.shift_type, shift_types, "zmiana"),
        ):
            if given and name in rule.params:
                found = readings._lookup(given, known)
                if found is None:
                    out.notes.append(f"„{rule.label}”: nie ma tu takiej pozycji jak „{given}” ({what}).")
                    out.rejected = True
                elif found != item.params.get(name):
                    params[name] = found
                    before = next((label for label, pk in known.items() if pk == str(item.params.get(name))), None)
                    was = f" (zamiast: {before})" if item.enabled and before else ""
                    said.append(f"{what}: {given}{was}")
                else:
                    same.append(f"{what}: {given}")
        if params:
            entry["params"] = params
        if change.no_exceptions is not None and enabled:
            if change.no_exceptions != item.is_hard:
                entry["is_hard"] = change.no_exceptions
                said.append("bez wyjątków" if change.no_exceptions else "z wyjątkami (już nie „bez wyjątków”)")
            else:
                same.append("bez wyjątków" if item.is_hard else "z wyjątkami")
        if change.place is not None and enabled:
            place = min(max(1, change.place), len(items))
            others_move = sum(c.place is not None for c in changes) > 1
            if place != items.index(item) + 1 or "enabled" in entry or others_move:
                entry["place"] = place
                said.append(f"miejsce {place} na liście zasad")
            else:
                same.append(f"miejsce {place} na liście zasad")
        if len(entry) > 1:
            out.entries.append(entry)
            out.lines.append(f"Zasada „{rule.label}”: {', '.join(said)}.")
        elif same:
            out.already.append(f"„{rule.label}” ({', '.join(same)})")
    return out


def check_plan(
    location: Location,
    sc,
    answer: llm.CommandPlan,
    text: str,
    instructions: list[ManagerInstruction],
    period: SchedulePeriod | None = None,
    today: date | None = None,
    reports: list | None = None,
    volunteers: list | None = None,
    inviter: TenantContext | None = None,
    phones: people_list.PhoneMask | None = None,
    screen: SchedulePeriod | None = None,
    settings: llm.SettingsPlan | None = None,
    said: str = "",
    rate_answer: llm.PeoplePlan | None = None,
    written: list[str] | None = None,
    asked_before: str = "",
    leave_asked: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Turn the assistant's answer into a plan made only of things that exist in this location.

    `lines` say in plain Polish what accepting the plan will do; `notes` say what was left out and warn about
    side effects. An unusable part blocks the whole proposal, including paired removals in corrections.
    `period` is the period of the agreements (None: they wait for the next request for availability).
    `reports` are the waiting reports of other hours and `volunteers` the people waiting for a given-away shift, as
    numbered in the assistant's context. `inviter` is the
    manager who wrote (who may be invited where, whose calendars they may change) and `phones` the numbers hidden from
    the assistant. `screen` is the period on the manager's screen. `settings` is the answer of the part that prepares
    lasting settings of the company's locations, when the message asked for them. `said` is what was written in this
    chat before, by both sides. `rate_answer` is the answer of the part that prepares rates, `written` the manager's
    own messages, this one first: the only place a rate's amount, person and position may come from. `asked_before`
    is the question this manager got right before the message, `leave_asked` the leave requests the app numbered in
    it (`leaves.asked_before`).
    """
    from apps.assistant import (
        actions,
        calendars,
        claims,
        collecting,
        companywide,
        elsewhere,
        leaves,
        location_days,
        own,
        rates,
        reminders,
        removals,
        shifts,
        supplements,
    )
    from apps.assistant import positions as positions_part
    from apps.rules.api import RulesIn, _clean_items, _location_preview

    if answer.topic == "unrelated":
        return _out_of_scope_plan()
    # A change that belongs to another location of this person is never proposed here (docs/plan.md 95). What the
    # settings part prepared stays, because its plan names the location of every change; so does a plain answer.
    other = elsewhere.named(inviter, location, answer.other_location, written or [text])
    answered = other is not None and _only_replies(answer) and not _only_proposes(answer.reply)
    if other is not None and not answered:
        answer = llm.CommandPlan(
            topic="app",
            reply="",
            question=None,
            rule_changes=[],
            new_instructions=[],
            remove_instructions=[],
            settings_request=answer.settings_request,
        )
        rate_answer = None
    people = _people(location)
    names = {pid: label for label, pid in people.items()}
    shift_types = {s.name: str(s.pk) for s in _shift_types(location)}
    shift_names = {pid: name for name, pid in shift_types.items()}
    positions = {
        p.name: str(p.pk)
        for p in Position.objects.for_company(location.company_id).filter(location=location, removed_at__isnull=True)
    }
    lines: list[str] = []
    notes: list[str] = []
    already: list[str] = []
    rejected = False
    if len(answer.hours_decisions) > MAX_HOURS_DECISIONS or any(
        len(items) > MAX_ACTIONS
        for items in (
            answer.rule_changes,
            answer.new_instructions,
            answer.remove_instructions,
            answer.hours_changes,
            answer.availability_changes,
        )
    ):
        notes.append("Polecenie ma za dużo zmian. Podziel je na mniejsze części.")
        rejected = True
    today = today or timezone.localdate()
    periods = list(SchedulePeriod.objects.for_company(location.company_id).filter(location=location, end__gte=today))

    items = _rule_items(sc)
    checked = checked_rule_changes(items, answer.rule_changes[:MAX_ACTIONS], positions, shift_types)
    rule_changes = checked.entries
    lines += checked.lines
    notes += checked.notes
    already += checked.already
    rejected = rejected or checked.rejected

    removed = []
    for number in dict.fromkeys(answer.remove_instructions[:MAX_ACTIONS]):
        if 1 <= number <= len(instructions):
            row = instructions[number - 1]
            removed.append(str(row.pk))
            lines.append(_full_stop(f"Usunę polecenie: {instruction_text(row, names, shift_names)}"))
        else:
            notes.append("Nie znalazłem polecenia, które ma zostać usunięte.")
            rejected = True
    kept = {
        _instruction_key(str(row.employee_id), row.data or {}): row
        for row in instructions
        if str(row.pk) not in removed
    }
    free_places = _places_of_removed(instructions, removed)
    at_the_end = bool(re.search(r"na koniec|na końcu|na dół|na dole|najmniej ważn", text, re.I))
    new_instructions = []
    if not answer.remove_instructions:  # a correction may name only the old day
        readings.weekdays_as_written([*answer.new_instructions, *answer.availability_changes], text, answer.reply)
    marks, moves, reminder = calendars.Changes(), shifts.Changes(), reminders.Reminder()
    handovers = claims.Decisions()
    if answer.claim_decisions and inviter is not None:
        handovers = claims.check(inviter, location, answer.claim_decisions, volunteers or [])
    # Leave: the model passes on only the manager's words, the app finds the requests and their days (plan.md 101).
    vacation = leaves.Leaves()
    if leaves.took_part(answer) and inviter is not None:
        vacation = leaves.check(inviter, location, answer, people, today, leave_asked)
    if answer.shift_changes and inviter is not None:
        moves = shifts.check(inviter, location, answer.shift_changes, people, today)
        days_off = calendars.absent_before(moves.freed, answer.availability_changes, people, written or [])
        answer.availability_changes = [*answer.availability_changes, *days_off]
    first_ask = collecting.Asking()
    if inviter is not None:
        named = answer.remind_availability
        first_ask = collecting.check(inviter, location, answer.ask_availability, named, people, text, today, screen)
        named = named or ([reminders.EVERYONE] if first_ask.remind else [])
        if first_ask.entry is None and not (first_ask.rejected or first_ask.question):
            near = [first_ask.period, screen, period]
            reminder = reminders.check(inviter, location, named, people, today, near)
    if answer.availability_changes and inviter is not None:
        marks = calendars.check(
            inviter,
            location,
            answer.availability_changes[:MAX_ACTIONS],
            people,
            text,
            today,
            period=period,
            screen=screen,
            arranging=answer.arrange != "no",
            freed=moves.freed,
        )
    skipped = marks.skipped
    switched_off = _people(location, active=False) if answer.new_instructions else {}
    # "Ułóż grafik na marzec, Anna i Kasia osobno": the month is that of the schedule, which has its own check.
    dated = answer.arrange != "no" or any(new.dates for new in answer.new_instructions)
    month, about = ([], "") if dated else _month_as_written(text, period, today)
    for new in answer.new_instructions[:MAX_ACTIONS]:
        employee = readings.find_person(new.person, people)
        off = [
            name
            for name in (new.person, new.other_person if new.type in ("unikaj_osoby", "preferuj_osobe") else "")
            if name and not readings.candidates(name, people) and readings.find_person(name, switched_off)
        ]
        if off:
            # "wszyscy sprzedawcy" with somebody the schedule leaves out: nothing to set for them, the rest stays.
            # Not when the plan also removes an instruction: a correction would only delete it.
            notes.append(SWITCHED_OFF_NOTE.format(name=off[0].strip()[:80]))
            skipped = True
            rejected = rejected or bool(answer.remove_instructions)
            continue
        if employee is None:
            notes.append(_unknown_person(new.person, people))
            rejected = True
            continue
        others = {label: pid for label, pid in people.items() if pid != employee}
        held = list(
            Position.objects.for_company(location.company_id)
            .filter(location=location, removed_at__isnull=True, employees__pk=employee)
            .values_list("name", "pk")
        )
        if new.type != "wolne_weekendy":
            if month and (not about or tools._is_about(new.person, about)):
                new.dates = [day for day in month if not new.weekdays or _weekday_of(day) in new.weekdays]
                new.weekdays = []
            new.dates, new.weekdays = readings.weekdays_in_ranges(
                new.dates, new.weekdays, (period.start, period.end) if period is not None else None
            )
        if not new.weekdays and new.min_days is None:
            new.dates = readings.range_as_written(new.dates, text)
        places = {}
        if new.type == "lokal":
            profile = EmployeeProfile.objects.for_company(location.company_id).filter(pk=employee).first()
            places = own_locations(profile) if profile is not None else {}
        if new.type == "wolne_dni" and (new.from_time or new.to_time):
            # "Ania w piątki nie od 9 do 11": never a whole day off. Hours of "nie mogę" are the person's own calendar.
            new.type, new.avoid, new.min_days = "pora_dnia", True, None
        data = readings.clean(
            type=new.type,
            person=new.other_person,
            shift_type=new.shift_type,
            avoid=new.avoid_shift_type or new.avoid,
            position=new.position,
            avoid_position=new.avoid_position,
            positions={name: [str(pk)] for name, pk in held},
            max_hours=new.max_hours,
            max_shifts=new.max_shifts,
            target_hours=new.target_hours or None,
            at_least=new.at_least,
            prefer_weekdays=new.prefer_weekdays,
            hours_period=readings.hour_scope(
                new.hours_period,
                text if len(answer.new_instructions) == 1 else "",
                new.target_hours if new.type == "cel_godzin" else new.max_hours,
            ),
            dates=new.dates,
            weekdays=new.weekdays,
            min_days=new.min_days,
            shifts_per_day=new.shifts_per_day,
            from_time=new.from_time,
            to_time=new.to_time,
            count=new.count,
            out_of=new.out_of,
            next_shift_type=new.next_shift_type,
            location=new.location,
            same_day=new.same_day,
            closing=new.closing,
            shift_hours=new.shift_hours,
            people=others,
            shift_types=shift_types,
            locations=places,
        )
        if data is None:
            if new.type == "lokal":
                mine = ", ".join(f"„{name}”" for name in places) or "żadnym"
                notes.append(
                    f"Osoba „{new.person}” nie pracuje w lokalu „{new.location}” (pracuje w: {mine}). Lokale osoby "
                    "zmienisz w zakładce „Pracownicy”."
                )
            elif new.type == "stanowisko":
                mine = ", ".join(f"„{name}”" for name, _ in held) or "żadnego"
                notes.append(
                    f"Osoba „{new.person}” nie pracuje na stanowisku „{new.position}” (ma: {mine}). Stanowiska "
                    "dodasz w zakładce „Pracownicy”."
                )
            else:
                notes.append(
                    _what_is_unknown(new, others, shift_types)
                    or f"Nie umiem zapisać całego polecenia o osobie „{new.person}”: sprawdź zmianę, godziny i dni."
                )
            rejected = True
            continue
        days = sorted(d for d in (readings._parse_date(v) for v in data["dates"]) if d is not None)
        if days and period is not None:
            # The agreements belong to one period: days outside it would change no schedule.
            outside = [d for d in days if not period.start <= d <= period.end]
            inside = [d for d in days if period.start <= d <= period.end]
            if outside and not inside and not data["weekdays"]:
                notes.append(
                    f"Polecenie o osobie „{new.person}” dotyczy dni spoza okresu ustaleń "
                    f"({_period_label(period)}): {_day_words(outside)}. Nie zmieniłoby żadnego grafiku. "
                    "Opublikowany grafik poprawisz w zakładce „Grafik” („Popraw grafik”), a ustalenia na inny "
                    "okres otworzysz w zakładce „Ustalenia”."
                )
                rejected = True
                continue
            if outside:
                data["dates"] = [d.isoformat() for d in inside]
                if data.get("min_days") is not None and inside and data["min_days"] >= len(inside):
                    data["min_days"] = None
                notes.append(
                    f"Polecenie o osobie „{new.person}”: pominąłem dni spoza okresu ustaleń "
                    f"({_period_label(period)}): {_day_words(outside)}."
                )
        elif days and not data["weekdays"]:
            if days[0] > today + timedelta(days=MAX_DAYS_AHEAD):
                notes.append(f"Pominąłem polecenie o osobie „{new.person}”: dotyczy dni ponad rok naprzód.")
                rejected = True
                continue
            if not any(p.start <= d <= p.end for p in periods for d in days):
                notes.append(
                    f"Polecenie o osobie „{new.person}” zadziała, gdy poprosisz o dyspozycje na te dni. "
                    "Do tego czasu nie zmienia żadnego grafiku."
                )
        sentence = readings.describe(data, names[employee], names, shift_names)
        key = _instruction_key(employee, data)
        place, verb = new.place, "Nowe polecenie"
        if (same_row := kept.get(key)) is not None:
            if same_row == "plan":
                continue  # said twice in this plan
            if place is None or place == instructions.index(same_row) + 1:
                already.append(f"polecenie: {sentence}")
                continue
            removed.append(str(same_row.pk))  # the same words with a new place: moved, not doubled
            verb = "Przeniosę polecenie"
        kept[key] = "plan"
        if place is None and not at_the_end:
            # A correction of an instruction stays where the old one stood.
            place = free_places.get(employee, []).pop(0) if free_places.get(employee) else None
        new_instructions.append({"employee": employee, "data": data, "place": place})
        total = len(instructions) - len(removed) + len(new_instructions)
        where = f" (miejsce {min(max(1, place), total)} na liście poleceń)" if place is not None and total > 1 else ""
        lines.append(_full_stop(f"{verb}: {sentence}{where}"))
        if data["type"] == "chce_pracowac":
            if period is not None and _never_staffed(location, employee, data, period):
                notes.append(
                    f"W te dni nie ma zmian, na które można wpisać osobę „{names[employee]}”. Polecenie nic nie da, "
                    "dopóki nie dodasz obsady w „Ustawieniach lokalu”."
                )
            conflicts = list(
                AvailabilityDay.objects.for_company(location.company_id)
                .filter(
                    employee_id=employee,
                    state=AvailabilityState.CANNOT,
                    date__in=readings.dates_in(
                        data,
                        period.start if period else today,
                        period.end if period else today + timedelta(days=MAX_DAYS_AHEAD),
                    ),
                )
                .exclude(date__in=marks.opened(employee))
                .order_by("date")
                .values_list("date", flat=True)
            )
            if conflicts:
                notes.append(
                    f"{names[employee]} ma zapisane „nie mogę”: {_day_words(conflicts)}. Polecenie nie usuwa tej "
                    "blokady."
                )

    hours = _checked_manager_hours(location, answer, reports or [], people, text, said)
    lines += hours.lines
    notes += hours.notes
    already += hours.already
    hours_changes, hours_decisions = hours.changes, hours.decisions
    lines += marks.lines
    already += marks.already
    availability = marks.entries
    if moves.entries and not (rejected or hours.rejected or marks.rejected or reminder.rejected or first_ask.rejected):
        shifts.try_out(inviter, location, moves, availability, arranging=period if answer.arrange != "no" else None)
    lines += moves.lines + handovers.lines + reminder.lines + first_ask.lines
    already += moves.already
    shift_changes, remind, ask = moves.entries, reminder.entry, first_ask.entry
    decided, leave_entries = handovers.entries, vacation.entries
    everywhere = companywide.check(inviter, settings.company_rules if settings else [], text)
    dates = location_days.check(inviter, location, settings, today, text) if inviter else location_days.Changes()
    # Who may change "Zasady" for good is the app's decision. The settings part says only that the message is about
    # them (`about_rules`); whatever else it answered or asked, somebody without the right hears the refusal, and a
    # message about something else (the staffing of every week) never does (try-out of 1.01.2027).
    no_right = settings is not None and settings.about_rules and not companywide.may_use(inviter)
    if no_right and not everywhere.rejected:
        everywhere.refuse(companywide.NO_RIGHT)
    answering = rates.is_ours(asked_before) or supplements.is_ours(asked_before)
    own_words, day = written or [text], today or timezone.localdate()
    spots = positions_part.check(inviter, location, rate_answer, own_words, positions_part.is_ours(asked_before))
    pay = rates.check(inviter, location, rate_answer, own_words, day, answering, spots.adding())
    extra = supplements.check(inviter, location, rate_answer, own_words, day, answering, spots.adding())
    gone = removals.check(inviter, location, rate_answer, own_words, screen, asked_before)
    # The manager's own request as an employee (docs/plan.md 100): only their own words are ever passed on.
    nothing_else = not (
        actions.asked_for(answer.model_copy(update={"own_request": ""}))
        or answer.settings_request.strip()
        or answer.people_request.strip()
    )
    mine = own.check(inviter, location, answer, text, period, day, nothing_else)
    lines += everywhere.lines + dates.lines + spots.lines + mine.lines
    already += everywhere.already + dates.already + spots.already + pay.already + extra.already
    company_rules = everywhere.entries
    closed_days, staffing_days = dates.closed, dates.staffing
    position_entries, rate_entries, supplement_entries = spots.entries, pay.entries, extra.entries
    removal_entries, restore_entries = gone.removals, gone.restores
    own_entry = mine.entry
    rejected = rejected or any(
        part.rejected
        for part in (
            hours,
            marks,
            moves,
            handovers,
            vacation,
            reminder,
            first_ask,
            everywhere,
            dates,
            spots,
            pay,
            extra,
            gone,
            mine,
        )
    )
    # A list of people is not one instruction: whoever cannot be invited is left out with a note, the rest stays.
    invites, manager_invites, invite_lines, invite_notes = _checked_invites(location, answer, inviter, phones)
    lines += invite_lines

    arrange = None

    def proposed_now() -> dict[str, Any]:
        """The keys of `actions.ACTIONS` as they stand at this point of the check."""
        return {
            "rule_changes": rule_changes,
            "new_instructions": new_instructions,
            "remove_instructions": removed,
            "hours_changes": hours_changes,
            "hours_decisions": hours_decisions,
            "arrange": arrange,
            "invites": invites,
            "manager_invites": manager_invites,
            "availability": availability,
            "shifts": shift_changes,
            "claims": decided,
            "leaves": leave_entries,
            "reminder": remind,
            "ask": ask,
            "company_rules": company_rules,
            "closed_days": closed_days,
            "day_staffing": staffing_days,
            "positions": position_entries,
            "rates": rate_entries,
            "supplements": supplement_entries,
            "removals": removal_entries,
            "restores": restore_entries,
            "own_request": own_entry,
        }

    effects: list[str] = []
    if rule_changes:
        try:
            proposed = _clean_items(sc, RulesIn(items=_changed_items(items, rule_changes)))
            effects, _ = _location_preview(sc, location, proposed, period)
        except HttpError as exc:
            notes.append(f"Tych zmian zasad nie da się zapisać: {exc.message}")
            rejected = True
            lines = [line for line in lines if not line.startswith("Zasada „")]
            rule_changes = []
    arrange_note = only_arrange = ""
    if answer.arrange != "no" and ask and not rejected and _asked_first(location, period, text, screen, ask):
        notes.append(collecting.ARRANGE_LATER)
    elif answer.arrange != "no" and not rejected:
        arrange, line, arrange_note = _checked_arrange(
            location,
            period,
            different=answer.arrange == "different",
            text=text,
            screen=screen,
            with_agreements=bool(rule_changes or new_instructions or removed),
        )
        others = actions.in_plan(proposed_now())
        if arrange is not None:
            lines.append(line)
        else:
            if others:
                notes.append(arrange_note)
            else:
                only_arrange = arrange_note  # nothing else was asked: the reason is the whole answer
            arrange_note = ""
            rejected = True
    own_question = model_question(answer.question, strict=False)
    if leaves.took_part(answer):
        own_question = leaves.without_own_question(own_question)
    question = (
        own_question
        or (model_question(settings.question, strict=False) if settings and not no_right else "")
        or (model_question(rate_answer.question, strict=False) if rate_answer else "")
    )
    # Several places on the schedule fit the words, or none without an answer: the app asks, and proposes nothing yet.
    asks = (
        ""
        if rejected
        else moves.question
        or first_ask.question
        or hours.question
        or dates.question
        or spots.question
        or pay.question
        or extra.question
        or gone.question
        or vacation.question
    )
    if asks:
        question = asks
    elif question and actions.in_plan(proposed_now()):
        rejected = True  # a clarification must not leave a partial plan available for acceptance
        notes.append("Najpierw odpowiedz na pytanie asystenta. Nie można jeszcze zatwierdzić tego planu.")
    if rejected or asks:
        rule_changes, new_instructions, removed, lines, effects = [], [], [], [], []
        hours_changes, hours_decisions, availability, shift_changes = [], [], [], []
        arrange, arrange_note, remind, ask, decided = None, "", None, None, []
        company_rules, closed_days, staffing_days, rate_entries, supplement_entries = [], [], [], [], []
        position_entries, leave_entries, removal_entries, restore_entries = [], [], [], []
        own_entry = None
        invites, manager_invites, invite_notes = [], [], invite_notes if only_arrange else []
    if asks:
        notes, already = [], []
    if company_rules:
        effects.extend(everywhere.effects)
    if closed_days or staffing_days:
        dates.notes += location_days.about_schedules(inviter, dates, arrange["period_id"] if arrange else None)
    if new_instructions or removed:
        effects.extend(_personal_effects(sc, location, new_instructions, removed, names, shift_names, period))
    changed = _changed_items(items, rule_changes)
    hard = sum(1 for item in changed if item.enabled and item.is_hard)
    if rule_changes:
        # The model once promised "nikt nie dostanie więcej niż 4 dni pod rząd" and sent the manager to "Zasady".
        soft = [
            item
            for item in changed
            if item.enabled and not item.is_hard and any(c["code"] == item.code for c in rule_changes)
        ]
        notes.append(RULES_GO_TO_AGREEMENTS + (SOFT_RULES_NOTE if soft else ""))
    if any(change.get("is_hard") for change in rule_changes) and hard >= 3:
        notes.append(
            f"Będziesz mieć {hard} zasady „bez wyjątków”. Im więcej takich zasad, tym częściej zostaną zmiany "
            "bez obsady, bo generator nie może ich złamać nawet wtedy, gdy brakuje ludzi."
        )
    if new_instructions and len(instructions) - len(removed) + len(new_instructions) > 1:
        notes.append(ORDER_NOTE)
    if arrange_note:
        notes[:0] = arrange_note.split("\n")
    if new_instructions:
        # First, so the assistant's own words above can never read as a promise of a shift.
        notes.insert(
            0,
            PREFERENCES_NOTE
            + (
                ""
                if shift_changes
                else ("" if arrange else " Gotowy grafik zostanie bez zmian.")
                if availability
                else " Dyspozycje zostaną bez zmian."
                if arrange
                else " Dyspozycje i gotowy grafik zostaną bez zmian."
            ),
        )
        if period is not None and not arrange and not period.versions.exists():
            # The effect next to it is counted on the newest schedule, which is of other months.
            notes.insert(1, COUNTS_IN.format(period=_period_label(period)))
    if hours_changes or hours_decisions:
        notes.insert(0, HOURS_NOTE)
    if not asks:
        parts = (marks, reminder, first_ask, handovers, vacation, moves, everywhere, dates, spots, pay, extra, gone)
        parts += (mine,)
        for part in parts:
            notes[:0] = part.reasons if rejected else part.notes
    notes += invite_notes
    if invites:
        notes.insert(0, INVITES_NOTE)
    waiting = actions.to_confirm(actions.numbered(proposed_now()))
    if waiting:
        buttons = sorted({f"„{actions.button_of(action, entry)}”" for action, entry in waiting})
        note = CONFIRM_NOTE.format(buttons=", ".join(buttons))
        notes.insert(0, f"{note} {NOT_WITH_THE_REST}" if actions.ordinary(proposed_now()) else note)
    if already and (only_arrange or not rejected):
        notes.insert(0, ALREADY_SET.format(what="; ".join(already)))
    if reminder.already and not rejected:
        notes.insert(0, NOT_REMINDED.format(why="; ".join(reminder.already)))
    changes = bool(actions.in_plan(proposed_now()))
    # The app writes every sentence about a rate; the words of that part stay only when it proposed nothing.
    proposed = rate_answer is not None and actions.asked_for(rate_answer)
    about_pay = rate_answer.reply.strip() if rate_answer is not None and not proposed else ""
    # The model has no leave data, so whatever it wrote about leave is a guess: the app says all of it.
    everyday = leaves.without_own_words(answer.reply) if leaves.took_part(answer) else answer.reply.strip()
    said = [everyday, settings.reply.strip() if settings else "", about_pay]
    reply = without_phone_marks(readings.joined(*said))[:1500]
    if answer.invitations and not (invites or manager_invites):
        # Nobody is invited: the notes say why, and no button waits.
        listed = tuple(f"{row.first_name} {row.last_name}".strip() for row in answer.invitations if row.last_name)
        reply = _without_inviting(reply, listed)
    reply = _without_missing_buttons(reply, {actions.button_of(action, entry) for action, entry in waiting})
    if rule_changes and not company_rules:
        reply = SAVED_IN_RULES.sub(r"\1w „Ustaleniach” okresu", reply)
    if only_arrange:
        # The answer to a question of the same message stays; words about the schedule being arranged do not.
        asked = "?" in text or re.search(r"\b(?:ile|ilu|kto|kogo|kiedy|czy|gdzie|dlaczego|czemu)\b", text, re.I)
        reply = readings.joined(_without_arranging(reply) if asked else "", only_arrange)
    elif rejected:
        reply = BLOCKED_REPLY
    elif asks:
        reply = _without_proposals(_without_app_claims(reply))
        reply = "" if _only_points(reply) else reply
    elif changes:
        if availability or shift_changes or decided or leave_entries or remind or ask:
            reply = _without_app_claims(reply)
        if company_rules:
            reply = companywide.own_words(reply, everywhere)
        if hours_changes or hours_decisions:
            # A question about overtime in the same message keeps its whole answer.
            asks_overtime = "?" in text or "nadgodzin" in text.casefold()
            reply = _without_the_difference(reply, ahead=hours.ahead and not asks_overtime)
        if first_ask.remind and remind:
            reply = collecting.without_the_request(reply)
        if not arrange:
            reply = readings.kept(reply, lambda x: not _ARRANGES.search(x))
        writer = inviter.user.full_name if inviter is not None else ""
        reply = _about_the_planned(reply, people, writer, "\n".join([text, *lines]))
        reply = _without_the_changes(reply, lines)
        reply = CHANGES_REPLY if not reply or _only_points(reply) else reply
    elif vacation.listed and not question and (not reply or _only_proposes(reply)):
        reply = ""  # the app's list of leaves is the whole answer (`kept_back`)
    elif not question and (not reply or skipped or (_only_proposes(reply) and not _only_replies(answer))):
        # Everything in the plan was already so or was left out: the notes say why, nothing waits for acceptance.
        if already:
            reply = "Nic się nie zmieniło."
        elif reminder.already:
            reply = "Nie ma komu przypominać."
        else:
            reply = NO_INVITES_REPLY if answer.invitations else NO_CHANGES_REPLY
    if question:
        reply = _without_the_question(reply, question)
    plan = {
        "scope": "rules",
        "topic": answer.topic,
        "relative_append": True,
        "blocked": rejected,
        "informational": (bool(answer.reply.strip()) or vacation.listed) and not (rejected or changes or question),
        "reply": reply or None,
        "question": question or None,
        **proposed_now(),
        "rules_before": _rules_state(items, rule_changes) if rule_changes else None,
        "left_out": [] if rejected or asks else everywhere.left_out,
        "lines": lines,
        "effects": effects,
        "notes": notes,
    }
    # Sentences with leave data: for the manager's screen only, never for the model (`leaves.shown`).
    asks_about_leave = bool(asks) and asks == vacation.question
    if kept := vacation.for_plan(blocked=rejected, asks=asks_about_leave, proposed=bool(leave_entries)):
        plan["kept_back"] = kept
    if other is not None:
        plan["other_location"] = elsewhere.entry(other)
        if settings is None and not answered:
            plan.update(reply=elsewhere.MOVE.format(other=other.name, here=location.name), notes=[])
        elif not answered:
            plan["notes"].append(elsewhere.REST.format(other=other.name))
    return plan


_COUNTS_CHANGES = re.compile(
    r"Proponuję (?:dwie|dwa|trzy|cztery|pięć|sześć|kilka|\d+) (?:zmian|ustale)\w*[^:\n]*(?=:)", re.I
)


def _without_the_changes(reply: str, lines: list[str]) -> str:
    """ "Proponuję trzy zmiany na luty: dyspozycje Tomasza, wolne niedziele…" says what stands right under it in the
    plan: only the start of the sentence stays, a list after it goes too."""
    counted = _COUNTS_CHANGES.match(reply)
    if counted is None or len(lines) < 2:
        return reply
    first, *rest = reply.split("\n")
    listed = first.rstrip().endswith(":")
    after = [] if listed else readings.sentences(first)[1:]
    while listed and rest and readings.is_item(rest[0]):
        rest.pop(0)
    return "\n".join([" ".join([f"{counted[0]}.", *after]), *rest])


def _full_stop(text: str) -> str:
    """ "…najwyżej 30 godz." keeps its one full stop."""
    return text if text.endswith(".") else f"{text}."


def _instruction_key(employee: str, data: dict[str, Any]) -> tuple:
    """Equal for two instructions that say the same; "A bez B" and "B bez A" are one."""
    subject = str(data.get("subject_employee") or "")
    fields = {k: v for k, v in data.items() if k != "subject_employee" and v not in (None, False, "", [])}
    return frozenset({employee, subject} - {""}), repr(sorted(fields.items()))


def _places_of_removed(instructions: list[ManagerInstruction], removed: list[str]) -> dict[str, list[int]]:
    """employee id -> the places the removed instructions about them leave, counted on the list without them (as
    `_apply_agreements` counts)."""
    places: dict[str, list[int]] = {}
    gone = 0
    for number, row in enumerate(instructions, start=1):
        if str(row.pk) in removed:
            places.setdefault(str(row.employee_id), []).append(number - gone)
            gone += 1
    return places


def _month_as_written(text: str, period: SchedulePeriod | None, today: date) -> tuple[list[str], str]:
    """(the days of the one month the manager names for an instruction, the sentence that names it when there are
    more). "Uwzględnij prośbę Anny o ranne zmiany w lutym" came back without days, and the plan changed the schedule of
    December and January (try-out of 1.01.2027). Nothing when the agreements are of that month anyway."""
    from apps.assistant import calendars

    named = _months_named(text)
    if len({month for _, month in named}) != 1 or LASTING_WORDS.search(text):
        return [], ""
    if any(word not in ("w", "we", "na") for word, _ in named):
        return [], ""
    first, last = calendars._month(today, named[0][1])
    inside = period is not None and first.replace(day=1) <= period.start and period.end <= last
    if inside or first > today + timedelta(days=270):
        return [], ""
    parts = readings.sentences(text)
    about = next((part for part in parts if tools.MONTH_WORD.search(part)), "")
    return readings.day_range(first, last), about if len(parts) > 1 else ""


def _weekday_of(day: str) -> int:
    return date.fromisoformat(day).isoweekday()


def _what_is_unknown(new: llm.NewInstruction, others: dict[str, str], shift_types: dict[str, str]) -> str:
    """Which name of an instruction the location does not have (the second person, a shift); "" when it is
    something else."""
    if new.type in ("unikaj_osoby", "preferuj_osobe"):
        if not (new.other_person or "").strip():
            return f"Polecenie o osobie „{new.person}”: napisz, o jaką drugą osobę chodzi."
        if readings.find_person(new.other_person, others) is None:
            return _unknown_person(new.other_person.strip()[:80], others)
    for shift in (new.shift_type, new.next_shift_type):
        if shift and readings._lookup(shift, shift_types) is None:
            known = ", ".join(shift_types) or "brak"
            return f"Nie ma w tym lokalu zmiany „{shift.strip()[:40]}”. Zmiany w lokalu: {known}."
    return ""


def _never_staffed(location: Location, employee: str, data: dict[str, Any], period: SchedulePeriod) -> bool:
    """Whether no day of the instruction has a place this person could take: the location is closed then, or the
    staffing has no shift (of the one named) for their positions."""
    days = readings.dates_in(data, period.start, period.end)
    mine = Position.objects.for_company(location.company_id).filter(location=location, employees__pk=employee)
    fields = {"location": location, "position__in": list(mine)}
    if data.get("shift_type"):
        fields["shift_type_id"] = data["shift_type"]
    weekdays = {
        weekday
        for model in (StaffingRule, SpareStaffingRule)
        for weekday in model.objects.for_company(location.company_id)
        .filter(count__gt=0, **fields)
        .values_list("weekday", flat=True)
    }
    dated = StaffingException.objects.for_company(location.company_id).filter(count__gt=0, date__in=days, **fields)
    extra = set(dated.values_list("date", flat=True))
    closed = set(
        LocationClosure.objects.for_company(location.company_id)
        .filter(location=location, date__in=days)
        .values_list("date", flat=True)
    )
    return bool(days) and not any(d not in closed and (d.weekday() in weekdays or d in extra) for d in days)


# ------------------------------------------------------------------------- inviting people (the manager's chat)

# People one plan may invite (a file's list); the rest is left out with a note.
MAX_INVITES = 100
INVITES_NOTE = (
    "Zaproszenia zapiszę po zatwierdzeniu. SMS-a nie wysyłam: powiedz tym osobom, żeby zalogowały się w Grafikomacie "
    "swoim numerem, a zobaczą zaproszenie."
)
CONFIRM_NOTE = "Ważne zmiany potwierdzasz osobno, ich własnym przyciskiem: {buttons}."
NOT_WITH_THE_REST = "„Zatwierdź zmiany” ich nie zapisze."
MAX_LISTED_SKIPS = 15
# The assistant reads numbers without a country code as Polish. Excel drops a leading 0, so a Ukrainian 050… arrives
# as a Polish-looking 50…: when a list also has numbers of another country, the manager is told (Prelint on #81).
MIXED_COUNTRIES_NOTE = (
    "Część numerów ma kierunkowy innego kraju, a numery bez kierunkowego czytam jako polskie. Sprawdź je. Listę osób "
    "z jednego kraju zaprosisz też w „Pracownicy” → „Zaproś kilka osób”, gdzie wybierzesz kraj numerów."
)


def _mixed_countries(people: list[invitations.Person]) -> bool:
    """Some numbers have another country's code while others, written without a code, were read as Polish."""
    foreign = any(not p.phone_e164.startswith(POLISH_PREFIX) for p in people)
    codeless = any(
        p.phone_e164.startswith(POLISH_PREFIX) and not p.phone.strip().startswith(("+", "00")) for p in people
    )
    return foreign and codeless


def pretty_phone(e164: str) -> str:
    """+48512345678 → 512 345 678, +380501234567 → +380 50 123 4567 (as the app shows numbers)."""
    return phone_for_text(e164)


def _person_words(first: str, last: str) -> str:
    return f"{first} {last}".strip() or "Osoba bez imienia"


def _checked_invites(
    location: Location,
    answer: llm.CommandPlan,
    inviter: TenantContext | None,
    phones: people_list.PhoneMask | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], list[str]]:
    """(invitations of employees and their lines; invitations of managers, each confirmed on its own; notes about the
    people left out), as (employees, managers, lines, notes)."""
    from apps.assistant.actions import MAX_SENSITIVE, sensitive_entry

    rows = answer.invitations
    if not rows:
        return [], [], [], []
    if inviter is None:
        return [], [], [], ["Zapraszać ludzi może tylko kierownik lokalu."]
    managed = {loc.name: loc for loc in inviter.managed_locations().filter(archived_at__isnull=True)}
    people, unknown, as_employees = [], [], []
    for row in rows[:MAX_INVITES]:
        target = location
        if row.location:
            target = managed.get(people_list._match(row.location, {name: name for name in managed}) or "")
        positions = {}
        if target is not None:
            positions = {
                p.name: p.pk
                for p in Position.objects.for_company(location.company_id).filter(
                    location=target, removed_at__isnull=True
                )
            }
        position_ids, missing = [], []
        for name in row.positions[:10]:
            found = people_list._match(name, positions)
            if found is None:
                missing.append(name.strip()[:60])
            elif found not in position_ids:
                position_ids.append(found)
        raw = phones.number(row.phone) if phones and row.phone else None
        # A manager only from the owner's own words: a file's "kierownik" (often a shift leader) or a planted line
        # must not hide a manager in a long list (Prelint on #77).
        demoted = bool(row.manager and raw and phones.only_in_file(row.phone))
        role = Role.MANAGER if row.manager and not demoted else Role.EMPLOYEE
        person = invitations.Person(
            phone=raw or "",
            first_name=row.first_name.strip()[:80],
            last_name=row.last_name.strip()[:120],
            position_ids=position_ids,
            location_id=target.pk if target else location.pk,
            role=role,
        )
        if target is None:
            person.problem = f"nie ma lokalu „{row.location.strip()[:60]}”"
        elif row.phone and raw is None:
            person.problem = "numeru nie ma w Twojej wiadomości ani w pliku"
        people.append((person, missing))
        if demoted:
            as_employees.append(person)
    to_check = [person for person, _ in people if person.problem is None]
    invitations.check_people(inviter, location, to_check)
    invites, managers, lines, skipped = [], [], [], []
    several = any(person.problem is None and person.location.pk != location.pk for person, _ in people)
    ready = [person for person, _ in people if person.problem is None]
    for person, missing in people:
        name = _person_words(person.first_name, person.last_name)
        if person.problem is not None:
            skipped.append(f"{name} ({invitations.short_problem(person.problem)})")
            continue
        entry = {
            "location_id": str(person.location.pk),
            "phone": person.phone_e164,
            "first_name": person.first_name,
            "last_name": person.last_name,
            "position_ids": [str(pk) for pk in person.position_ids],
            "role": person.role,
        }
        names = {pk: label for label, pk in _position_names(person.location).items()}
        parts = [name, pretty_phone(person.phone_e164)]
        chosen = [names[pk] for pk in person.position_ids if pk in names]
        if chosen:
            parts.append(", ".join(chosen))
        if person.role == Role.MANAGER:
            if len(managers) == MAX_SENSITIVE:
                skipped.append(f"{name} (naraz zapraszam najwyżej {MAX_SENSITIVE} kierowników)")
                continue
            line = f"Zaproszę jako kierownika lokalu {person.location.name}: {', '.join(parts)}."
            managers.append(sensitive_entry(line, **entry))
        else:
            invites.append(entry)
            lines.append(f"Zaproszę: {', '.join(parts)}{f' (lokal {person.location.name})' if several else ''}.")
        if missing:
            unknown.append(f"{name}: {', '.join(missing)}")
    notes = []
    if _mixed_countries(ready):
        notes.append(MIXED_COUNTRIES_NOTE)
    demoted = [_person_words(p.first_name, p.last_name) for p in as_employees if p.problem is None]
    if demoted:
        hint = (
            " Kierownika zaprosisz w „Pracownicy” albo podając mi jego numer w wiadomości."
            if inviter.role == Role.OWNER
            else ""
        )
        notes.append(
            "Z pliku zapraszam tylko pracowników, więc jako pracownika zaproszę: "
            + ", ".join(demoted[:MAX_LISTED_SKIPS])
            + "."
            + hint
        )
    if skipped:
        listed = "; ".join(skipped[:MAX_LISTED_SKIPS])
        more = f" i {len(skipped) - MAX_LISTED_SKIPS} innych" if len(skipped) > MAX_LISTED_SKIPS else ""
        notes.append(f"Nie zaproszę: {listed}{more}.")
    if unknown:
        notes.append(
            "Tych stanowisk nie ma w lokalu, więc ich nie ustawię: "
            + "; ".join(unknown[:MAX_LISTED_SKIPS])
            + ". Dodasz je w „Ustawieniach lokalu”, a osobom ustawisz w „Pracownicy”."
        )
    if len(rows) > MAX_INVITES:
        notes.append(
            f"Naraz zapraszam najwyżej {MAX_INVITES} osób. Resztę listy wyślij w kolejnej wiadomości albo zaproś "
            "w „Pracownicy” („Zaproś kilka osób”)."
        )
    return invites, managers, lines, notes


def _position_names(location: Location) -> dict[str, Any]:
    return {
        p.name: p.pk
        for p in Position.objects.for_company(location.company_id).filter(location=location, removed_at__isnull=True)
    }


def _period_label(period: SchedulePeriod) -> str:
    return f"{period.start:%d.%m}–{period.end:%d.%m.%Y}"


def _personal_effects(sc, location, additions, removed, names, shift_names, period=None) -> list[str]:
    from dataclasses import replace

    from apps.rules.api import preview_version
    from apps.scheduling.problem_builder import build_problem_for_version, instruction_request
    from engine.validator import validate

    version = preview_version(sc, location, period)
    if version is None:
        return ["Ten lokal nie ma jeszcze grafiku do porównania."]
    built, schedule = build_problem_for_version(version)
    problem = built.problem
    start, end = problem.period_start, problem.period_end
    status = "opublikowany" if version.published_at else "szkic"
    when = f"{start:%d.%m}–{end:%d.%m.%Y} (wersja {version.number}, {status})"
    new_requests = []
    lines = []
    for i, entry in enumerate(additions):
        req = instruction_request(
            entry["data"], entry["employee"], f"preview-{i}", i + 1, start, end, names, shift_names
        )
        if (
            req is None
            or req.employee not in problem.employee_by_id
            or (req.subject_employee and req.subject_employee not in problem.employee_by_id)
        ):
            label = readings.describe(entry["data"], names[entry["employee"]], names, shift_names)
            lines.append(f"{label} — poza grafikiem {when}.")
        else:
            new_requests.append(req)
    removed_ids = {f"instruction:{pk}" for pk in removed}
    old_requests = [r for r in problem.requests if r.id in removed_ids]
    report = validate(replace(problem, requests=tuple([*old_requests, *new_requests])), schedule)
    degrees = {m.request_id: m.degree for m in report.requests}
    for req in [*old_requests, *new_requests]:
        label = "Usuwane polecenie" if req.id in removed_ids else "Nowe polecenie"
        worked = any(schedule.get(s.id) == req.employee and req.covers(s.date) for s in problem.slots)
        if not worked and req.type in ("prefer_person", "avoid_person", "shift_type", "position"):
            outcome = "brak przydziałów tej osoby w podanych dniach"
        elif req.id in degrees:
            outcome = f"wykonanie {100 * (1 - degrees[req.id]):.0f}%"
        else:
            outcome = "brak danych do oceny"
        lines.append(f"{label} na grafiku {when}: {req.summary} — {outcome}.")
    if removed_ids - {r.id for r in old_requests}:
        lines.append(f"Usuwane polecenie nie dotyczy grafiku {when}.")
    return lines


ALREADY_SET = "To już jest ustawione: {what}."
NOT_REMINDED = "Bez przypomnienia: {why}."
PREFERENCES_NOTE = "Polecenia o osobach są preferencjami: generator spróbuje je spełnić, ale nie gwarantują przydziału."
COUNTS_IN = "Polecenia z tego planu liczą się tylko przy układaniu grafiku na okres {period}."
ORDER_NOTE = (
    "Polecenia mają kolejność: to wyżej wygrywa, gdy nie da się spełnić wszystkich. Kolejność możesz zmienić na "
    "liście poleceń."
)
RULES_GO_TO_AGREEMENTS = "Zmiany zasad zapiszę w „Ustaleniach” okresu. „Zasady” lokalu zostaną bez zmian."
SOFT_RULES_NOTE = (
    " Zasadę, która nie jest „bez wyjątków”, generator może złamać, gdy inaczej zostałaby zmiana bez obsady."
)


def _changed_items(items: list, changes: list[dict[str, Any]]) -> list:
    """The rule list after the plan's changes (`items` is not modified)."""
    result = [item.model_copy(deep=True) for item in items]
    moved: list[tuple[int, Any]] = []
    for change in changes:
        item = next((i for i in result if i.code == change["code"]), None)
        if item is None:
            continue
        was_enabled = item.enabled
        if "enabled" in change:
            item.enabled = change["enabled"]
            if not item.enabled:
                item.is_hard = False
        item.params = {**item.params, **change.get("params", {})}
        if "is_hard" in change:
            item.is_hard = bool(change["is_hard"]) and item.enabled
        if "place" in change:
            moved.append((change["place"], item))
        elif item.enabled and not was_enabled:
            # Newly switched on with no place given: the least important of the rules that are on.
            result.remove(item)
            last_on = max((n for n, other in enumerate(result) if other.enabled), default=-1)
            result.insert(last_on + 1, item)
    # All moved rules leave the list first and come back from the top, so each ends in the place the plan names.
    for _, item in moved:
        result.remove(item)
    for place, item in sorted(moved, key=lambda pair: pair[0]):
        result.insert(min(place, len(result) + 1) - 1, item)
    return result


@contextmanager
def _saving(ctx: TenantContext, command: AssistantCommand, *statuses: str):
    """One accepted plan while it is being saved: one transaction, the locks, and whether it may still be accepted."""
    from apps.assistant import actions

    with transaction.atomic():
        agreements.lock_location(command.location)
        locked = ctx.qs(AssistantCommand).select_for_update().get(pk=command.pk)
        if locked.status not in statuses:
            raise HttpError(409, NOT_ANY_MORE)
        if timezone.now() >= locked.created_at + COMMAND_MAX_AGE:
            raise HttpError(409, "Propozycja wygasła po 24 godzinach. Wyślij polecenie ponownie, aby przygotować nową.")
        location = ctx.qs(Location).select_for_update().get(pk=command.location_id)
        with through_assistant(locked):
            yield actions.Saving(ctx, locked, location, locked.plan or {})
        locked.save(update_fields=["status", "decided_at", "generation_run", "plan"])
    command.status, command.decided_at = locked.status, locked.decided_at
    command.generation_run, command.plan = locked.generation_run, locked.plan


def apply_command(ctx: TenantContext, command: AssistantCommand) -> None:
    """The manager accepted the plan: change the rule list (the owner: also "Zasady" of other locations), the
    instructions, the hours, people's shifts and their availability, send the reminder or the first request for
    availability and queue the arranging the plan asks for, in one transaction (when arranging cannot start, nothing
    is saved). Its sensitive entries stay as they are: each waits for `confirm_command`."""
    from apps.assistant import actions

    with _saving(ctx, command, AssistantCommand.Status.READY) as saving:
        if not actions.ordinary(saving.plan):
            raise HttpError(409, NOT_ANY_MORE)
        actions.save(saving)
        if saving.notes:
            saving.command.plan = {**saving.plan, "notes": [*(saving.plan.get("notes") or []), *saving.notes]}
        saving.command.status = AssistantCommand.Status.APPLIED
        saving.command.decided_at = timezone.now()


def confirm_command(ctx: TenantContext, command: AssistantCommand, number: int) -> None:
    """The manager pressed the button of one sensitive entry of the plan. Also after the rest was accepted; the plan
    counts as accepted once nothing in it waits any more."""
    from apps.assistant import actions, removals

    with transaction.atomic():
        # The row of "Usunięte" that is coming back is locked before anything else, as its screen does.
        removals.lock_first(ctx, actions.entry_numbered(command.plan, number))
        with _saving(ctx, command, AssistantCommand.Status.READY, AssistantCommand.Status.APPLIED) as saving:
            actions.confirm(saving, number)
            if saving.notes:
                saving.command.plan = {**saving.plan, "notes": [*(saving.plan.get("notes") or []), *saving.notes]}
            plan = saving.command.plan
            waits = any(not entry["confirmed_at"] for _, entry in actions.to_confirm(plan))
            if saving.command.status == AssistantCommand.Status.READY and not waits and not actions.ordinary(plan):
                saving.command.status = AssistantCommand.Status.APPLIED
                saving.command.decided_at = timezone.now()


def drop_file_text(attachment: dict | None) -> dict | None:
    """Once the assistant has read the file, only its name stays: the plan holds what it found, and the file may
    hold more than the list (addresses, PESEL)."""
    return {"name": attachment.get("name", "")} if attachment else attachment


def _person_to_invite(entry: dict[str, Any]) -> invitations.Person:
    return invitations.Person(
        phone=entry["phone"],
        first_name=entry.get("first_name", ""),
        last_name=entry.get("last_name", ""),
        position_ids=entry.get("position_ids") or [],
        location_id=entry.get("location_id"),
        role=entry.get("role", Role.EMPLOYEE),
    )


def _apply_manager_invite(ctx: TenantContext, location: Location, entry: dict[str, Any]) -> None:
    """Invite one manager (only the owner may, as on the screen), or say why not any more."""
    _, skipped = invitations.invite_people(ctx, location, [_person_to_invite(entry)])
    for person in skipped:
        raise HttpError(409, f"Nie zaproszę tej osoby: {invitations.short_problem(person.problem or '')}.")


def _apply_invites(ctx: TenantContext, location: Location, plan: dict[str, Any]) -> str:
    """Invite the plan's people (the manager's rights now). Who cannot be invited any more is left out, the rest is
    saved: the returned note names them ("" when everyone was invited)."""
    people = [_person_to_invite(entry) for entry in plan.get("invites") or []]
    _, skipped = invitations.invite_people(ctx, location, people)
    if not skipped:
        return ""
    words = "; ".join(
        f"{_person_words(p.first_name, p.last_name)} ({invitations.short_problem(p.problem or '')})"
        for p in skipped[:MAX_LISTED_SKIPS]
    )
    more = f" i {len(skipped) - MAX_LISTED_SKIPS} innych" if len(skipped) > MAX_LISTED_SKIPS else ""
    return f"Tych osób nie zaprosiłem, bo w międzyczasie coś się zmieniło: {words}{more}."


def _apply_arrange(ctx: TenantContext, command: AssistantCommand, location: Location, entry: dict[str, Any]):
    """Queue the arranging of the plan (after its agreements, in the caller's transaction)."""
    from apps.scheduling.editing import latest_version
    from apps.scheduling.generation import request_generation

    first, rule_set = bool(entry.get("first")), command.rule_set
    if not first:
        if rule_set is None or str(rule_set.period_id) != entry["period_id"]:
            raise HttpError(409, STALE_ARRANGE)
        agreements.require_open(rule_set)
    period = ctx.qs(SchedulePeriod).filter(pk=entry["period_id"], location=location).first()
    # Accepting a first schedule is no consent to lose one that somebody arranged and corrected meanwhile.
    if period is None or (latest_version(period) is None) != first:
        raise HttpError(409, STALE_ARRANGE)
    try:
        [run] = request_generation(ctx, [period], different=bool(entry.get("different")))
    except HttpError as exc:
        raise HttpError(exc.status_code, f"{exc.message} {NOTHING_SAVED}") from exc
    return run


def _rules_state(items: list, changes: list[dict[str, Any]]) -> dict[str, Any]:
    """What the plan's rule changes were compared with: the settings of these rules, and the order of the rules that
    are on when the plan gives one a place (JSON values, saved in the plan as `rules_before`)."""
    codes = {change["code"] for change in changes}
    return {
        "settings": {
            item.code: [item.enabled, item.is_hard, {name: str(value) for name, value in item.params.items()}]
            for item in items
            if item.code in codes
        },
        "order": [item.code for item in items if item.enabled] if any("place" in c for c in changes) else None,
    }


def _apply_agreements(ctx: TenantContext, locked: AssistantCommand, location: Location, plan: dict[str, Any]) -> None:
    if locked.rule_set_id is None:
        raise HttpError(409, "Ten plan nie ma przypisanego zestawu zasad. Wyślij polecenie ponownie.")
    agreements.require_open(locked.rule_set)
    removed = set(plan.get("remove_instructions") or [])
    existing = {
        str(pk)
        for pk in ctx.qs(ManagerInstruction)
        .filter(location=location, rule_set=locked.rule_set, pk__in=removed)
        .values_list("pk", flat=True)
    }
    if removed != existing:
        raise HttpError(409, "Polecenie poprawiane w tym planie już się zmieniło. Napisz polecenie jeszcze raz.")
    people = set(_people(location).values())
    shifts = {str(s.pk) for s in _shift_types(location)}
    for new in plan.get("new_instructions") or []:
        data = new["data"]
        if (
            new["employee"] not in people
            or (data.get("subject_employee") and data["subject_employee"] not in people)
            or any(data.get(key) and data[key] not in shifts for key in ("shift_type", "next_shift_type"))
            or not agreements.positions_held(location, new["employee"], data)
        ):
            raise HttpError(409, "Osoby lub zmiany z tego planu już się zmieniły. Napisz polecenie jeszcze raz.")
    if plan.get("rule_changes"):
        sc = rules_scope(ctx, location, locked.rule_set)
        items = _rule_items(sc)
        before = plan.get("rules_before")  # None: a plan made before 31.12.2026
        if before is not None and before != _rules_state(items, plan["rule_changes"]):
            raise HttpError(409, STALE_RULES)
        agreements.save_items(
            locked.rule_set,
            _changed_items(items, plan["rule_changes"]),
            {change["code"] for change in plan["rule_changes"]},
        )
    ctx.qs(ManagerInstruction).filter(
        location=location, rule_set=locked.rule_set, pk__in=plan.get("remove_instructions") or []
    ).delete()
    rows = _instructions(location, locked.rule_set)
    for new in plan.get("new_instructions") or []:
        employee = ctx.qs(EmployeeProfile).filter(works_in_q(location), pk=new["employee"]).first()
        if employee is None:
            raise HttpError(409, "Osoba z tego planu nie pracuje już w tym lokalu. Napisz polecenie jeszcze raz.")
        row = ManagerInstruction(
            company=ctx.company,
            location=location,
            rule_set=locked.rule_set,
            employee=employee,
            data=new["data"],
            position=0,
            source_text=locked.text,
            created_by=ctx.user,
        )
        place = new.get("place")
        # Pending plans from older workers expressed even "at the end" as an absolute number.
        if (
            "relative_append" not in plan
            and len(plan["new_instructions"]) == 1
            and any(word in plan.get("reply", "").lower() for word in ("na koniec", "na końcu"))
        ):
            place = None
        if place is None:
            rows.append(row)
        else:
            rows.insert(max(0, min(int(place) - 1, len(rows))), row)
    renumber(rows)


def _apply_hours(ctx: TenantContext, location: Location, plan: dict[str, Any]) -> None:
    """Decisions first, then the manager's own changes; any refusal undoes the whole plan (the caller's block)."""
    from apps.scheduling.models import Assignment, ScheduleVersion
    from apps.worktime import services as worktime
    from apps.worktime.models import HoursChange

    try:
        for decision in plan.get("hours_decisions") or []:
            change = ctx.qs(HoursChange).filter(pk=decision["change_id"], location=location).first()
            if change is None:
                raise HttpError(409, worktime.DECIDED)
            worktime.decide(
                change, ctx.user, approve=decision["approve"], force=False, known=decision.get("problems") or ()
            )
        for entry in plan.get("hours_changes") or []:
            # By the shift's key, so a correction published since with the same shift still finds it.
            assignment = (
                ctx.qs(Assignment)
                .filter(
                    employee_id=entry["employee"],
                    shift__location=location,
                    shift__slot_key=entry["slot_key"],
                    shift__version__period_id=entry["period_id"],
                    shift__version__status=ScheduleVersion.Status.PUBLISHED,
                )
                .first()
            )
            if assignment is None:
                raise HttpError(409, STALE_HOURS)
            worktime.set_hours(
                assignment,
                worktime.parse_time(entry["start_time"]),
                worktime.parse_time(entry["end_time"]),
                entry.get("reason") or "",
                ctx.user,
                employee_id=entry["employee"],
                seen=worktime.Seen.from_dict(entry.get("seen")),
                force=False,
                known=entry.get("problems") or (),
            )
    except HttpError as exc:
        raise HttpError(409, f"{exc.message} {NOTHING_SAVED} Napisz polecenie jeszcze raz.") from exc


def renumber(rows: list[ManagerInstruction]) -> None:
    for position, row in enumerate(rows, start=1):
        if row.position != position or row._state.adding:
            row.position = position
            row.save()
