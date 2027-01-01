"""Leave in the manager's chat, with no leave data in the model (docs/plan.md 101).

The model never gets who has a leave or when (plan.md 86 and 90). From a message it passes on only what the manager
wrote: whose request to approve or refuse, whose approval to take back (`CommandPlan.leave_decisions`), or that the
message asks about leave and about which days (`leaves_asked`). The app finds the rows itself, the ones the tab
"Urlopy" and the calendars show this manager, and writes their days into the plan and under the answer.

Whatever is written here about a leave stays out of what a later message sends to the model: the plan's entries carry
their own lines (`plan["leaves"]`) and the other sentences sit in `plan["kept_back"]`. `shown` joins them for the
screens; the history (`context.command_history`) reads neither and gets `FOR_THE_MODEL` instead.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from django.db import transaction
from ninja.errors import HttpError

from apps.assistant import llm, readings, services
from apps.leave import services as leave_services
from apps.leave.models import LeaveRequest
from apps.notifications.services import stretches_words
from apps.staffing.models import EmployeeProfile, works_in_q
from apps.staffing.removal import lock_company
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location

Status = LeaveRequest.Status

MAX_DECISIONS = 30
MAX_LISTED = 30

# The only words about leave a later message sends to the model: that the app asked, answered, or a plan decided.
ASKED = "Aplikacja zapytała kierownika, o który urlop tej osoby chodzi (szczegóły widzi tylko kierownik)."
FOR_THE_MODEL = "Plan z decyzjami o urlopach (szczegóły widzi tylko kierownik)."
ANSWERED = "Aplikacja odpowiedziała kierownikowi o urlopach (szczegóły widzi tylko kierownik)."

SAVED_NOTE = (
    "Decyzje o urlopach zapiszę od razu po zatwierdzeniu. Te osoby dostaną powiadomienie. Grafik i kalendarze się "
    "nie zmienią."
)
FINAL_NOTE = (
    "Odrzuconego albo cofniętego urlopu nie da się potem zatwierdzić: ta osoba musi poprosić o urlop jeszcze raz."
)
TOO_MANY = f"Najwyżej {MAX_DECISIONS} decyzji o urlopach naraz. Podziel polecenie na mniejsze części."
CONTRADICTION = "Ten sam urlop ma być i zatwierdzony, i odrzucony. Napisz, co z nim zrobić."
WHOSE = "Cofnięcie zgody na urlop: napisz, o czyj urlop chodzi."
ELSEWHERE = "O urlopie osoby {name} decydują kierownicy jej głównego lokalu: {home}."
IN_THAT_CHAT = " Napisz to w rozmowie lokalu {home}."
NOBODY_WAITS = "Żaden wniosek o urlop nie czeka teraz na decyzję w lokalu {location}."
NO_REQUEST = "{name} nie ma wniosku o urlop, który czeka na decyzję."
NOT_THOSE_DAYS = "{name} nie ma w tych dniach wniosku o urlop, który czeka na decyzję."
APPROVED_ALREADY = " Ma zatwierdzony urlop: {days}."
TO_WITHDRAW = " Żeby cofnąć zgodę, napisz „cofnij zgodę na urlop: {name}”."
NOT_APPROVED = "{name} nie ma zatwierdzonego urlopu, na który można cofnąć zgodę."
WAITS_INSTEAD = " Ma wniosek, który czeka: {days}. Żeby go odrzucić, napisz „odrzuć urlop: {name}”."
NO_SUCH_NUMBER = "Nie ma urlopu o takim numerze. Napisz jeszcze raz, o czyj urlop i o które dni chodzi."
HOW_TO_PICK = "O który chodzi? Napisz numer, pierwszy dzień urlopu albo „wszystkie”."
SEVERAL_WAIT = "{name} ma więcej niż jeden wniosek o urlop, który czeka na decyzję."
SEVERAL_APPROVED = "{name} ma więcej niż jeden zatwierdzony urlop."
CHANGED = "Ten urlop zmienił się od czasu propozycji: {name}. Napisz polecenie jeszcze raz."
GONE = "Tego urlopu już nie ma albo decyduje o nim teraz inny kierownik."
PAST = "Urlopów, które już minęły, tu nie widać: lista zaczyna się od dzisiaj."
LISTED = "Zgłoszone urlopy w lokalu {location}{who} ({span}):"
LISTED_WAITING = "Wnioski o urlop, które czekają na decyzję, w lokalu {location}{who} ({span}):"
NOBODY = "Nikt z lokalu {location} nie ma zgłoszonego urlopu ({span})."
NOT_THIS_PERSON = "{name} nie ma zgłoszonego urlopu ({span})."
NOTHING_WAITS = "Żaden wniosek o urlop nie czeka na decyzję w lokalu {location} ({span})."
NOTHING_WAITS_FOR = "{name} nie ma wniosku o urlop, który czeka na decyzję ({span})."
OTHERS_ELSEWHERE = "Nie ma tu wniosków osób, które mają inny lokal główny: o nich decydują jego kierownicy."
MORE = "Pokazano {shown} z {count}. Wszystkie zobaczysz w zakładce „Urlopy”."
DECIDE_HERE = "Decyzję podejmiesz w zakładce „Urlopy” albo tutaj: napisz, czyj urlop zatwierdzić albo odrzucić."

STATUS_WORDS = {Status.PENDING: "czeka na decyzję", Status.APPROVED: "zatwierdzony"}
# What a decision expects the leave to be, and what the plan says it will do.
EXPECTS = {"approve": Status.PENDING, "reject": Status.PENDING, "withdraw": Status.APPROVED}
LINES = {
    "approve": "Zatwierdzę urlop: {name}, {days}.",
    "reject": "Odrzucę wniosek o urlop: {name}, {days}. W kalendarzu te dni zostaną „nie mogę”.",
    "withdraw": "Cofnę zgodę na urlop: {name}, {days}. W kalendarzu te dni zostaną „nie mogę”.",
}


@dataclass
class Leaves:
    """What the plan decides about leave and what the app says about it. `notes` and `reasons` hold no leave data (a
    name the location does not have); `kept` is `plan["kept_back"]`."""

    entries: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    kept: dict[str, Any] = field(default_factory=dict)
    rejected: bool = False
    # `ASKED` when the app asks which request is meant; the question itself is in `kept`.
    question: str = ""
    # The app answered a question about leave under the reply.
    listed: bool = False

    def refuse(self, text: str, *, private: bool = True) -> None:
        """`private`: the sentence says something about a leave, so only the manager reads it."""
        if private:
            self.kept.setdefault("reasons", []).append(text)
        else:
            self.notes.append(text)
            self.reasons.append(text)
        self.rejected = True

    def for_plan(self, *, blocked: bool, asks: bool, proposed: bool) -> dict[str, Any] | None:
        """`plan["kept_back"]` of a plan that is `blocked`, `asks` the question about a leave, or has the decisions
        `proposed`. A plan that asks about something else says nothing of them yet."""
        kept: dict[str, Any] = {}
        if self.kept.get("reply"):
            kept["reply"] = self.kept["reply"]
        if asks and self.kept.get("question"):
            kept.update(question=self.kept["question"], asked=self.kept["asked"])
        elif blocked:
            kept["notes"] = self.kept.get("reasons", [])
        elif proposed:
            kept["notes"] = self.kept.get("notes", [])
        return {key: value for key, value in kept.items() if value} or None


# "Ma wolne od 15 do 19 marca", "jest nieobecna": a guess about a leave without the word.
_ABOUT_LEAVE = re.compile(r"urlop|wnios|woln|nieobecn", re.I)


def took_part(answer: llm.CommandPlan) -> bool:
    return bool(answer.leave_decisions or answer.leaves_asked)


def without_own_words(reply: str) -> str:
    """The model's answer without its sentences about leave: it has no leave data, so the app says all of it."""
    return readings.kept(reply, lambda x: not _ABOUT_LEAVE.search(x))


def without_own_question(question: str) -> str:
    """The model's question without one about a leave: it cannot know what to ask about, the app asks its own."""
    return "" if _ABOUT_LEAVE.search(question or "") else question


def asked_before(plan: dict[str, Any] | None) -> dict[str, Any] | None:
    """The requests the app numbered in its question, when `plan` is the answer right before the message."""
    return ((plan or {}).get("kept_back") or {}).get("asked")


def shown(plan: dict[str, Any], *, waiting: bool = True) -> dict[str, Any]:
    """The plan's words as its manager reads them: with the app's sentences about leave, which the model never gets.
    `notes` are only the ones kept back, to put before the plan's own. `waiting`: the plan is still to be accepted,
    so the notes about what accepting it will do stay."""
    kept = plan.get("kept_back") or {}
    reply = "\n\n".join(filter(None, [plan.get("reply"), kept.get("reply")]))
    promises = () if waiting else (SAVED_NOTE, FINAL_NOTE)
    return {
        "reply": reply or None,
        "question": kept.get("question") or plan.get("question"),
        "lines": [*(plan.get("lines") or []), *(entry["line"] for entry in plan.get("leaves") or [])],
        "notes": [note for note in kept.get("notes") or [] if note not in promises],
    }


def for_the_model(plan: dict[str, Any] | None) -> str:
    """What the history of the chat says about the leave part of an earlier plan: never whose leave or when."""
    plan = plan or {}
    if plan.get("leaves"):
        return FOR_THE_MODEL
    return ANSWERED if plan.get("kept_back") and plan.get("question") != ASKED else ""


# ------------------------------------------------------------------------------------------------- reading


def _day(value: str) -> date | None:
    return readings._parse_date(value) if value else None


def _days(leave: LeaveRequest) -> str:
    """ "pon. 01.02 – pt. 05.02", with the days as everywhere in a plan."""
    short = services._short_day
    return stretches_words(
        leave.days, lambda first, last: short(first) if first == last else f"{short(first)} – {short(last)}"
    )


def _rows(ctx: TenantContext, profiles, statuses, today: date) -> list[LeaveRequest]:
    """Leaves that are not over, the nearest first."""
    return list(
        ctx.qs(LeaveRequest)
        .filter(employee__in=profiles, status__in=statuses, last_day__gte=today)
        .select_related("employee__membership__user", "employee__home_location")
        .order_by("first_day", "created_at", "pk")
    )


def _between(rows: list[LeaveRequest], first: date | None, last: date | None) -> list[LeaveRequest]:
    """The leaves with a day from `first` to `last` (None: no limit on that side)."""
    return [
        row
        for row in rows
        if any((first is None or first <= day) and (last is None or day <= last) for day in row.dates)
    ]


def _profiles(ctx: TenantContext, location: Location):
    """The people of the chat's location who are on its lists."""
    return (
        ctx.qs(EmployeeProfile)
        .filter(works_in_q(location), is_active=True, removed_at__isnull=True)
        .select_related("membership__user", "home_location")
    )


# ------------------------------------------------------------------------------------------------- the question


def _listed(ctx: TenantContext, location: Location, asked: llm.LeavesAsked, people: dict[str, str], today: date) -> str:
    """The answer to "kto ma urlop?": the leaves of the location's people, as this manager sees them in the app. With
    a decision only about the people whose main location they manage; of the others only the days, as in their
    calendars."""
    names = {pid: label for label, pid in people.items()}
    profiles = _profiles(ctx, location)
    who = ""
    if asked.person.strip() and asked.person.strip() != "*":
        employee = readings.find_person(asked.person, people)
        if employee is None:
            return services._unknown_person(asked.person.strip()[:80], people)
        profiles, who = profiles.filter(pk=employee), names[employee]
    first, last = _day(asked.date_from), _day(asked.date_to)
    if last is not None and last < today:
        return PAST
    first = max(first, today) if first else None
    mine = set(ctx.managed_locations().values_list("pk", flat=True))
    statuses, others = LeaveRequest.ACTIVE, ""
    if asked.waiting_only:
        # Whether a leave still waits is known only to the managers who decide about it: the app says so instead of
        # "nothing waits" about the people it left out.
        elsewhere = list(profiles.exclude(home_location__in=mine)[:1])
        if who and elsewhere:
            return ELSEWHERE.format(name=who, home=elsewhere[0].home_location.name)
        others = OTHERS_ELSEWHERE if elsewhere else ""
        profiles, statuses = profiles.filter(home_location__in=mine), (Status.PENDING,)
    rows = _between(_rows(ctx, profiles, statuses, today), first, last)
    span = f"{first or today:%d.%m.%Y}–{last:%d.%m.%Y}" if last else f"od {first:%d.%m.%Y}" if first else "od dzisiaj"
    if not rows:
        if who:
            return (NOTHING_WAITS_FOR if asked.waiting_only else NOT_THIS_PERSON).format(name=who, span=span)
        nothing = (NOTHING_WAITS if asked.waiting_only else NOBODY).format(location=location.name, span=span)
        return " ".join(filter(None, [nothing, others]))
    heading = LISTED_WAITING if asked.waiting_only else LISTED
    lines = [heading.format(location=location.name, who=f", {who}" if who else "", span=span)]
    for row in rows[:MAX_LISTED]:
        home = row.employee.home_location
        status = STATUS_WORDS[row.status] if home.pk in mine else f"decyduje kierownik lokalu {home.name}"
        name = names.get(str(row.employee_id)) or row.employee.membership.user.full_name or "Pracownik bez imienia"
        lines.append(f"- {name}: {_days(row)} ({status})")
    if len(rows) > MAX_LISTED:
        lines.append(MORE.format(shown=MAX_LISTED, count=len(rows)))
    if any(row.status == Status.PENDING and row.employee.home_location_id == location.pk for row in rows):
        lines.append(DECIDE_HERE)
    if others:
        lines.append(others)
    return "\n".join(lines)


# ------------------------------------------------------------------------------------------------- the decisions


def _chosen(
    item: llm.LeaveDecision, rows: list[LeaveRequest], numbered: list[str] | None
) -> tuple[list[LeaveRequest], bool]:
    """Which of the person's leaves the manager means, and whether their words named days. Several without a word
    that picks one: the caller asks."""
    first, last = _day(item.date_from), _day(item.date_to)
    if item.number > 0:
        order = numbered if numbered is not None else [str(row.pk) for row in rows]
        picked = order[item.number - 1] if item.number <= len(order) else None
        return [row for row in rows if str(row.pk) == picked], False
    if first or last:
        return _between(rows, first, last), True
    return rows, False


def check(
    ctx: TenantContext,
    location: Location,
    answer: llm.CommandPlan,
    people: dict[str, str],
    today: date,
    numbered: dict[str, Any] | None = None,
) -> Leaves:
    """`people`: label -> id of the location's active people. `numbered`: the requests the app listed in its question
    right before this message (`asked_before`)."""
    result = Leaves()
    names = {pid: label for label, pid in people.items()}
    if answer.leaves_asked:
        result.kept["reply"] = "\n\n".join(
            _listed(ctx, location, asked, people, today) for asked in answer.leaves_asked[:3]
        )
        result.listed = True
    decisions = answer.leave_decisions
    if len(decisions) > MAX_DECISIONS:
        result.refuse(TOO_MANY, private=False)
        return result
    chosen: dict[str, tuple[LeaveRequest, str]] = {}
    for item in decisions:
        expected = EXPECTS[item.decision]
        if item.person.strip() == "*":
            if item.decision == "withdraw":
                result.refuse(WHOSE, private=False)
                continue
            first, last = _day(item.date_from), _day(item.date_to)
            profiles = _profiles(ctx, location).filter(home_location=location)
            found = _between(_rows(ctx, profiles, (expected,), today), first, last)
            if not found:
                result.refuse(NOBODY_WAITS.format(location=location.name))
        else:
            employee = readings.find_person(item.person, people)
            profile = _profiles(ctx, location).filter(pk=employee).first() if employee else None
            if profile is None:
                result.refuse(services._unknown_person(item.person.strip()[:80], people), private=False)
                continue
            name = names[employee]
            if profile.home_location_id != location.pk:
                home = profile.home_location
                also_mine = ctx.managed_locations().filter(pk=home.pk).exists()
                tail = IN_THAT_CHAT.format(home=home.name) if also_mine else ""
                result.refuse(ELSEWHERE.format(name=name, home=home.name) + tail, private=False)
                continue
            found = _for_person(ctx, profile, name, item, numbered, today, result)
        for leave in found:
            if chosen.setdefault(str(leave.pk), (leave, item.decision))[1] != item.decision:
                result.refuse(CONTRADICTION, private=False)
    if len(chosen) > MAX_DECISIONS:
        result.refuse(TOO_MANY, private=False)
    if result.rejected or result.question or not chosen:
        return result
    for leave, decision in chosen.values():
        name = names.get(str(leave.employee_id)) or leave.employee.membership.user.full_name
        result.entries.append(
            {
                "leave_id": str(leave.pk),
                "decision": decision,
                "days": leave.days,
                "name": name,
                "line": LINES[decision].format(name=name, days=_days(leave)),
            }
        )
    notes = [SAVED_NOTE]
    if any(decision != "approve" for _, decision in chosen.values()):
        notes.append(FINAL_NOTE)
    result.kept["notes"] = notes
    _try_out(ctx, location, result)
    return result


def _for_person(
    ctx: TenantContext,
    profile: EmployeeProfile,
    name: str,
    item: llm.LeaveDecision,
    numbered: dict[str, Any] | None,
    today: date,
    result: Leaves,
) -> list[LeaveRequest]:
    """The person's leaves the decision is about; nothing when the app refuses or has to ask."""
    expected = EXPECTS[item.decision]
    rows = _rows(ctx, [profile], (expected,), today)
    if not rows:
        other = Status.APPROVED if expected == Status.PENDING else Status.PENDING
        other = _rows(ctx, [profile], (other,), today)
        if item.decision == "withdraw":
            tail = WAITS_INSTEAD.format(days=_days(other[0]), name=name) if other else ""
            result.refuse(NOT_APPROVED.format(name=name) + tail)
        else:
            tail = APPROVED_ALREADY.format(days="; ".join(_days(row) for row in other)) if other else ""
            if other and item.decision == "reject":
                tail += TO_WITHDRAW.format(name=name)
            result.refuse(NO_REQUEST.format(name=name) + tail)
        return []
    same = numbered and numbered.get("employee_id") == str(profile.pk) and numbered.get("decision") == item.decision
    found, by_days = _chosen(item, rows, numbered["leaves"] if same else None)
    if not found:
        result.refuse(NOT_THOSE_DAYS.format(name=name) if by_days else NO_SUCH_NUMBER)
        return []
    if len(found) > 1 and not item.every:
        listed = " ".join(f"{number}) {_days(row)}." for number, row in enumerate(found, 1))
        several = SEVERAL_APPROVED if item.decision == "withdraw" else SEVERAL_WAIT
        result.question = ASKED
        result.kept["question"] = f"{several.format(name=name)} {HOW_TO_PICK} {listed}"
        result.kept["asked"] = {
            "employee_id": str(profile.pk),
            "decision": item.decision,
            "leaves": [str(row.pk) for row in found],
        }
        return []
    return found


def _try_out(ctx: TenantContext, location: Location, result: Leaves) -> None:
    """Make the decisions in a transaction that is rolled back, so the plan refuses what the buttons of "Urlopy"
    would refuse."""
    with transaction.atomic():
        lock_company(ctx.company.pk)
        for entry in result.entries:
            try:
                _decide(ctx, location, entry)
            except HttpError as exc:
                result.refuse(f"{entry['name']}: {exc.message}")
        transaction.set_rollback(True)  # with the notifications
    if result.rejected:
        result.entries = []


def _decide(ctx: TenantContext, location: Location, entry: dict[str, Any]) -> None:
    """One decision, as long as the leave is still what the plan showed and this manager still decides about it."""
    leave = (
        ctx.qs(LeaveRequest)
        .filter(pk=entry["leave_id"], employee__home_location=location)
        .select_related("employee__home_location")
        .first()
    )
    if leave is None:
        raise HttpError(409, GONE)
    ctx.require_manager_of(leave.employee.home_location)
    if leave.days != entry["days"] or leave.status != EXPECTS[entry["decision"]]:
        raise HttpError(409, CHANGED.format(name=entry["name"]))
    leave_services.decide(leave, ctx.user, approve=entry["decision"] == "approve")


def apply(ctx: TenantContext, location: Location, plan: dict[str, Any]) -> None:
    """Make the accepted decisions (inside the caller's transaction, which holds the company). A leave decided,
    withdrawn or changed by now refuses the whole plan."""
    try:
        for entry in plan.get("leaves") or []:
            _decide(ctx, location, entry)
    except HttpError as exc:
        raise HttpError(409, f"{exc.message} {services.NOTHING_SAVED}") from exc
