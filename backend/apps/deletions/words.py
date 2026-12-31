"""Polish words for the list "Usunięte" and for what restoring says."""

from datetime import date


def plural(count: int, one: str, few: str, many: str) -> str:
    """1 zmiana, 2 zmiany, 5 zmian, 22 zmiany."""
    if count == 1:
        return one
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return few
    return many


def day(value) -> str:
    """ "1.12.2026" """
    value = date.fromisoformat(value) if isinstance(value, str) else value
    return f"{value.day}.{value.month}.{value.year}"


def span(start, end) -> str:
    """ "1.12.2026 – 31.12.2026" """
    return f"{day(start)} – {day(end)}"
