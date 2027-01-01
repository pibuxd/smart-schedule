"""The first schedule of a period from the manager's chat ("ułóż grafik na luty", docs/plan.md 80).

`target` picks the period, `check` (worker) says what the sheet of the button "Ułóż grafik" says before it: who has not
sent their availability, where experienced people are missing, and that the period's days close for employees. The
arranging itself is queued by `services._apply_arrange` when the manager accepts the plan.
"""

from __future__ import annotations

from typing import Any

from django.utils import timezone

from apps.assistant import calendars, reminders, services
from apps.scheduling import asking
from apps.scheduling.models import SchedulePeriod
from apps.staffing.setup import missing_steps
from apps.staffing.shortage import experienced_shortage
from apps.tenancy.models import Location

LINE = "Po zatwierdzeniu ułożę pierwszy grafik na okres {label}."
LOCKS_NOTE = (
    "Dostaniesz szkic do sprawdzenia, a pracownicy zobaczą grafik dopiero, gdy go opublikujesz. Od ułożenia nie "
    "zmienią już sami dyspozycji na te dni."
)
NOT_ASKED = "O dyspozycje na ten okres jeszcze nie było prośby."
EARLY = "Termin dyspozycji ({deadline:%d.%m}) jeszcze nie minął, a nie wysłali ich: {names}."
LATE = "Dyspozycji nie wysłali: {names}."
COUNT_AS_FREE = "Dni, których nie zaznaczyli, policzę jako „mogę”."
SHORT = "Za mało doświadczonych osób, więc te miejsca zostaną wolne: {places}."
NOT_READY = "Nie ułożę jeszcze grafiku, bo brakuje: {missing}. Uzupełnisz to w zakładkach lokalu."
STEP_WORDS = {
    "positions": "stanowisk",
    "shift_types": "zmian",
    "staffing": "obsady zmian",
    "employees": "pracowników",
}
OTHER_PERIOD = "Grafik na okres {label} jest już ułożony. Od nowa ułożysz go przyciskiem w zakładce „Grafik”."
TWO_PERIODS = (
    "Grafik na okres {label} ułożę osobno: ustalenia z tego polecenia dotyczą innego okresu. Wyślij je i prośbę "
    "o ułożenie w dwóch wiadomościach."
)
MAX_SHORT = 3


def target(
    location: Location, period: SchedulePeriod | None, text: str, screen: SchedulePeriod | None
) -> SchedulePeriod | None:
    """The period the manager wants arranged: the one whose month they name, then the one on their screen, then the
    period of the agreements, then the nearest without a schedule. Only periods without one count next to the
    agreements' own, unless their month is named (the caller refuses those). None: no such period."""
    ahead = list(
        SchedulePeriod.objects.for_company(location.company_id)
        .filter(location=location, end__gte=timezone.localdate())
        .exclude(status=SchedulePeriod.Status.PUBLISHED)
        .order_by("start")
    )
    first = [p for p in ahead if never_arranged(p)]
    if months := calendars.months_asked(text):
        near = [period] if period is not None else []
        return next((p for p in (*near, *first, *ahead) if months & {p.start.month, p.end.month}), None)
    if screen is not None and screen in first:
        return next(p for p in first if p == screen)
    return period or next(iter(first), None)


def never_arranged(period: SchedulePeriod) -> bool:
    from apps.scheduling.editing import latest_version

    return period.status == SchedulePeriod.Status.COLLECTING and latest_version(period) is None


def check(location: Location, period: SchedulePeriod) -> tuple[dict[str, Any] | None, str, str]:
    """(the plan's entry, its line, its notes, one in a line) for a period without a schedule, else (None, "", why)."""
    if steps := missing_steps([location.pk])[location.pk]:
        return None, "", NOT_READY.format(missing=", ".join(STEP_WORDS[step] for step in steps))
    said = [_who_is_missing(location, period), LOCKS_NOTE, _short(location, period)]
    entry = {"period_id": str(period.pk), "different": False, "first": True}
    return entry, LINE.format(label=services._period_label(period)), "\n".join(filter(None, said))


def _who_is_missing(location: Location, period: SchedulePeriod) -> str:
    ctx = services._SystemContext(location.company)
    names = {pid: label for label, pid in services._people(location).items()}
    missing = {str(pk) for pk in asking.people_asked(ctx, period, only_missing=True).values_list("pk", flat=True)}
    if not missing:
        return ""
    if period.availability_requested_at is None:
        return f"{NOT_ASKED} {COUNT_AS_FREE}"
    listed = reminders.listed([name for pid, name in names.items() if pid in missing])
    words = EARLY if period.deadline >= timezone.localdate() else LATE
    return f"{words.format(names=listed, deadline=period.deadline)} {COUNT_AS_FREE}"


def _short(location: Location, period: SchedulePeriod) -> str:
    rows = experienced_shortage(location.company_id, location.pk, period.start, period.end)[:MAX_SHORT]
    places = [f"{r.position_name}, zmiana {r.shift_name}: potrzeba {r.needed}, jest {r.available}" for r in rows]
    return SHORT.format(places="; ".join(places)) if places else ""
