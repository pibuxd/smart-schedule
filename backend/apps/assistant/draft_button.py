"""„Popraw grafik” is on the screen only while no draft lies over the published schedule (docs/plan.md 59).

With a draft there the model still sent the manager to that button in every second answer about a place on a shift
(try-outs of 1.01.2027). It is told once that the button is not there; what it still writes about it goes."""

from __future__ import annotations

import re
from datetime import date, timedelta

from apps.assistant import readings, tools

BUTTON = "„Popraw grafik”"
DRAFT_THERE = (
    "Nad tym grafikiem jest już szkic, więc w „Grafik” nie ma przycisku „Popraw grafik”: zmiany robi się od razu "
    "w szkicu. Odpowiedz bez tego przycisku i nie wspominaj o nim."
)
IN_THE_DRAFT = "Nad tym grafikiem jest już szkic: otwórz zakładkę „Grafik” i zmień go tam{how}."
# What a person taps in the draft. When the sentence that goes named one of them, the app's own sentence names it.
IN_A_DRAFT = ("„Usuń miejsce”", "„Dodaj miejsce”", "„Dodaj zmianę”", "„Zmień godziny”")
# "najpierw kliknij „Popraw grafik” (grafik jest opublikowany), potem": the rest of the sentence stays true.
_PRESS = re.compile(
    r"(?:\b(?:najpierw|przedtem|wcześniej)\s+)?\b(?:kliknij|naciśnij|wciśnij|wybierz|otwórz|użyj)\s+"
    r"(?:(?:tam|przycisk|przycisku)\s+)*„Popraw grafik”(?:\s*\([^()]*\))?,?\s+(?:[ai]\s+)?"
    r"(?:(?:potem|następnie|później|wtedy)\s+)?(?P<next>\w)",
    re.I,
)
# The same without a verb: "najpierw „Popraw grafik”, potem przy zmianie…", "po kliknięciu „Popraw grafik” wybierz…".
_FIRST = re.compile(
    r"\b(?:najpierw|przedtem|wcześniej)\s+(?:przez\s+)?„Popraw grafik”(?:\s*\([^()]*\))?,?\s+(?:[ai]\s+)?"
    r"(?:potem|następnie|później|wtedy)\s+(?P<next>\w)"
    r"|\bpo\s+(?:kliknięciu|naciśnięciu|wciśnięciu|wybraniu|użyciu|otwarciu)\s+(?:przycisku\s+)?„Popraw grafik”,?\s+"
    r"(?P<then>\w)",
    re.I,
)
_NOT_NEEDED = re.compile(r"\bnie\s+(?:jest|ma|trzeba|musisz|potrzeb)", re.I)


def _is_missing(location, reply: str, text: str, screen, today: date) -> bool:
    """Whether the reply names the button while every schedule it is about has a draft on top. Days named in the
    message or the reply say which schedule that is, then a month, then the period on the screen."""
    from apps.assistant import calendars
    from apps.scheduling.editing import latest_version
    from apps.scheduling.models import SchedulePeriod, ScheduleVersion

    if BUTTON not in reply or "popraw grafik" in text.casefold():
        return False
    periods = list(
        SchedulePeriod.objects.for_company(location.company_id)
        .filter(location=location, versions__isnull=False, end__gte=today - timedelta(days=31))
        .distinct()
    )
    said = f"{text}\n{reply}"
    days = tools.days_named(said)
    months = calendars.months_named(said)
    about = [p for p in periods if any((d.day, d.month) in days for d in _days(p))]
    about = about or [p for p in periods if any(d.month in months for d in _days(p))]
    about = about or [p for p in periods if screen is not None and p.pk == screen.pk]
    newest = [latest_version(period) for period in about]
    return bool(newest) and all(v is not None and v.status == ScheduleVersion.Status.DRAFT for v in newest)


def _days(period) -> list[date]:
    return [period.start + timedelta(days=n) for n in range((period.end - period.start).days + 1)]


def problem(location, reply: str, text: str, screen, today: date) -> str:
    """Why the model should answer again, or ""."""
    sends = any(BUTTON in part and not _NOT_NEEDED.search(part) for part in readings.sentences(reply))
    return DRAFT_THERE if sends and _is_missing(location, reply, text, screen, today) else ""


def without(location, reply: str, text: str, screen, today: date) -> str:
    """The reply without the button that is not on the screen."""
    if not _is_missing(location, reply, text, screen, today):
        return reply

    def rest(match: re.Match) -> str:
        before = match.string[: match.start()].rstrip(" ")
        letter = next(filter(None, match.groupdict().values()))
        return letter.upper() if not before or before[-1] in ".!?\n" else letter

    said = _FIRST.sub(rest, _PRESS.sub(rest, reply))
    shorter = readings.without(said, lambda part: BUTTON in part)
    if shorter == said:
        return said
    lost = [button for button in IN_A_DRAFT if button in said and button not in shorter]
    how = f" przyciskiem {' albo '.join(lost)}" if lost else ""
    return readings.joined(shorter, IN_THE_DRAFT.format(how=how))
