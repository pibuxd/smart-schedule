"""CSV files that people open in a Polish Excel: semicolons, decimal commas, a BOM (or Polish letters break) and no
text that Excel would run as a formula."""

import csv
import io
from collections.abc import Iterable
from decimal import Decimal

FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def as_text(value: str) -> str:
    """People type names and messages: a leading = + - @ would make Excel run them as a formula."""
    return "'" + value if value.startswith(FORMULA_START) else value


def csv_file(rows: Iterable[Iterable[str | float | Decimal | None]]) -> str:
    """Numbers get a decimal comma and keep the places they come with (round or `quantize` them first)."""

    def cell(value):
        if isinstance(value, str):
            return as_text(value)
        return str(value).replace(".", ",") if isinstance(value, float | Decimal) else value

    buffer = io.StringIO()
    csv.writer(buffer, delimiter=";").writerows([cell(value) for value in row] for row in rows)
    return "\ufeff" + buffer.getvalue()
