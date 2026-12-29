"""An employee's "oddaj moją zmianę w piątek" (docs/plan.md 78): the assistant finds the shift, the person gives it
away with "Oddaj zmianę" under the answer, which is the same endpoint as the button in "Mój grafik"."""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from django.utils import timezone
from ninja.errors import HttpError

from apps.assistant import readings

if TYPE_CHECKING:
    from apps.assistant import llm
    from apps.availability.models import TextRequest

KIND = "give"
MAX_SHIFTS = 3

# Only the button gives a shift away, so the words above it must not say that it is done. In the phone app of an
# earlier version there is no card, only the words: they name the other place too.
READY_ONE = "Ta zmiana jest nadal Twoja. Żeby ją oddać, naciśnij „Oddaj zmianę” pod tą wiadomością albo w „Mój grafik”."
READY_MANY = (
    "Te zmiany są nadal Twoje. Żeby je oddać, naciśnij „Oddaj zmianę” przy każdej z nich pod tą wiadomością albo "
    "w „Mój grafik”."
)

# "Oddałem Twoją zmianę", "oddaję", "powiadomiłem osoby…": nothing of that has happened yet.
_DONE = re.compile(r"\b(?:odda(?:ł\w*|ję|m|no|n[aey]|jemy|my)|powiadomi\w*|zgłosi\w*|dostan\w*|przekaza\w*)\b", re.I)
# "Przygotowałem oddanie zmiany" with no shift to give away below.
_READY = re.compile(r"\bprzygotow|\bnaciśnij|\bniżej\b", re.I)
# What the card and `READY_ONE` say themselves: the model said it all again above them (29.12.2026).
_CARD = re.compile(
    r"„Oddaj zmianę”|\bzosta[jn]\w* (?:nadal )?Twoj|\bnadal (?:jest |są )?Twoj|\bjest (?:jeszcze|nadal|wciąż) Twoj"
    r"|\bprzyjść na ni[ąe]|\bna ni[ąe] przyjść"
    r"|\bSprawdzisz to w\b|\baplikacja\b.*\bpoka[żz]|^[^;]*\bmożesz (?:też )?(?:ją |je )?oddać\b[^;]*„Mój grafik”",
    re.I,
)
# Somebody ill has to hear it whatever else the sentence says.
_CALL = re.compile(r"\bzadzwo", re.I)
CALL = "Skoro nie możesz przyjść, zadzwoń od razu do kierownika."
# "Jestem chora", "nie dam rady przyjść", "coś mi wypadło".
_CANNOT_COME = re.compile(
    r"\bchor(?:y|a|uj\w*)\b|\b(?:za|roz)chorowa|\bl4\b|\bnie dam rady\b|\bnie (?:mogę |zdołam )?przyj[dś]|\bwypadł",
    re.I,
)
# "Zadzwoń do kierownika; możesz też oddać tę zmianę w „Mój grafik”.": the card is right below.
_ALSO = re.compile(r"\s*[;,–-]\s*(?:a |i )?możesz też (?:ją |je )?oddać\b[^.;!?]*", re.I)


def _on(day: date) -> str:
    """ "w pt. 01.01", "we wt. 05.01"."""
    from apps.assistant.services import WEEKDAY_SHORT

    return f"{'we' if day.weekday() == 1 else 'w'} {WEEKDAY_SHORT[day.weekday()]} {day:%d.%m}"


def _published(row: TextRequest):
    """The person's shifts in published schedules."""
    from apps.scheduling.models import Assignment, ScheduleVersion

    return (
        Assignment.objects.for_company(row.company_id)
        .filter(employee_id=row.employee_id, shift__version__status=ScheduleVersion.Status.PUBLISHED)
        .select_related("shift__version", "shift__location", "shift__position")
        .order_by("shift__start_at")
    )


def _hours(shift) -> tuple[str, str]:
    tz = ZoneInfo(shift.location.timezone)
    return f"{shift.start_at.astimezone(tz):%H:%M}", f"{shift.end_at.astimezone(tz):%H:%M}"


def _hours_words(shift) -> str:
    return "–".join(x.removeprefix("0") for x in _hours(shift))


def check(items: list[llm.ShiftToGive], row: TextRequest) -> tuple[list[dict[str, Any]], list[str]]:
    """The shifts to show with "Oddaj zmianę", and sentences about the ones that cannot be given away. With two
    shifts that day and no hour named both are shown: the person presses the one they mean."""
    from apps.assistant.services import _clock
    from apps.marketplace.models import ShiftOffer
    from apps.marketplace.services import ACTIVE

    found: dict[str, dict[str, Any]] = {}
    notes: list[str] = []
    for item in items[:MAX_SHIFTS]:
        day = readings._parse_date(item.date)
        try:
            start = _clock(item.start_time)
        except HttpError:
            start = None  # the day is enough: all its shifts are shown
        if day is None:
            notes.append("Nie wiem, o którą zmianę chodzi. Oddasz ją w „Mój grafik”: „Oddaj” przy zmianie.")
            continue
        rows = list(_published(row).filter(shift__date=day))
        if not rows:
            notes.append(f"Nie widzę Twojej zmiany {_on(day)} w opublikowanym grafiku, więc nie ma czego oddać.")
            continue
        if start is not None:
            named = [a for a in rows if _hours(a.shift)[0] == f"{start:%H:%M}"]
            if not named:
                have = " i ".join(_hours_words(a.shift) for a in rows)
                notes.append(f"Nie masz zmiany od {start.hour}:{start:%M} {_on(day)}. Masz wtedy {have}.")
                continue
            rows = named
        offered = set(
            ShiftOffer.objects.for_company(row.company_id)
            .filter(assignment__in=rows, status__in=ACTIVE)
            .values_list("assignment_id", flat=True)
        )
        for assignment in rows:
            shift = assignment.shift
            what = f"Zmian{{}} {_on(day)} {_hours_words(shift)}"
            if shift.start_at <= timezone.now():
                notes.append(f"{what.format('a')} już się zaczęła, więc nie można jej oddać.")
            elif assignment.pk in offered:
                notes.append(f"{what.format('ę')} już oddajesz. Co się z nią dzieje, zobaczysz w „Mój grafik”.")
            else:
                begins, ends = _hours(shift)
                found[str(assignment.pk)] = {
                    "kind": KIND,
                    "period_id": str(shift.version.period_id),
                    "slot_key": shift.slot_key,
                    "date": day.isoformat(),
                    "start_time": begins,
                    "end_time": ends,
                    "location_name": shift.location.name,
                    "position_name": shift.position.name,
                }
    if len(items) > MAX_SHIFTS:
        notes.append(f"Pokazuję najwyżej {MAX_SHIFTS} zmiany naraz. Pozostałe oddasz w „Mój grafik”.")
    return list(found.values()), list(dict.fromkeys(notes))


def reply(answer: str, proposals: list[dict[str, Any]], notes: list[str]) -> str:
    """The answer with what the person has to do next."""
    return " ".join(filter(None, [words(answer, proposals), ready(proposals), *notes]))


def words(answer: str, proposals: list[dict[str, Any]], notes: Sequence[str] = ()) -> str:
    """The model's answer without claims that a shift was given away already."""
    sentences = [x for x in readings.sentences(answer) if not _DONE.search(x)]
    sentences = [x for x in sentences if _CALL.search(x) or not (_CARD if proposals else _READY).search(x)]
    said = " ".join(sentences)
    return _ALSO.sub("", said) if proposals else said


def with_a_call(answer: str, text: str) -> str:
    """The advice to call the manager for whoever wrote (`text`) that they cannot come, when the model left it out."""
    if _CANNOT_COME.search(text) and not _CALL.search(answer):
        return " ".join(filter(None, [answer, CALL]))
    return answer


def ready(proposals: list[dict[str, Any]]) -> str:
    return "" if not proposals else READY_ONE if len(proposals) == 1 else READY_MANY


def proposals_now(row: TextRequest) -> list[dict[str, Any]]:
    """The shifts of this message as they are now: `status` None = "Oddaj zmianę" can still be pressed."""
    from apps.marketplace.models import ShiftOffer
    from apps.marketplace.services import ACTIVE

    result = []
    for item in row.cards or []:
        if item.get("kind", KIND) != KIND:
            continue
        slot = {"slot_key": item.get("slot_key"), "version__period_id": item.get("period_id")}
        mine = _published(row).filter(**{f"shift__{name}": value for name, value in slot.items()}).first()
        offer = (
            ShiftOffer.objects.for_company(row.company_id)
            .filter(offered_by_id=row.employee_id, **{f"assignment__shift__{k}": v for k, v in slot.items()})
            .order_by("-created_at")
            .first()
        )
        now = dict(item)
        if mine is None:
            status = "given" if offer is not None and offer.status == ShiftOffer.Status.APPROVED else "gone"
        else:
            now["start_time"], now["end_time"] = _hours(mine.shift)
            if mine.shift.start_at <= timezone.now():
                status = "started"
            elif offer is not None and offer.assignment_id == mine.pk and offer.status in ACTIVE:
                status = offer.status
            else:
                status = None
        at_once = mine is not None and mine.shift.location.handover_without_approval
        result.append({**now, "assignment_id": mine and mine.pk, "status": status, "at_once": at_once})
    return result
