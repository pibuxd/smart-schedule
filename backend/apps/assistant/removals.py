"""Deleting and restoring from the chat (docs/plan.md 102).

The assistant deletes only what the list "Usunięte" can bring back for 24 hours, always through the function the
screen calls (`via="assistant"`), and each deletion is an entry with a button of its own that says what goes with it.
Restoring is the same `deletions.services.restore` as "Przywróć" on that list, so the rights are checked again.

The part of the assistant that prepares these reads only the manager's own words (`llm.PeoplePlan`): what to delete
must be named in them, and a message that does not speak of deleting never deletes anything, whatever the model says.
What is deleted the app finds itself, and of "Usunięte" that part sees nothing at all.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from django.utils import timezone
from ninja.errors import HttpError

from apps.assistant import llm, rates, readings, written
from apps.deletions import effects, location_setup, people, periods, schedules
from apps.deletions import rates as deleted_rates
from apps.deletions import services as deleted
from apps.deletions.kinds import KINDS
from apps.deletions.models import Deletion
from apps.deletions.words import plural, span
from apps.rules.models import RuleSetting
from apps.scheduling import editing
from apps.scheduling import periods as period_rules
from apps.scheduling.models import SchedulePeriod, ScheduleVersion
from apps.staffing import deleting, removal
from apps.staffing.models import EmployeeProfile, Position, ShiftType
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Invitation, InvitationStatus, Location, Membership, Role
from apps.tenancy.people_list import _match

logger = logging.getLogger(__name__)

# One message deletes a few things at most; more is a mistake or an attack, and goes into another message.
MAX_REMOVALS = 5
DELETE_BUTTON = "Usuń (cofniesz przez 24 godziny)"
RESTORE_BUTTON = "Przywróć"
DELETED = "Usunięte. Przez 24 godziny możesz to przywrócić: napisz tutaj „cofnij to” albo na stronie, w „Usunięte”."
RESTORED = "Przywrócone."

ONLY_MANAGER = "Usuwa i przywraca tylko kierownik tego lokalu."
TOO_MANY = "Naraz usuwam najwyżej {limit} rzeczy. Resztę napisz w następnej wiadomości."
CAN_UNDO = "Każde usunięcie cofniesz przez 24 godziny: tutaj („cofnij to”) albo na stronie, w „Usunięte”."
GONE = "Tego już nie ma albo zmieniło się od czasu tej propozycji."
AGAIN = "Napisz polecenie jeszcze raz."

WHICH_POSITION = "Które stanowisko usunąć? Stanowiska w tym lokalu: {names}."
WHICH_SHIFT = "Który rodzaj zmiany usunąć? Zmiany w ustawieniach tego lokalu: {names}."
WHO = "Kogo usunąć z lokalu? Napisz imię i nazwisko."
WHICH_MONTH = "Na który miesiąc? Napisz miesiąc grafiku, który mam usunąć."
# The manager answers it with a day ("6 stycznia"), so it is a question: a refusal would not wait for the answer.
WHICH_PERIOD = (
    "Który okres grafiku? Na {month} są w tym lokalu {count}: {spans}. Napisz dzień, który jest tylko w jednym z nich."
)
_QUESTIONS = (WHICH_POSITION, WHICH_SHIFT, WHO, WHICH_MONTH, WHICH_PERIOD)

NO_POSITION = "Nie ma stanowiska „{name}” w tym lokalu."
NO_SHIFT = "Nie ma rodzaju zmiany „{name}” w ustawieniach tego lokalu."
SHIFT_IN_A_RULE = "Najpierw zmień lub wyłącz zasadę lokalu, która używa tej zmiany."
NO_PERSON = "Nie znam osoby „{name}” w tym lokalu albo pasuje do niej kilka osób."
YOURSELF = "Siebie z lokalu tutaj nie usuniesz. Zrób to w „Pracownicy”."
NO_PERIOD = "W tym lokalu nie ma okresu grafiku na {month}."
NO_SCHEDULE = "Okres {span} nie ma jeszcze żadnego grafiku."
NO_DRAFT = (
    "W okresie {span} nie ma szkicu, jest tylko opublikowany grafik. Żeby go usunąć, napisz „usuń opublikowany "
    "grafik”: zniknie wtedy pracownikom."
)
NOT_PUBLISHED = "Grafik na {span} nie jest opublikowany."
DRAFT_INSTEAD = " Jest szkic: żeby go usunąć, napisz „usuń szkic”."
DRAFT_ABOVE = "Nad opublikowanym grafikiem na {span} jest szkic poprawek. Najpierw usuń albo opublikuj ten szkic."

NOTHING_DELETED = "W „Usunięte” tego lokalu nie ma teraz nic, co da się przywrócić."
NOTHING_OF_YOURS = (
    "W ostatnich 24 godzinach nic tu nie usunięto z Twojego konta. To, co usunęli inni, przywrócisz po nazwie albo "
    "w „Usunięte”."
)
NOT_THERE = "W „Usunięte” tego lokalu nie ma: {what}. Po 24 godzinach usuniętych rzeczy nie da się już przywrócić."
SEVERAL = "W „Usunięte” pasuje kilka rzeczy: {rows}. Napisz dokładniej, którą przywrócić, albo zrób to w „Usunięte”."
RESTORE_NOTE = "Wróci to, co zniknęło razem z usuniętą rzeczą. Gdy coś nowszego zajęło jej miejsce, powiem o tym."
RESTORE_LINE = "Przywrócę z „Usunięte”: {title}. Usunięto {when}."
# The sentences that carry titles from "Usunięte": a rate's title has its amount.
_WITH_TITLES = tuple(text.split("{")[0] for text in (SEVERAL, RESTORE_LINE))

# The manager's own message speaks of deleting, or of bringing something back.
_DELETES = re.compile(r"usu[nń]|usuw|skasuj|kasuj|wyrzu[ćc]|wywal|wycofaj|zlikwiduj|pozb[ąa]d[źz]", re.I)
_RESTORES = re.compile(r"przywr[oó]|cofn|odzyska|wr[oó][ćc]", re.I)
_ABOUT_DRAFT = re.compile(r"\bszkic", re.I)
_ABOUT_PUBLISHED = re.compile(r"opublikowan", re.I)
_ABOUT_EVERY = re.compile(r"\b(?:wszystk\w*|ob(?:a|ydwa)|cał\w*|cal\w*)\s+(?:\w+\s+)?grafik", re.I)

# "Usuń wszystkie grafiki na styczeń" with a draft of corrections: one of them goes, and the other has to wait.
PUBLISHED_LATER = " Żeby usunąć także jego, po usunięciu szkicu napisz „usuń opublikowany grafik”."

WHAT_WORDS = {
    "position": "stanowisko",
    "shift_type": "rodzaj zmiany",
    "person": "osoba",
    "schedule": "grafik",
    "period": "okres grafiku",
    "rate": "stawka",
    "supplement": "dodatek",
}
KINDS_OF = {
    "position": (location_setup.POSITION,),
    "shift_type": (location_setup.SHIFT_TYPE,),
    "person": (people.PERSON, people.MANAGER),
    "schedule": (schedules.KIND,),
    "period": (periods.KIND,),
    "rate": (deleted_rates.POSITION_RATE, deleted_rates.PERSONAL_RATE),
    "supplement": (deleted_rates.SUPPLEMENT,),
}
_NAMED_KINDS = {kind for kinds in KINDS_OF.values() for kind in kinds}


@dataclass
class Changes:
    """The plan's deletions and restorations, each an entry with a button of its own, and the app's words."""

    removals: list[dict[str, Any]] = field(default_factory=list)
    restores: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    question: str = ""
    rejected: bool = False

    def refuse(self, text: str) -> None:
        if text not in self.reasons:
            self.reasons.append(text)
        self.rejected = True


def for_the_model(text: str) -> str:
    """A sentence of this module about "Usunięte" as a later message sends it to the model: what was deleted and when,
    without the amount of a deleted rate. The manager sees it whole."""
    from apps.assistant.tools import _TITLE_AMOUNT

    return _TITLE_AMOUNT.sub("", text) if text.startswith(_WITH_TITLES) else text


def is_ours(question: str | None) -> bool:
    """The question is one this module asks, so the next message answers it ("na luty")."""
    return bool(question) and question.startswith(tuple(q.split("{")[0] for q in _QUESTIONS))


def _answers(question: str | None, said: list[str], about: re.Pattern) -> bool:
    """The message answers a question that followed the manager's own words about deleting (or restoring). The model
    asks "Które stanowisko usunąć? Na liście są…" in words of its own, and the answer "Kasjer" was then thrown away as
    a message that does not speak of deleting (try-out of 1.01.2027). Whoever worded the question, what the manager
    wanted stands in their message before it and what they mean in this one: both are their own words."""
    return bool(question) and len(said) > 1 and bool(about.search(said[1]))


def context_lines(location: Location) -> list[str]:
    """What the part that prepares deletions needs besides positions and people: the names of the kinds of shift."""
    return [f"Rodzaje zmian: {', '.join(_shift_types(location)) or 'brak'}."]


def _shift_types(location: Location) -> dict[str, ShiftType]:
    rows = ShiftType.objects.for_company(location.company_id).filter(location=location)
    return {row.name: row for row in rows.order_by("name")}


def _count(count: int, one: str, few: str, many: str) -> str:
    return f"{count} {plural(count, one, few, many)}"


def _offers(count: int, whose: str = "") -> str:
    """Given-away shifts that stop waiting for a volunteer or a decision."""
    if not count:
        return ""
    verb = plural(count, "Przestanie", "Przestaną", "Przestanie")
    offers = plural(count, "oddawana zmiana", "oddawane zmiany", "oddawanych zmian")
    return f" {verb} też czekać {count} {offers}{whose}."


# ---------------------------------------------------------------------------------------------------- what goes


def _month(value: str) -> tuple[date, date] | None:
    """ "2027-02" is the month, "2027-02-14" the day, "2027-02-08..2027-02-14" those days."""
    value = (value or "").strip()
    if ".." in value:
        ends = [readings._parse_date(end.strip()) for end in value.split("..")]
        return (min(ends), max(ends)) if len(ends) == 2 and None not in ends else None
    if re.fullmatch(r"\d{4}-\d{2}", value):
        first = readings._parse_date(f"{value}-01")
        if first is None:
            return None
        following = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
        return first, following - timedelta(days=1)
    day = readings._parse_date(value)
    return (day, day) if day else None


def _month_words(days: tuple[date, date]) -> str:
    from apps.assistant.tools import MONTH_NAMES

    first, last = days
    if first == last:
        return f"{first.day}.{first:%m.%Y}"
    whole = (
        first.day == 1 and (last + timedelta(days=1)).day == 1 and (first.year, first.month) == (last.year, last.month)
    )
    return f"{MONTH_NAMES[first.month - 1]} {first.year}" if whole else span(first, last)


# A day with its month, "6 stycznia" or "6.01"; a number alone is a day only in an answer ("6", "szóstego" is not read).
_DAY = re.compile(r"(?<![\d:.,-])(\d{1,2})(?:\.(\d{1,2})(?![\d:])|\s+([^\W\d]{3,}))")
_NUMBER = re.compile(r"(?<![\d:.,])(\d{1,2})(?![\d:])")


def _days_written(text: str, answering: bool) -> tuple[set[tuple[int, int]], set[tuple[int, int | None]]]:
    """What the manager's own words say about days: ranges as (first day, last day), and single days as (day, month),
    without the month in an answer that is only a number."""
    from apps.assistant.tools import MONTH_WORD

    ranges = {(int(first), int(last)) for first, last in readings._RANGE.findall(text)}
    days: set[tuple[int, int | None]] = set()
    for day, number, word in _DAY.findall(text):
        named = MONTH_WORD.match(word) if word else None
        month = int(number) if number else int(named.lastgroup[1:]) if named else None
        if month:
            days.add((int(day), month))
    if answering and not days and not ranges:
        days = {(int(day), None) for day in _NUMBER.findall(text)}
    return ranges, days


def _the_one[T](items: list[T], ends: Callable[[T], tuple[date, date]], days: tuple[date, date], text: str, answering):
    """Of several periods of the days the model gave, those the manager's words point at: a location that plans week
    by week has a few in a month, and the model named only the month (1.01.2027: "Usuń szkic grafiku na 4–10
    stycznia"). All of them when the words do not settle it."""
    if len(items) < 2:
        return items
    exact = [item for item in items if ends(item) == days]
    if exact:
        return exact
    ranges, single = _days_written(text, answering)
    whole = [item for item in items if (ends(item)[0].day, ends(item)[1].day) in ranges]
    if whole:
        return whole

    def holds(item: T) -> bool:
        first, last = ends(item)
        inside = (first + timedelta(days=n) for n in range((last - first).days + 1))
        return any((day.day, month) in single for day in inside for month in (day.month, None))

    return [item for item in items if holds(item)] or items


def _period(
    location: Location, row, screen: SchedulePeriod | None, out: Changes, ask, text: str, answering: bool
) -> SchedulePeriod | None:
    """The period of this location the manager means: the month or the days they named, else the one on their
    screen."""
    days = _month(row.month)
    if days is None:
        if screen is not None and screen.location_id == location.pk:
            return screen
        ask(WHICH_MONTH)
        return None
    rows = list(
        SchedulePeriod.objects.for_company(location.company_id)
        .filter(location=location, start__lte=days[1], end__gte=days[0])
        .order_by("start")
    )
    if not rows:
        out.refuse(NO_PERIOD.format(month=_month_words(days)))
        return None
    rows = _the_one(rows, lambda one: (one.start, one.end), days, text, answering)
    if len(rows) > 1:
        count = _count(len(rows), "okres", "okresy", "okresów")
        spans = "; ".join(span(one.start, one.end) for one in rows)
        ask(WHICH_PERIOD.format(month=_month_words(days), count=count, spans=spans))
        return None
    return rows[0]


def _of_schedule(period: SchedulePeriod, row, text: str, out: Changes, above: dict[str, str]) -> dict[str, Any] | None:
    """The draft or the published schedule of the period, with what its deletion takes. `above` gets the refusal of a
    published schedule under a draft: it counts only when this message does not delete that draft."""
    company, days = period.company_id, span(period.start, period.end)
    newest = editing.latest_version(period)
    if newest is None:
        out.refuse(NO_SCHEDULE.format(span=days))
        return None
    drafted = newest.status == ScheduleVersion.Status.DRAFT
    out_now = period.status == SchedulePeriod.Status.PUBLISHED
    # "Usuń szkic" never takes the schedule people see, whatever the model made of it.
    only_draft = bool(_ABOUT_DRAFT.search(text)) and not _ABOUT_PUBLISHED.search(text)
    if row.what == "draft" or only_draft:
        if not drafted:
            out.refuse(NO_DRAFT.format(span=days))
            return None
        version, what = newest, "draft"
    else:
        version = (
            ScheduleVersion.objects.for_company(company)
            .filter(period=period, status=ScheduleVersion.Status.PUBLISHED)
            .first()
        )
        if version is None or not out_now:
            out.refuse(NOT_PUBLISHED.format(span=days) + (DRAFT_INSTEAD if drafted else ""))
            return None
        if newest.pk != version.pk:
            if not _ABOUT_EVERY.search(text) or _ABOUT_PUBLISHED.search(text):
                above[str(period.pk)] = DRAFT_ABOVE.format(span=days)
                return None
            version, what = newest, "draft"  # "usuń wszystkie grafiki": the draft goes first
        else:
            what = "published"
    found = effects.of_version(version)
    if found.refusal:
        out.refuse(found.refusal)
        return None
    shifts = _count(found.shifts, "zmiana", "zmiany", "zmian")
    staffed = f", w tym {found.shifts_with_people} z osobami" if found.shifts_with_people else ""
    if what == "draft":
        line = f"Usunę szkic grafiku na {days} (wersja {version.number}): {shifts}{staffed}."
        others = ScheduleVersion.objects.for_company(company).filter(period=period).exclude(pk=version.pk).exists()
        if out_now:
            line += " Opublikowany grafik zostaje bez zmian." + ("" if only_draft else PUBLISHED_LATER)
        elif others:
            line += " Szkicem zostanie wcześniejsza wersja."
        else:
            line += " Pracownicy znowu będą mogli zmieniać dyspozycje na te dni."
    else:
        gone = plural(found.shifts, "zniknie", "znikną", "zniknie")
        line = f"Usunę opublikowany grafik na {days}: pracownikom {gone} {shifts}{staffed}."
        if found.people_told:
            told = plural(found.people_told, "osoba dostanie", "osoby dostaną", "osób dostanie")
            line += f" {found.people_told} {told} powiadomienie."
        if stay := found.shifts_that_stay:
            verb = plural(stay, "Zostaje", "Zostają", "Zostaje")
            started = plural(
                stay,
                "zmiana, która już się zaczęła: liczy się do godzin",
                "zmiany, które już się zaczęły: liczą się do godzin",
                "zmian, które już się zaczęły: liczą się do godzin",
            )
            line += f" {verb} {stay} {started}."
    line += _offers(found.open_offers)
    return {
        "what": what,
        "line": line,
        "version_id": str(version.pk),
        "period_id": str(period.pk),
        "version_number": version.number,  # `number` is the entry's own, in its plan
    }


def _of_period(period: SchedulePeriod, out: Changes) -> dict[str, Any] | None:
    found = effects.of_period(period)
    if found.refusal:
        out.refuse(found.refusal)
        return None
    line = f"Usunę okres grafiku {span(period.start, period.end)}"
    parts = []
    if found.versions:
        parts.append(_count(found.versions, "wersją grafiku", "wersjami grafiku", "wersjami grafiku"))
    if found.requests:
        parts.append(_count(found.requests, "prośbą pracowników", "prośbami pracowników", "prośbami pracowników"))
    line += f" razem z {' i '.join(parts)}." if parts else "."
    line += " Znikną też ustalenia tego okresu i to, że poproszono o dyspozycje."
    return {"what": "period", "line": line, "period_id": str(period.pk), "start": period.start.isoformat()}


def _of_position(location: Location, row, said: list[str], out: Changes, ask) -> dict[str, Any] | None:
    positions = rates._positions(location)
    position: Position | None = _match(row.name, positions) if row.name.strip() else None
    if position is None or not written.names_thing(position.name, said):
        if position is None and row.name.strip() and written.has_name(row.name.strip(), said):
            out.refuse(NO_POSITION.format(name=row.name.strip()[:60]))
        else:
            ask(WHICH_POSITION.format(names=", ".join(positions) or "brak"))
        return None
    found = effects.of_position(position)
    if found.refusal:
        out.refuse(found.refusal)
        return None
    line = f"Usunę stanowisko „{position.name}” razem z jego obsadą zmian."
    if found.people:
        have = plural(found.people, "osoba: straci je", "osoby: stracą je", "osób: stracą je")
        line += f" Ma je {found.people} {have}."
    if found.shifts:
        line += " Grafiki, które już są, dalej pokażą jego nazwę."
    return {"what": "position", "line": line, "position_id": str(position.pk), "was": position.name}


def _of_shift_type(location: Location, row, said: list[str], out: Changes, ask) -> dict[str, Any] | None:
    kinds = _shift_types(location)
    kind: ShiftType | None = _match(row.name, kinds) if row.name.strip() else None
    if kind is None or not written.names_thing(kind.name, said):
        if kind is None and row.name.strip() and written.has_name(row.name.strip(), said):
            out.refuse(NO_SHIFT.format(name=row.name.strip()[:60]))
        else:
            ask(WHICH_SHIFT.format(names=", ".join(kinds) or "brak"))
        return None
    used = RuleSetting.objects.for_company(location.company_id).filter(
        location=location, enabled=True, params__shift_type=str(kind.pk)
    )
    if used.exists():
        out.refuse(SHIFT_IN_A_RULE)
        return None
    hours = f" ({kind.start_time:%H:%M}–{kind.end_time:%H:%M})" if kind.start_time and kind.end_time else ""
    line = (
        f"Usunę rodzaj zmiany „{kind.name}”{hours} razem z jej obsadą. Nowe grafiki nie będą jej miały, a te, które "
        "już są, zachowają swoje zmiany."
    )
    return {"what": "shift_type", "line": line, "shift_type_id": str(kind.pk), "was": kind.name}


def _of_person(ctx: TenantContext, location: Location, row, said: list[str], out: Changes, ask) -> dict | None:
    everyone = rates._people(location)
    label = readings.find_person(row.name, {name: name for name in everyone}) if row.name.strip() else None
    if label is None:
        if row.name.strip() and written.has_name(row.name.strip(), said):
            out.refuse(NO_PERSON.format(name=row.name.strip()[:80]))
        else:
            ask(WHO)
        return None
    if not written.names_person(label, said):
        ask(WHO)
        return None
    profile = everyone[label]
    if profile.membership.user_id == ctx.user.pk:
        out.refuse(YOURSELF)
        return None
    remover = Membership.objects.for_company(location.company_id).filter(user=ctx.user).first()
    # As `removal.remove_from_location` reads it: an invitation to this location that the person has not answered.
    invited = (
        Invitation.objects.for_company(location.company_id)
        .filter(
            location=location,
            phone_e164=profile.membership.user.shown_phone,
            role=Role.EMPLOYEE,
            status=InvitationStatus.PENDING,
        )
        .exists()
    )
    if remover is None or not removal.may_remove(remover, profile.membership, location, waiting=invited):
        out.refuse(removal.ONLY_THE_OWNER)
        return None
    found = effects.of_person(profile, location)
    line = f"Usunę z lokalu {location.name}: {label}."
    if invited:
        line += " Zaproszenie tej osoby do tego lokalu przestanie działać."
    if not found.people:
        line += " W pozostałych lokalach ta osoba zostaje."
    elif not profile.membership.is_manager:
        line += " To jedyny lokal tej osoby, więc straci dostęp do firmy."
    if found.shifts:
        line += f" Zmiany tej osoby, które się jeszcze nie zaczęły, zostaną bez obsady: {found.shifts}."
    line += _offers(found.open_offers, " tej osoby")
    line += " Dawne zmiany i godziny zostają."
    return {"what": "person", "line": line, "employee_id": str(profile.pk), "name": label}


# ---------------------------------------------------------------------------------------------------- what comes back


def _waiting(ctx: TenantContext, location: Location) -> list[Deletion]:
    """What this manager may restore here now, the newest first: the things of the chat's location, and for the owner
    those of the whole company."""
    now = timezone.now()
    rows = deleted.visible(ctx).filter(restored_at__isnull=True, expires_at__gt=now, payload__isnull=False)
    return [row for row in rows if row.location_id in (location.pk, None) and deleted.may_restore(ctx, row)]


def _is_named(row: Deletion, wanted, said: list[str]) -> bool:
    """The manager's words name this deleted thing: its name, its person or its month."""
    facts = row.facts or {}
    if row.kind in (schedules.KIND, periods.KIND):
        days = _month(wanted.month)
        start, end = readings._parse_date(str(facts.get("start"))), readings._parse_date(str(facts.get("end")))
        return bool(days and start and end and start <= days[1] and end >= days[0])
    if row.kind in (people.PERSON, people.MANAGER, deleted_rates.PERSONAL_RATE):
        name = people._name(row) if row.kind != deleted_rates.PERSONAL_RATE else ""
        if row.kind == deleted_rates.PERSONAL_RATE and row.employee_id:
            name = row.employee.membership.user.full_name
        return bool(name) and written.names_person(name, said)
    name = facts.get("name") or facts.get("position_name") or ""
    return bool(name) and written.names_thing(str(name), said)


def _days_of(row: Deletion) -> tuple[date, date]:
    """The days of a deleted schedule or period; `_is_named` has read them already."""
    return date.fromisoformat(str(row.facts["start"])), date.fromisoformat(str(row.facts["end"]))


def _when(row: Deletion) -> str:
    at = timezone.localtime(row.deleted_at)
    return f"{at.day}.{at:%m} o {at:%H:%M}"


def _to_restore(ctx: TenantContext, location: Location, wanted, said: list[str], out: Changes) -> Deletion | None:
    waiting = _waiting(ctx, location)
    if not waiting:
        out.refuse(NOTHING_DELETED)
        return None
    if wanted.what == "last":
        mine = [row for row in waiting if row.deleted_by_id == ctx.user.pk]
        if not mine:
            out.refuse(NOTHING_OF_YOURS)
        return mine[0] if mine else None
    kinds = KINDS_OF.get(wanted.what)
    of_kind = [row for row in waiting if (row.kind in kinds if kinds else row.kind not in _NAMED_KINDS)]
    named = [row for row in of_kind if _is_named(row, wanted, said)]
    # The other kinds (a closed day, a spare set) have no name to look for: the list is short, so the app shows it.
    said_which = bool(kinds) and bool(wanted.name.strip() or wanted.month.strip())
    found = named if (named or said_which) else of_kind
    days = _month(wanted.month)
    if days and wanted.what in ("schedule", "period"):
        found = _the_one(found, _days_of, days, said[0] if said else "", len(said) > 1)
    if not found:
        what = wanted.name.strip()[:60] or WHAT_WORDS.get(wanted.what, "ta rzecz")
        out.refuse(NOT_THERE.format(what=what))
        return None
    if len(found) > 1:
        listed = "; ".join(f"{KINDS[row.kind].title(row)} (usunięte {_when(row)})" for row in found[:5])
        out.refuse(SEVERAL.format(rows=listed))
        return None
    return found[0]


# ---------------------------------------------------------------------------------------------------- the plan


def check(
    ctx: TenantContext | None,
    location: Location,
    answer: llm.PeoplePlan | None,
    said: list[str],
    screen: SchedulePeriod | None = None,
    answering: str = "",
) -> Changes:
    """The deletions and restorations the plan proposes, each to confirm on its own. `said`: the manager's own
    messages, this one first; what they do not name is asked about, never taken from the model. `screen`: the period
    the manager is looking at. `answering`: what the manager was asked right before this message, "" when nothing;
    an answer to a question about a deletion needs no "usuń" of its own (`is_ours`, `_answers`)."""
    from apps.assistant.actions import sensitive_entry

    out = Changes()
    text = said[0] if said else ""
    ours, answers_back = is_ours(answering), _answers(answering, said, _RESTORES)
    answers = ours or _answers(answering, said, _DELETES)
    # A message that does not speak of deleting deletes nothing: the row came from somewhere else.
    removals = list(answer.removals) if answer and (answers or _DELETES.search(text)) else []
    restores = list(answer.restores) if answer and (answers_back or _RESTORES.search(text)) else []
    if answer and (len(removals), len(restores)) != (len(answer.removals), len(answer.restores)):
        logger.warning("a deletion or a restoration that the manager's message did not ask for was left out")
    if not removals and not restores:
        return out
    if ctx is None or not ctx.managed_locations().filter(pk=location.pk).exists():
        out.refuse(ONLY_MANAGER)
        return out

    def ask(question: str) -> None:
        out.question = out.question or question

    # What to delete must stand in this very message. An answer to the app's question leans on the earlier ones, an
    # answer to a question in the model's words only on the message that was asked about.
    named = said if ours else said[:2] if answers else said[:1]
    # "Usuń szkic grafiku", and then only "6 stycznia": the draft is still the one they told to delete.
    which = next((one for one in named if _ABOUT_DRAFT.search(one) or _ABOUT_PUBLISHED.search(one)), text)
    seen: set[tuple[str, str]] = set()
    above: dict[str, str] = {}
    for row in removals:
        if len(out.removals) == MAX_REMOVALS:
            out.notes.append(TOO_MANY.format(limit=MAX_REMOVALS))
            break
        if row.what == "position":
            entry = _of_position(location, row, named, out, ask)
        elif row.what == "shift_type":
            entry = _of_shift_type(location, row, named, out, ask)
        elif row.what == "person":
            entry = _of_person(ctx, location, row, named, out, ask)
        else:
            period = _period(location, row, screen, out, ask, text, answers)
            if period is None:
                continue
            entry = _of_period(period, out) if row.what == "period" else _of_schedule(period, row, which, out, above)
        if entry is None:
            continue
        key = (entry["what"], next(value for name, value in entry.items() if name.endswith("_id")))
        if key in seen:
            continue
        seen.add(key)
        out.removals.append(sensitive_entry(entry.pop("line"), button=DELETE_BUTTON, **entry))
    drafts = {entry["period_id"] for entry in out.removals if entry["what"] == "draft"}
    for period_id, refusal in above.items():
        if period_id not in drafts:  # else the draft's own line says what to write next
            out.refuse(refusal)
    back: set[str] = set()
    for wanted in restores:
        if len(out.restores) == MAX_REMOVALS:
            break
        row = _to_restore(ctx, location, wanted, said[:2] if answers_back else said[:1], out)
        if row is None or str(row.pk) in back:
            continue
        back.add(str(row.pk))
        line = RESTORE_LINE.format(title=KINDS[row.kind].title(row), when=_when(row))
        out.restores.append(sensitive_entry(line, button=RESTORE_BUTTON, deletion_id=str(row.pk)))
    if out.question or out.rejected:
        out.removals, out.restores = [], []
    if out.removals:
        out.notes.append(CAN_UNDO)
    if out.restores:
        out.notes.append(RESTORE_NOTE)
    return out


# ---------------------------------------------------------------------------------------------------- saving


def _carry_out(ctx: TenantContext, location: Location, entry: dict[str, Any]) -> Deletion:
    """One confirmed deletion, by the function its screen calls."""
    what = entry["what"]
    if what == "position":
        position = ctx.qs(Position).filter(pk=entry["position_id"], location=location, removed_at__isnull=True).first()
        if position is None or position.name != entry["was"]:
            raise HttpError(409, GONE)
        return deleting.delete_position(position, ctx.user, via=Deletion.Via.ASSISTANT)
    if what == "shift_type":
        kind = ctx.qs(ShiftType).filter(pk=entry["shift_type_id"], location=location).first()
        if kind is None or kind.name != entry["was"]:
            raise HttpError(409, GONE)
        return deleting.delete_shift_type(kind, ctx.user, via=Deletion.Via.ASSISTANT)
    if what == "person":
        profile = ctx.qs(EmployeeProfile).filter(pk=entry["employee_id"], removed_at__isnull=True).first()
        if profile is None:
            raise HttpError(409, GONE)
        done = removal.remove_from_location(profile, location, ctx.user, via=Deletion.Via.ASSISTANT)
        if done is None:  # only a removal by the person themselves leaves no entry
            raise HttpError(409, GONE)
        return done
    period = ctx.qs(SchedulePeriod).filter(pk=entry["period_id"], location=location).first()
    if period is None:
        raise HttpError(409, GONE)
    if what == "period":
        return period_rules.delete_period(period, ctx.user, via=Deletion.Via.ASSISTANT)
    version = ctx.qs(ScheduleVersion).filter(pk=entry["version_id"], period=period).first()
    if version is None or version.number != entry["version_number"]:
        raise HttpError(409, GONE)
    return editing.delete_version(version, ctx.user, published=what == "published", via=Deletion.Via.ASSISTANT)


def apply(ctx: TenantContext, location: Location, entry: dict[str, Any]) -> None:
    """Delete what the manager confirmed, as the screen would; 409 when it is no longer what they saw. The entry
    keeps the id of its row in "Usunięte"."""
    ctx.require_manager_of(location)
    ctx.require_writable()
    try:
        done = _carry_out(ctx, location, entry)
    except HttpError as exc:
        if exc.status_code in (404, 409):
            message = GONE if exc.status_code == 404 else exc.message
            raise HttpError(409, f"{message} {AGAIN}") from exc
        raise
    entry["deletion_id"] = str(done.pk)


def lock_first(ctx: TenantContext, entry: dict[str, Any] | None) -> None:
    """Restoring takes the row of "Usunięte" before any other lock (CLAUDE.md), so the chat takes it before the locks
    of a plan that is being saved. Inside the caller's transaction."""
    if entry and entry.get("deletion_id") and not entry.get("what"):
        list(Deletion.objects.for_company(ctx.company).select_for_update().filter(pk=entry["deletion_id"]))


def restore(ctx: TenantContext, entry: dict[str, Any], notes: list[str]) -> None:
    """Put back what the manager confirmed, like "Przywróć" in "Usunięte": the rights are checked again there. What
    did not come back goes to `notes`."""
    ctx.require_manager()
    ctx.require_writable()
    try:
        _, left = deleted.restore(ctx, entry["deletion_id"])
    except HttpError as exc:
        if exc.status_code == 404:
            raise HttpError(409, f"{GONE} {AGAIN}") from exc
        raise
    notes.extend(left)
