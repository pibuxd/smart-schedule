"""Months: RRRR-MM in query parameters (hours report, "Zmień godziny sam") and the days of a schedule in words."""

from datetime import date, timedelta

from ninja.errors import HttpError

_NAMES = (
    ("styczeń", "stycznia"),
    ("luty", "lutego"),
    ("marzec", "marca"),
    ("kwiecień", "kwietnia"),
    ("maj", "maja"),
    ("czerwiec", "czerwca"),
    ("lipiec", "lipca"),
    ("sierpień", "sierpnia"),
    ("wrzesień", "września"),
    ("październik", "października"),
    ("listopad", "listopada"),
    ("grudzień", "grudnia"),
)


def period_name(start: date | str, end: date | str) -> str:
    """The days a schedule is for, as the manager's screens name them (`periodName` on the website): "luty 2027",
    "1–7 lutego 2027", "31 stycznia – 6 lutego 2027", "28 grudnia 2026 – 3 stycznia 2027". It fits after "na"."""
    first, last = (date.fromisoformat(day) if isinstance(day, str) else day for day in (start, end))
    name, of_month = _NAMES[last.month - 1]
    one_month = (first.year, first.month) == (last.year, last.month)
    if one_month and first.day == 1 and (last + timedelta(days=1)).day == 1:
        return f"{name} {last.year}"
    if one_month:
        return f"{first.day}–{last.day} {of_month} {last.year}"
    year = f" {first.year}" if first.year != last.year else ""
    return f"{first.day} {_NAMES[first.month - 1][1]}{year} – {last.day} {of_month} {last.year}"


def month_range(value: str) -> tuple[date, date]:
    """'2026-12' -> (the 1st of December, the 1st of January), or a Polish 400."""
    try:
        first = date.fromisoformat(f"{value}-01")
        nxt = date(first.year + (first.month == 12), first.month % 12 + 1, 1)
    except ValueError:
        raise HttpError(400, "Podaj miesiąc w postaci RRRR-MM, np. 2026-12.") from None
    return first, nxt
