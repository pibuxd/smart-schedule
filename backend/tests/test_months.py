"""How the days of a schedule are named on the manager's screens (the same cases as `periodName` on the website)."""

import pytest

from apps.core.months import period_name


@pytest.mark.parametrize(
    ("start", "end", "name"),
    [
        ("2027-02-01", "2027-02-28", "luty 2027"),
        ("2027-02-01", "2027-02-07", "1–7 lutego 2027"),
        ("2027-01-31", "2027-02-06", "31 stycznia – 6 lutego 2027"),
        ("2026-12-28", "2027-01-03", "28 grudnia 2026 – 3 stycznia 2027"),
        # Two whole months are not one.
        ("2027-02-01", "2027-03-31", "1 lutego – 31 marca 2027"),
    ],
)
def test_a_period_in_words(start, end, name):
    assert period_name(start, end) == name
