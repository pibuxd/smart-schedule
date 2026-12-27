"""What the test with ten testers (27.12.2026, docs/plan.md section 68) found: each test is one of the mistakes the
assistant made in an ordinary conversation."""


import pytest

from apps.assistant import readings
from apps.scheduling.problem_builder import build_problem
from tests.test_assistant import instruction, reading
from tests.test_assistant import shop as shop
from tests.test_assistant import with_key as with_key
from tests.test_assistant_answers import read
from tests.test_more_requests_assistant import said


class TestSomeOfTheDays:
    """ "Wolny jeden piątek w styczniu" was saved as every Friday off (6 of 6 times)."""

    @pytest.mark.parametrize(
        ("values", "sentence"),
        [
            ({"weekdays": [5], "min_days": 1}, "Ola: wolne w piątki (jeden z tych dni)"),
            ({"weekdays": [6], "min_days": 2}, "Ola: wolne w soboty (2 z tych dni)"),
            ({"weekdays": [6, 7], "min_days": 2}, "Ola: wolne w weekendy (2 z tych dni)"),
        ],
    )
    def test_a_number_of_weekdays_in_the_period_is_kept(self, values, sentence):
        assert said(type="wolne_dni", hours_period="period", **values) == sentence

    def test_one_of_one_day_each_week_is_every_week(self):
        assert said(type="wolne_dni", weekdays=[5], min_days=1, hours_period="week") == "Ola: wolne w piątki"


class TestRangesOfDays:
    """ "Od 1 do 30 kwietnia" was saved as the two days 1.04 and 30.04 (2 of 9 times)."""

    def test_a_range_is_every_day_of_it(self):
        days = ["2027-04-03..2027-04-05", "2027-04-09"]
        expected = ["2027-04-03", "2027-04-04", "2027-04-05", "2027-04-09"]
        assert reading(weekdays=[], dates=days).preferences[0].dates == expected
        assert instruction(dates=days).dates == expected
        assert reading(weekdays=[], dates=["2027-04-05..2027-04-03"]).preferences[0].dates == expected[:3]
        assert reading(weekdays=[], dates=["kiedyś"]).preferences[0].dates == ["kiedyś"]  # refused later, as before

    @pytest.mark.parametrize(
        "text",
        [
            "Od 1 do 14 kwietnia nie dam rady.",
            "Urlop 1–14.04",
            "Urlop 1.04-14.04",
            "Od 1 kwietnia do 14 kwietnia nie dam rady.",
            "Nie ma mnie między 1 a 14 kwietnia.",
        ],
    )
    def test_only_the_ends_of_a_written_range_are_filled(self, text):
        assert readings.range_as_written(["2027-04-01", "2027-04-14"], text) == [
            f"2027-04-{day:02}" for day in range(1, 15)
        ]

    @pytest.mark.parametrize(
        ("days", "text"),
        [
            (["2027-04-01", "2027-04-14"], "Nie mogę 1 i 14 kwietnia."),
            (["2027-04-01", "2027-04-14"], "Nie mogę 1.04 i 14.04, a w inne dni od 8 do 14."),
            (["2027-04-08", "2027-04-16"], "8 i 16 kwietnia mogę od 8:00 do 16:00."),
            (["2027-04-08", "2027-04-16"], "8 i 16 kwietnia mogę od 8 do 16 godziny."),
            (["2027-04-01", "2027-04-07", "2027-04-14"], "Od 1 do 14 kwietnia trzy dni wolne."),
        ],
    )
    def test_other_days_stay_as_they_are(self, days, text):
        assert readings.range_as_written(days, text) == days


class TestEveryOtherSunday:
    """ "Co druga niedziela wolna" was saved as every other whole weekend."""

    @pytest.mark.parametrize(
        ("values", "sentence"),
        [
            ({"weekdays": [7], "out_of": 2}, "Ola: wolna co druga niedziela"),
            ({"weekdays": [6], "out_of": 3}, "Ola: wolna co trzecia sobota"),
            ({"weekdays": [7]}, "Ola: co najmniej 1 wolna niedziela w okresie grafiku"),
            ({"weekdays": [6], "count": 2}, "Ola: co najmniej 2 wolne soboty w okresie grafiku"),
            ({"weekdays": [7], "count": 2, "out_of": 3}, "Ola: 2 z każdych 3 kolejnych niedziel wolne"),
            ({"weekdays": [6, 7], "out_of": 2}, "Ola: wolny co drugi weekend"),
        ],
    )
    def test_only_that_day_of_the_weekend_is_kept(self, values, sentence):
        assert said(type="wolne_weekendy", **{"count": 1, **values}) == sentence

    def test_the_generator_gets_only_sundays(self, api, shop, with_key, monkeypatch):
        answer = reading(type="wolne_weekendy", count=1, out_of=2, weekdays=[7])
        status, row, _ = read(api, shop, monkeypatch, answer, "Chcę mieć co drugą niedzielę wolną.")
        assert status == "interpreted" and row.interpretation["summary"] == "Wolna co druga niedziela."
        [request] = build_problem([shop["period"]]).problem.requests
        assert (request.type, request.free_weekends, request.of_weekends) == ("free_weekends", 1, 2)
        assert request.weekend_day == 6
