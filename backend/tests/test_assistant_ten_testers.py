"""What the test with ten testers (27.12.2026, docs/plan.md section 70) found: each test is one of the mistakes the
assistant made in an ordinary conversation."""

import json
from datetime import timedelta
from pathlib import Path

import pytest
from django.utils import timezone

from apps.assistant import llm, readings, services, tools
from apps.availability.models import TextRequest
from apps.rules.models import RuleSetting
from apps.scheduling.models import SchedulePeriod
from apps.scheduling.problem_builder import build_problem
from apps.staffing.models import LocationClosure
from tests.test_assistant import command, instruction, plan, reading, run
from tests.test_assistant import shop as shop
from tests.test_assistant import with_key as with_key
from tests.test_assistant_answers import read
from tests.test_assistant_requests import WHEN, Model, manager_requests, write
from tests.test_assistant_requests import ola as ola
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


def day_out(day, hours=8.0, pay=256.0, position="Barista", start="07:00", end="15:00", coworkers=(), **fields):
    return {
        "date": day,
        "start_time": start,
        "end_time": end,
        "hours": hours,
        "position_name": position,
        "hourly_rate": 32.0,
        "pay": pay,
        "coworker_shifts": [{"name": n, "start_time": s, "end_time": e} for n, s, e in coworkers],
        **fields,
    }


MY_SCHEDULE = {
    "shifts": [
        day_out("2027-01-04"),
        day_out("2027-01-09", hours=6.0, end="13:00", pay=192.0),
        day_out("2027-01-10", pay=304.0, supplements=[{"name": "Niedziela", "hours": 8.0, "amount": 48.0}]),
        day_out("2027-01-13", position="Kelner"),
    ],
    "recent": [day_out("2026-12-30")],
    "published": [{"start": "2026-12-27", "end": "2027-01-31"}],
}


class TestSumsOfMySchedule:
    """ "Ile zarobię w tym tygodniu?", "ile za same weekendy?", "które weekendy mam wolne?": refused as unconfirmed
    (9 of 9 times), because the model had to add the shifts up itself."""

    def box(self, monkeypatch, **arguments):
        box = tools.employee_toolbox(None, "tenant")
        body = json.loads(json.dumps(MY_SCHEDULE))
        monkeypatch.setattr(tools.Toolbox, "_get", lambda self, tool, arguments: (200, body))
        text, failed = box.run("my_schedule", {"date_from": None, "date_to": None, "with_pay": True, **arguments})
        assert not failed
        return box, json.loads(text)

    def test_the_app_adds_up_weeks_weekends_and_positions(self, monkeypatch):
        sums = self.box(monkeypatch)[1]["sums"]
        assert (sums["shifts"], sums["hours"], sums["pay"], sums["supplements_pay"]) == (5, 38.0, 1264.0, 48.0)
        assert sums["weekends"] == {"shifts": 2, "hours": 14.0, "pay": 496.0, "supplements_pay": 48.0}
        assert sums["by_week"][1] == {
            "from": "2027-01-04", "to": "2027-01-10", "shifts": 3, "hours": 22.0, "pay": 752.0, "supplements_pay": 48.0
        }  # fmt: skip
        assert [(p["position"], p["pay"]) for p in sums["by_position"]] == [("Barista", 1008.0), ("Kelner", 256.0)]
        # Of the published days from today on, in the days asked about.
        assert sums["free_weekends"] == ["2027-01-02/2027-01-03", "2027-01-16/2027-01-17", "2027-01-23/2027-01-24",
                                         "2027-01-30/2027-01-31"]  # fmt: skip

    def test_only_the_days_asked_about_count(self, monkeypatch):
        _, body = self.box(monkeypatch, date_from="2027-01-11", date_to="2027-01-24")
        assert (body["sums"]["shifts"], body["sums"]["pay"]) == (1, 256.0)
        assert body["sums"]["free_weekends"] == ["2027-01-16/2027-01-17", "2027-01-23/2027-01-24"]

    @pytest.mark.parametrize(
        ("asked", "said"),
        [
            ("Ile za same weekendy?", "Za weekendy 14 godz. i 496 zł brutto."),
            ("Ile zarobię od 4 do 10 stycznia?", "Od 4.01 do 10.01 masz 22 godz. i 752 zł brutto."),
            ("Ile mi brakuje do 150 godzin?", "Masz 38 godz. i 1264 zł. Do 150 godzin brakuje 112 godz."),
            ("Ile mam w styczniu?", "Masz 5 zmian i 1264 zł. Wolne weekendy: 16.01–17.01. W środę 20.01 masz wolne."),
            ("Ile za 140 godzin i 3 niedziele po 8 godzin?",
             "140 godz. razy 32 zł to 4480 zł, a dodatek za 24 godz. po 6 zł to 144 zł, razem 4624 zł."),
            ("Ile godzin, żeby zarobić 4000 zł?", "Przy 32 zł za godzinę 4000 zł brutto to 125 godz."),
        ],
    )  # fmt: skip
    def test_right_answers_are_confirmed(self, monkeypatch, asked, said):
        box, _ = self.box(monkeypatch)
        assert tools.verified_answer(box, "my_schedule", said, asked) == said

    @pytest.mark.parametrize(
        "said", ["20.01 dostaniesz 256 zł.", "Za 9 godzin dostaniesz 256 zł.", "Razem 1300 zł brutto."]
    )
    def test_wrong_ones_are_still_refused(self, monkeypatch, said):
        box, _ = self.box(monkeypatch)
        assert tools.verified_answer(box, "my_schedule", said, "Ile zarobię?") == tools.NO_VERIFIED_DATA

    def test_the_scope_is_written_once(self, monkeypatch):
        box, _ = self.box(monkeypatch, date_from="2027-01-04", date_to="2027-01-10")
        once = "752 zł brutto. (Zakres: 4.01–10.01.)"
        assert tools.verified_answer(box, "my_schedule", once, "Ile zarobię w tym tygodniu?") == once


def test_who_is_there_at_the_end_of_my_shift(monkeypatch):
    """ "Z kim zamykam?" named everybody of the day, also people who go home at 15:00 (5 of 5 times)."""
    coworkers = [("Ala", "07:00", "15:00"), ("Ola", "14:00", "22:00"), ("Jan", "12:00", "20:00")]
    body = {"shifts": [day_out("2027-01-04", start="14:00", end="22:00", coworkers=coworkers)]}
    night = [("Ewa", "22:00", "06:00"), ("Iza", "04:00", "12:00")]
    body["shifts"].append(day_out("2027-01-05", start="20:00", end="04:30", coworkers=night))
    monkeypatch.setattr(tools.Toolbox, "_get", lambda self, tool, arguments: (200, body))
    text, _ = tools.employee_toolbox(None, "tenant").run("my_schedule", {"date_from": None, "date_to": None})
    late, over = json.loads(text)["shifts"]
    assert (late["with_me_at_start"], late["with_me_at_end"]) == (["Ala", "Ola", "Jan"], ["Ola"])
    assert "with_me_at_start" not in over and over["with_me_at_end"] == ["Ewa", "Iza"]


def test_times_reach_the_model_in_local_time():
    """A deadline request sent at 17:04 was told as 16:04."""
    assert tools.clean({"requested_at": "2026-12-27T16:04:31.5Z", "month": "2026-12"}) == {
        "requested_at": "2026-12-27 17:04",
        "month": "2026-12",
    }


class TestExceptionsToLastingRequests:
    """ "W czerwcu wyjątkowo mogę w piątki" written next to "na stałe bez piątków" replaced it for good."""

    def ask(self, api, ola, monkeypatch, *answers, text, lasting="Nigdy nie pracuję w piątki."):
        Model(monkeypatch, reading(lasting=True), *answers)
        first = write(api, ola, lasting)
        second = write(api, ola, text)
        first.refresh_from_db()
        return first, second

    def test_an_exception_for_this_month_pauses_the_lasting_request(self, api, ola, monkeypatch):
        answer = reading(weekdays=[6], replaces_request=1)
        first, second = self.ask(api, ola, monkeypatch, answer, text="Wyjątkowo w tym miesiącu wolne soboty.")
        assert (first.status, second.pauses, second.status) == ("interpreted", first, "interpreted")
        assert second.interpretation["notes"] == [
            "Prośba na stałe („wolne w piątki”) ma teraz przerwę, a po tym okresie znów obowiązuje."
        ]
        [request] = build_problem([ola["period"]]).problem.requests
        assert request.id == str(second.pk)

    def test_a_correction_still_replaces_it(self, api, ola, monkeypatch):
        answer = reading(weekdays=[6], lasting=True, replaces_request=1)
        first, second = self.ask(api, ola, monkeypatch, answer, text="Pomyłka, jednak soboty, nie piątki.")
        assert first.status == "superseded" and second.pauses is None

    def test_the_same_wish_only_for_this_month_replaces_it(self, api, ola, monkeypatch):
        answer = reading(replaces_request=1)
        first, second = self.ask(api, ola, monkeypatch, answer, text="Te piątki to jednak tylko w tym miesiącu.")
        assert first.status == "superseded" and second.pauses is None and not second.lasting

    def test_an_exception_for_single_days_leaves_it_in_force(self, api, ola, monkeypatch):
        day = next(d for n in range(7) if (d := ola["period"].start + timedelta(days=n)).weekday() == 4)
        answer = reading(type="chce_pracowac", weekdays=[], dates=[str(day)], replaces_request=1)
        text = f"Wyjątkowo {day.day}.{day.month:02} mogę pracować."
        first, second = self.ask(api, ola, monkeypatch, answer, text=text)
        assert first.status == second.status == "interpreted" and second.pauses is None
        assert second.interpretation["notes"] == ["Prośba na stałe („wolne w piątki”) zostaje, poza tymi dniami."]
        off, work = build_problem([ola["period"]]).problem.requests
        assert day not in off.dates and work.dates == {day}

    def test_nothing_saved_is_never_called_saved(self, api, ola, monkeypatch):
        answer = reading(replaces_request=5, answer="Zapisałem przerwę. Miłego dnia.").model_copy(
            update={"preferences": [], "only_pauses": True}
        )
        _, second = self.ask(api, ola, monkeypatch, answer, text="W tym miesiącu mogę w piątki.")
        assert second.status == "answered" and "Zapisałem" not in second.reply


class TestWishForAnotherMonth:
    """ "W czerwcu wolę poranki" written in February's chat was saved for February."""

    def test_it_is_written_in_that_months_chat(self, api, ola, monkeypatch):
        month = (ola["period"].end + timedelta(days=40)).month
        Model(monkeypatch, reading(answer="Zapisałem wolne piątki."))
        row = write(api, ola, f"{WHEN[month - 1].capitalize()} wolałabym wolne piątki.")
        assert row.status == "answered" and row.interpretation is None
        assert row.reply.startswith("Dni 1.") and "Kiedy mogę" in row.reply and "Zapisałem" not in row.reply

    def test_a_month_the_calendar_does_not_reach_yet_is_not_sent_there(self, api, ola, monkeypatch):
        far = (timezone.localdate().replace(day=1) + timedelta(days=5 * 31)).month
        Model(monkeypatch, reading(answer="Zapisałem."))
        row = write(api, ola, f"{WHEN[far - 1]} wolałabym wolne piątki.")
        assert row.status == "answered" and "strzałką" not in row.reply
        assert "kalendarz sięga trzech miesięcy naprzód" in row.reply

    def test_a_month_that_has_passed_is_only_the_reason(self, api, ola, monkeypatch):
        past = (timezone.localdate().replace(day=1) - timedelta(days=40)).month
        Model(monkeypatch, reading())
        assert write(api, ola, f"{WHEN[past - 1]} było ciężko, więc wolne piątki.").status == "interpreted"

    def test_the_month_of_the_chat_and_two_months_stay(self, api, ola, monkeypatch):
        here, later = ola["period"].start.month, (ola["period"].end + timedelta(days=40)).month
        Model(monkeypatch, reading(), reading())
        assert write(api, ola, f"{WHEN[here - 1]} wolałabym wolne piątki").status == "interpreted"
        both = f"{WHEN[here - 1]} i {WHEN[later - 1]} wolałabym wolne piątki"
        row = write(api, ola, both)
        assert row.status == "interpreted" and any("tylko na" in note for note in row.interpretation["notes"])

    def test_until_the_end_of_a_later_month_goes_on_and_ends_by_itself(self, api, ola, monkeypatch):
        later = (ola["period"].end + timedelta(days=40)).replace(day=1)
        Model(monkeypatch, reading())
        row = write(api, ola, f"Do końca {tools._MONTHS[later.month - 1]} wolałabym wolne piątki.")
        assert row.status == "interpreted" and row.lasting and row.interpretation["lasting"]
        assert row.ends_from == (later + timedelta(days=32)).replace(day=1)


def words_only(**fields) -> llm.EmployeeReply:
    """An answer of the model without preferences."""
    return llm.EmployeeReply(**{"topic": "app", "preferences": [], "leave_to_manager": False, **fields})


class TestPassingOnToTheManager:
    """Ewa's, Oksana's and Kuba's questions landed on the manager's list word for word, though nobody asked for it."""

    ANSWER = "W styczniu masz 6 zamknięć. Przekazuję to pytanie kierownikowi."

    @pytest.mark.parametrize(
        "text", ["Czemu mam tyle zamknięć?", "Nikt mnie nie pytał. Czy ja muszę przyjść?", "czemu mam tyle zamkniec"]
    )
    def test_a_question_goes_to_the_manager_only_when_the_person_wants_it(self, api, ola, monkeypatch, text):
        Model(monkeypatch, words_only(leave_to_manager=True, answer=self.ANSWER))
        row = write(api, ola, text)
        assert row.status == "answered" and row.question == services.ASK_TO_PASS_ON
        assert row.reply == "W styczniu masz 6 zamknięć."
        assert manager_requests(api, ola) == []

    @pytest.mark.parametrize(("text", "passed"), [("tak", 1), ("tak, przekaż", 1), ("nie, nie trzeba", 0)])
    def test_the_answer_decides_even_when_the_model_says_otherwise(self, api, ola, monkeypatch, text, passed):
        asked = words_only(leave_to_manager=True, answer=self.ANSWER)
        Model(monkeypatch, asked, words_only(leave_to_manager=not passed, answer="Dobrze.", answers_question=1))
        write(api, ola, "Czemu mam tyle zamknięć?")
        assert write(api, ola, text).status == ("needs_manager" if passed else "answered")
        assert len(manager_requests(api, ola)) == passed

    @pytest.mark.parametrize(
        "text",
        [
            "Potrzebuję urlopu od 10 lutego.",
            "Przekaż kierownikowi: czy mogę dostać podwyżkę?",
            "Zapytaj Martę, czy mogę.",
        ],
    )
    def test_a_request_and_a_message_for_the_manager_go_at_once(self, api, ola, monkeypatch, text):
        Model(monkeypatch, words_only(leave_to_manager=True, answer="Przekazuję to kierownikowi."))
        assert write(api, ola, text).status == "needs_manager"


REPO = Path(__file__).resolve().parents[2]
# Buttons and places the testers asked about and the assistant said do not exist (or invented).
EMPLOYEE_PLACES = (
    "Usuń konto",
    "Kolejne dni",
    "Oddaj tę zmianę",
    "Jednak nie oddaję",
    "Oddaj zmianę",
    "Masz nowe zaproszenie do pracy. Zobacz",
    "Przyjmij zaproszenie",
    "Przyjmij wszystkie",
    "Wycofaj zgłoszenie",
    "Odrzucam",
    "Tak, poproś o urlop",
    "Tak, to urlop",
    "Tak, urlop",
    "Twoje urlopy",
    "Wycofaj urlop",
    "Poproś o urlop",
    "Na tym telefonie",
    "Google Play",
    "App Store",
)
MANAGER_PLACES = (
    "Kto kiedy może",
    "Wersje",
    "Wróć do tej wersji",
    "Pobierz do Excela",
    "Pobierz CSV",
    "Nowy okres grafiku",
    "Wybierz okres grafiku",
    "Skopiuj wiadomość dla pracowników",
    "Dane lokalu",
    "Usuń szkic",
    "Usuń grafik",
    "Dodaj zmianę",
    "Inne godziny",
    "Zmień godziny",
    "Usuń konto",
    "Przejdź do rozmowy",
    "Google Play",
    "Masz nowe zaproszenie do pracy. Zobacz",
    "Przyjmij zaproszenie",
    "Przyjmij wszystkie",
    "Zmień obsadę sam",
    "Poproś o dyspozycje",
    "Zrób kierownikiem tego lokalu",
    "Odbierz rolę kierownika",
    "Zatwierdź urlop",
    "Cofnij zgodę",
    "Automatyczne zatwierdzanie",
    "Usunięte",
    "Więcej",
    "Przywróć",
)


class TestGuides:
    @pytest.mark.parametrize(
        ("guide", "places"), [(llm.EMPLOYEE_GUIDE, EMPLOYEE_PLACES), (llm.MANAGER_GUIDE, MANAGER_PLACES)]
    )
    def test_the_guide_names_what_the_app_has(self, guide, places):
        assert [place for place in places if place not in guide] == []

    @pytest.mark.skipif(not (REPO / "frontend/src").exists(), reason="only the backend is here")
    def test_the_screens_have_what_the_guide_names(self):
        files = [*(REPO / "frontend/src").rglob("*.tsx"), *(REPO / "mobile/lib").rglob("*.dart")]
        words = "\n".join(path.read_text() for path in files if ".test." not in path.name)
        assert [place for place in {*EMPLOYEE_PLACES, *MANAGER_PLACES} if place not in words] == []

    def test_the_manager_sees_which_rules_are_hard(self, api, shop, with_key, monkeypatch):
        RuleSetting.objects.create(location=shop["location"], rule_code="fair_weekends", position=1)
        RuleSetting.objects.create(
            location=shop["location"], rule_code="max_consecutive_days", position=2, is_hard=True
        )
        seen = []
        api.login(shop["manager"])
        monkeypatch.setattr(llm, "plan_command", lambda text, context, toolbox=None: seen.append(context) or plan())
        services.run_command(command(api, shop, "Jakie mamy zasady?").json()["id"])
        assert "bez wyjątków (twarda)" in seen[0] and "miękka: generator może zrobić wyjątek" in seen[0]
