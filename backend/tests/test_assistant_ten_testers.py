"""What the test with ten testers (27.12.2026, docs/plan.md section 68) found: each test is one of the mistakes the
assistant made in an ordinary conversation."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.assistant import llm, readings, services
from apps.availability.models import TextRequest
from apps.scheduling.models import SchedulePeriod
from apps.scheduling.problem_builder import build_problem
from apps.staffing.models import LocationClosure
from tests.test_assistant import instruction, plan, reading, run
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


    def test_a_wish_and_an_instruction_keep_the_whole_range(self, api, shop, with_key, monkeypatch):
        start = shop["period"].start
        days = [start.isoformat(), (start + timedelta(days=13)).isoformat()]
        text = f"od {start.day} do 14.{start.month:02} wolne"
        status, row, _ = read(api, shop, monkeypatch, reading(weekdays=[], dates=days), text)
        assert status == "interpreted" and len(row.interpretation["dates"]) == 14
        answer = plan(new_instructions=[instruction(type="wolne_dni", person="Kasia", dates=days)])
        api.login(shop["manager"])
        added = run(api, shop, monkeypatch, answer, f"Kasia: {text}")
        assert f"1.{start.month:02}–14.{start.month:02}" in added["lines"][0]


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


def for_month(api, shop, month):
    return api.get(f"/api/me/requests?company_id={shop['company'].pk}&month={month}").json()


def written(shop, text="Wolne w piątki.", **fields):
    reading_ = {"type": "wolne_dni", "dates": [], "weekdays": [4], "level": "wazne", "summary": text, "lasting": False}
    return TextRequest.objects.create(
        **{
            "company": shop["company"],
            "employee": shop["employee"],
            "period": shop["period"],
            "text": text,
            "status": TextRequest.Status.INTERPRETED,
            "interpretation": reading_,
            **fields,
        }
    )


class TestRequestsAfterThePublication:
    """Once a schedule was out, "Kiedy mogę" and the assistant said the person had no requests (5 people)."""

    @pytest.mark.parametrize("status", ["draft", "published"])
    def test_requests_of_an_arranged_period_stay_on_the_month(self, api, shop, status):
        row, period = written(shop), shop["period"]
        SchedulePeriod.objects.filter(pk=period.pk).update(status=status)
        later = written(shop, "Rano.", period=None, month=period.start)
        api.login(shop["worker"])
        listed = for_month(api, shop, period.start)
        assert [(r["id"], r["closed"]) for r in listed] == [(str(row.pk), True), (str(later.pk), False)]
        assert not for_month(api, shop, period.end + timedelta(days=1))
        # What `closed` tells the screen: the buttons would be refused.
        assert api.patch(f"/api/me/requests/{row.pk}", {"text": "Wolne w środy."}).status_code == 409
        assert api.patch(f"/api/me/requests/{later.pk}", {"lasting": False}).status_code == 200

    def test_a_lasting_request_of_an_arranged_period_can_end_in_the_next_month(self, api, shop):
        row, period = written(shop, lasting=True), shop["period"]
        SchedulePeriod.objects.filter(pk=period.pk).update(status="published")
        api.login(shop["worker"])
        [here] = for_month(api, shop, period.start)
        assert here["carried_from"] is None and here["closed"]
        month = str(period.end + timedelta(days=1))
        [after] = for_month(api, shop, month)
        assert after["carried_from"] == str(period.start)
        body = {"company_id": str(shop["company"].pk), "month": month, "ended": True}
        assert api.post(f"/api/me/requests/{row.pk}/end", body).status_code == 200

    def test_the_assistant_remembers_what_was_written_before_the_publication(self, api, shop, with_key, monkeypatch):
        written(shop, "W piątki wolne.")
        SchedulePeriod.objects.filter(pk=shop["period"].pk).update(status="published")
        seen = {}

        def fake(text, context, toolbox=None):
            seen["context"] = context
            return reading(preferences=[], answer="Tak, zapisałam prośbę o wolne piątki.")

        monkeypatch.setattr(llm, "read_request", fake)
        api.login(shop["worker"])
        body = {"company_id": str(shop["company"].pk), "month": str(shop["period"].start), "text": "Mam prośby?"}
        services.interpret_request(api.post("/api/me/requests", body).json()["id"])
        assert "W piątki wolne." in seen["context"]


class TestMonthOfTheChat:
    """The chat opened away from "Kiedy mogę" was about this month, although its schedule had long been out."""

    def my_month(self, api, shop):
        return api.get(f"/api/me/availability?company_id={shop['company'].pk}").json()["request_month"]

    def test_the_first_month_whose_schedule_is_not_out(self, api, shop):
        today = timezone.localdate()
        api.login(shop["worker"])
        assert self.my_month(api, shop) == str(today.replace(day=1))
        SchedulePeriod.objects.create(
            location=shop["location"], start=today.replace(day=1), end=shop["period"].start - timedelta(days=1),
            status="published",
        )  # fmt: skip
        assert self.my_month(api, shop) == str(shop["period"].start)
        SchedulePeriod.objects.filter(pk=shop["period"].pk).update(status="published")
        assert self.my_month(api, shop) == str(shop["period"].end + timedelta(days=1))


class TestScheduleOnTheScreen:
    """With January on the screen "ten grafik" was answered about February, the period open for agreements."""

    def ask(self, api, shop, monkeypatch, screen, text="Ile godzin jest w tym grafiku?", **body):
        seen = {}

        def fake(text, context, toolbox=None):
            seen["context"] = context
            return plan(reply="Odpowiedź.")

        monkeypatch.setattr(llm, "plan_command", fake)
        api.login(shop["manager"])
        url = f"/api/locations/{shop['location'].pk}/assistant-commands"
        answer = api.post(url, {"text": text, "screen_period_id": str(screen), **body})
        if answer.status_code == 201:
            services.run_command(answer.json()["id"])
        return answer, seen.get("context", "")

    def test_the_assistant_knows_which_schedule_is_on_the_screen(self, api, shop, with_key, monkeypatch):
        first = shop["period"].end + timedelta(days=1)
        out = SchedulePeriod.objects.create(
            location=shop["location"], start=first, end=first + timedelta(days=27), status="published"
        )
        answer, context = self.ask(api, shop, monkeypatch, out.pk)
        assert answer.status_code == 201
        [line] = [x for x in context.splitlines() if x.startswith("Na ekranie")]
        assert str(out.pk) in line and "opublikowany" in line
        assert f"Ustalenia na okres: od {shop['period'].start}" in context  # a published one takes no agreements

    def test_a_period_of_another_company_is_not_found(self, api, shop, make_company, with_key, monkeypatch):
        other = make_company("Inna")
        start = timezone.localdate()
        period = SchedulePeriod.objects.create(location=other["location"], start=start, end=start + timedelta(days=6))
        assert self.ask(api, shop, monkeypatch, period.pk)[0].status_code == 404


class TestArrangedButNotPublished:
    """The assistant sent people to a calendar that a draft had locked (3 people, 2 of 2 repeats)."""

    def context(self, shop, **fields):
        row = written(shop, status="new", interpretation=None, **fields)
        return services.request_context(row, timezone.localdate())[0]

    def test_the_employee_context_names_the_locked_days(self, shop):
        assert "ułożony, ale jeszcze nie opublikowany" not in self.context(shop)
        SchedulePeriod.objects.filter(pk=shop["period"].pk).update(status="draft")
        text = self.context(shop, period=None, month=shop["period"].start)
        [line] = [x for x in text.splitlines() if "ułożony, ale jeszcze nie opublikowany" in x]
        assert f"1.{shop['period'].start.month:02}–{shop['period'].end.day}." in line and "Kiedy mogę" in line

    def test_the_employee_context_names_the_days_the_location_is_closed(self, shop):
        day = shop["period"].start + timedelta(days=4)
        assert "zamknięty" not in self.context(shop)
        LocationClosure.objects.create(location=shop["location"], date=day)
        [line] = [x for x in self.context(shop).splitlines() if "zamknięty" in x]
        assert f"5.{day.month:02}" in line
