# ruff: noqa: F811  (the `bakery` fixture is imported from test_worktime)
"""The assistant and other hours of a published shift: an employee's message becomes a report to send with one
button, and the manager's message approves, rejects or sets hours once the manager accepts the plan."""

import json
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.assistant import llm, services, tools
from apps.assistant.models import AssistantCommand, AssistantRuleSet
from apps.availability.models import TextRequest
from apps.notifications.models import Notification
from apps.rules.models import RuleSetting
from apps.scheduling.models import SchedulePeriod
from apps.worktime.models import HoursChange
from apps.worktime.services import SAME_HOURS, TOO_OLD
from tests.test_worktime import at, bakery, hours_of, report, user_of  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


@pytest.fixture
def with_key(settings):
    settings.OPENROUTER_API_KEY = "test-key"


def day_words(day) -> str:
    return f"{('pon.', 'wt.', 'śr.', 'czw.', 'pt.', 'sob.', 'niedz.')[day.weekday()]} {day:%d.%m}"


# ----------------------------------------------------------------------------------------------- the employee


def employee_reply(*hours: llm.HoursReport, answer: str = "", preferences=()) -> llm.EmployeeReply:
    return llm.EmployeeReply(
        topic="app",
        answer=answer,
        preferences=list(preferences),
        leave_to_manager=False,
        replaces_request=None,
        hours_changes=list(hours),
    )


def hours(day, start="", end="", reason="") -> llm.HoursReport:
    return llm.HoursReport(date=day.isoformat(), start_time=start, end_time=end, reason=reason)


def write(api, b, monkeypatch, reply, text="Źle się czuję, wyjdę dziś o 11.", who=None):
    """The employee writes in the chat; the worker reads the message with the given answer of the model."""
    seen = {}

    def fake(text, context, toolbox=None):
        seen["context"] = context
        return reply

    monkeypatch.setattr(llm, "read_request", fake)
    api.login(user_of(who or b["ola"]))
    month = b["today"].replace(day=1)
    sent = api.post("/api/me/requests", {"company_id": str(b["company"].pk), "month": str(month), "text": text})
    assert sent.status_code == 201, sent.json()
    services.interpret_request(sent.json()["id"])
    [row] = [
        r
        for r in api.get(f"/api/me/requests?company_id={b['company'].pk}&month={month}").json()
        if r["id"] == sent.json()["id"]
    ]
    return row, seen


class TestEmployeeChat:
    def test_a_report_from_the_chat_is_sent_only_with_the_button(self, api, bakery, with_key, monkeypatch):
        b = bakery
        shift = b["shift"](b["ola"], b["today"])

        row, seen = write(api, b, monkeypatch, employee_reply(hours(b["today"], end="11:00", reason="źle się czuje")))

        assert "Teraz: " in seen["context"]  # "wychodzę teraz" needs the location's clock
        assert row["status"] == "answered" and row["reply"] == services.HOURS_READY_REPLY
        [proposal] = row["hours_reports"]
        assert proposal["assignment_id"] == str(shift.pk) and proposal["sent_status"] is None
        assert (proposal["start_time"], proposal["end_time"]) == ("06:00", "11:00")  # empty start = unchanged
        assert proposal["difference_minutes"] == -180 and proposal["reason"] == "źle się czuje"
        assert not HoursChange.objects.exists()  # nothing goes to the manager by itself
        assert TextRequest.objects.get().status == TextRequest.Status.ANSWERED  # and it is no request either

        sent = api.post(
            "/api/me/hours-changes",
            {
                "assignment_id": proposal["assignment_id"],
                "start_time": proposal["start_time"],
                "end_time": proposal["end_time"],
                "reason": proposal["reason"],
                "request_id": row["id"],
            },
        )

        assert sent.status_code == 201, sent.json()
        change = HoursChange.objects.get()
        assert change.source_request_id is not None and str(change.source_request_id) == row["id"]
        month = b["today"].replace(day=1)
        listed = api.get(f"/api/me/requests?company_id={b['company'].pk}&month={month}").json()
        assert listed[0]["hours_reports"][0]["sent_status"] == "pending"

        api.login(b["manager"])
        assert api.post(f"/api/hours-changes/{change.pk}/approve").status_code == 200
        api.login(user_of(b["ola"]))
        listed = api.get(f"/api/me/requests?company_id={b['company'].pk}&month={month}").json()
        assert listed[0]["hours_reports"][0]["sent_status"] == "approved"

    def test_reports_the_app_cannot_send_are_explained_not_prepared(self, api, bakery, with_key, monkeypatch):
        b = bakery
        old = b["today"] - timedelta(days=20)
        b["shift"](b["ola"], old)
        b["shift"](b["ola"], b["today"])
        free = b["today"] + timedelta(days=2)

        row, _ = write(
            api,
            b,
            monkeypatch,
            employee_reply(
                hours(old, end="16:00"),
                hours(free, end="16:00"),
                hours(b["today"], "06:00", "14:00"),
                hours(b["today"], "6 rano", "14:00"),
            ),
        )

        assert row["status"] == "answered" and row["hours_reports"] == []
        reply = row["reply"]
        assert f"na {day_words(old)}: {TOO_OLD[:1].lower()}{TOO_OLD[1:]}" in reply
        assert f"na {day_words(free)}: nie widzę Twojej zmiany tego dnia" in reply
        assert SAME_HOURS[:1].lower() + SAME_HOURS[1:] in reply
        assert "najwyżej 3 zgłoszenia" in reply  # the fourth is not even read
        assert not HoursChange.objects.exists()

    def test_a_preference_and_a_report_in_one_message_are_both_kept(self, api, bakery, with_key, monkeypatch):
        b = bakery
        b["shift"](b["ola"], b["today"])
        free_saturdays = llm.Preference(
            type="wolne_dni",
            person=None,
            shift_type=None,
            avoid_shift_type=False,
            max_hours=None,
            max_shifts=None,
            hours_period="period",
            min_days=None,
            shifts_per_day=None,
            dates=[],
            weekdays=[5],
            cannot=False,
            lasting=True,  # this month's schedule is out already
            level="wazne",
            confidence=0.9,
        )

        row, _ = write(
            api,
            b,
            monkeypatch,
            employee_reply(hours(b["today"], end="15:00"), preferences=[free_saturdays]),
            text="Zostanę dziś do 15. I wolałabym wolne piątki.",
        )

        assert row["status"] == "interpreted" and "piątki" in row["summary"]
        assert [(p["end_time"], p["difference_minutes"]) for p in row["hours_reports"]] == [("15:00", 60)]

    def test_a_message_of_someone_else_cannot_be_the_source(self, api, bakery, with_key, monkeypatch):
        b = bakery
        shift = b["shift"](b["ola"], b["today"])
        b["shift"](b["ewa"], b["today"])
        row, _ = write(api, b, monkeypatch, employee_reply(hours(b["today"], end="13:00")), who=b["ewa"])

        api.login(user_of(b["ola"]))
        sent = api.post(
            "/api/me/hours-changes",
            {"assignment_id": str(shift.pk), "start_time": "06:00", "end_time": "13:00", "request_id": row["id"]},
        )

        assert sent.status_code == 404 and not HoursChange.objects.exists()


# ----------------------------------------------------------------------------------------------- the manager


def manager_plan(**changes) -> llm.CommandPlan:
    values = {
        "topic": "app",
        "reply": "Gotowe.",
        "question": None,
        "rule_changes": [],
        "new_instructions": [],
        "remove_instructions": [],
    }
    return llm.CommandPlan(**{**values, **changes})


def set_hours(person, day, start="", end="", reason="") -> llm.HoursSet:
    return llm.HoursSet(person=person, date=day.isoformat(), start_time=start, end_time=end, reason=reason)


def ask(api, b, monkeypatch, answer, text="Ewa wyszła dziś o 12, źle się czuła."):
    """The manager writes; the worker plans with the given answer of the model."""
    seen = {}

    def fake(text, context, toolbox=None):
        seen["context"] = context
        return answer

    monkeypatch.setattr(llm, "plan_command", fake)
    api.login(b["manager"])
    created = api.post(f"/api/locations/{b['location'].pk}/assistant-commands", {"text": text})
    assert created.status_code == 201, created.json()
    assert services.run_command(created.json()["id"]) == "ready"
    return api.get(f"/api/assistant-commands/{created.json()['id']}").json(), seen


def next_period(b):
    """The manager asked for availability for the next period: the chat's agreements belong to it."""
    return SchedulePeriod.objects.create(
        location=b["location"],
        start=b["period"].end + timedelta(days=1),
        end=b["period"].end + timedelta(days=30),
        availability_requested_at=timezone.now(),
    )


def kinds(kind):
    return [n.user_id for n in Notification.objects.filter(kind=kind)]


class TestManagerChat:
    def test_waiting_reports_are_numbered_and_decided_from_the_chat(self, api, bakery, with_key, monkeypatch):
        b = bakery
        yesterday = b["today"] - timedelta(days=1)
        ola = b["shift"](b["ola"], yesterday)
        ewa = b["shift"](b["ewa"], b["today"])
        assert report(api, b, ola, "06:00", "15:00", "Dostawa").status_code == 201
        assert report(api, b, ewa, "06:00", "12:00", who=b["ewa"]).status_code == 201

        answer = manager_plan(
            hours_decisions=[llm.HoursDecision(report=1, approve=True), llm.HoursDecision(report=2, approve=False)]
        )
        body, seen = ask(api, b, monkeypatch, answer, text="Zatwierdź nadgodziny Oli, a Ewie odrzuć.")

        context = seen["context"]
        assert "Zgłoszenia innych godzin czekające na decyzję" in context
        assert f"1. Pracownik, {day_words(yesterday)}, 06:00–15:00 zamiast 06:00–14:00" in context
        assert "Powód: Dostawa." in context
        assert f"2. Ewa Nowak, {day_words(b['today'])}, 06:00–12:00 zamiast 06:00–14:00 (krócej o 2 h)" in context
        assert body["lines"] == [
            f"Zatwierdzę zgłoszenie: Pracownik, {day_words(yesterday)}, 06:00–15:00 zamiast 06:00–14:00 "
            "(nadgodziny: +1 h).",
            f"Odrzucę zgłoszenie: Ewa Nowak, {day_words(b['today'])}, 06:00–12:00 zamiast 06:00–14:00 (krócej o 2 h).",
        ]
        assert body["notes"] == [services.HOURS_NOTE]
        assert body["can_apply"] and body["has_hours"] and body["hours_only"]
        assert set(HoursChange.objects.values_list("status", flat=True)) == {"pending"}  # nothing before accepting

        applied = api.post(f"/api/assistant-commands/{body['id']}/apply")

        assert applied.status_code == 200 and applied.json()["status"] == "applied"
        assert applied.json()["notes"] == []  # "will save on acceptance" is over once it is accepted
        assert HoursChange.objects.get(employee=b["ola"]).status == "approved"
        assert HoursChange.objects.get(employee=b["ewa"]).status == "rejected"
        assert kinds("hours_approved") == [user_of(b["ola"]).pk] and kinds("hours_rejected") == [user_of(b["ewa"]).pk]
        assert hours_of(api, b, yesterday, "Pracownik")["total"] == 9

    def test_the_manager_sets_hours_and_it_still_works_once_the_period_is_published(
        self, api, bakery, with_key, monkeypatch
    ):
        b = bakery
        day = b["today"] - timedelta(days=1)  # it has started, so the difference counts
        b["shift"](b["ewa"], day)
        next_period(b)
        body, seen = ask(api, b, monkeypatch, manager_plan(hours_changes=[set_hours("Ewa", day, end="12:00")]))

        assert "Teraz: " in seen["context"] and "(brak)" in seen["context"].split("Zgłoszenia innych godzin")[1]
        assert body["lines"] == [
            f"Zmienię godziny: Ewa Nowak, {day_words(day)}, 06:00–12:00 zamiast 06:00–14:00 (krócej o 2 h)."
        ]
        assert body["hours_only"] and body["can_apply"]
        # The schedule of the agreements' period is published meanwhile: rules could not change, hours still can.
        AssistantRuleSet.objects.update(consumed_at=timezone.now())
        body = api.get(f"/api/assistant-commands/{body['id']}").json()
        assert body["consumed_at"] and body["can_apply"]

        applied = api.post(f"/api/assistant-commands/{body['id']}/apply")

        assert applied.status_code == 200, applied.json()
        change = HoursChange.objects.get()
        assert change.status == "approved" and change.by_manager and change.employee == b["ewa"]
        assert kinds("hours_set") == [user_of(b["ewa"]).pk]
        assert hours_of(api, b, day, "Ewa Nowak")["total"] == 6

        back, _ = ask(api, b, monkeypatch, manager_plan(hours_changes=[set_hours("Ewa", day, "06:00", "14:00")]))
        assert back["lines"] == [f"Przywrócę poprzednie godziny: Ewa Nowak, {day_words(day)}, 06:00–14:00."]
        assert back["notes"] == [services.HOURS_NOTE]
        assert api.post(f"/api/assistant-commands/{back['id']}/dismiss").json()["notes"] == []

    def test_a_plan_with_rules_and_hours_closes_with_its_period(self, api, bakery, with_key, monkeypatch):
        b = bakery
        b["shift"](b["ewa"], b["today"])
        next_period(b)
        apart = llm.NewInstruction(
            type="unikaj_osoby",
            person="Ewa",
            other_person="Pracownik",
            shift_type=None,
            avoid_shift_type=False,
            max_hours=None,
            min_days=None,
            shifts_per_day=None,
            max_shifts=None,
            hours_period="period",
            dates=[],
            weekdays=[],
            place=None,
        )
        answer = manager_plan(hours_changes=[set_hours("Ewa", b["today"], end="12:00")], new_instructions=[apart])
        body, _ = ask(api, b, monkeypatch, answer)
        assert body["can_apply"] and body["has_hours"] and not body["hours_only"]

        AssistantRuleSet.objects.update(consumed_at=timezone.now())

        body = api.get(f"/api/assistant-commands/{body['id']}").json()
        assert not body["can_apply"]
        assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 409
        assert not HoursChange.objects.exists()

    def test_a_change_over_a_waiting_report_says_so_and_replaces_it(self, api, bakery, with_key, monkeypatch):
        b = bakery
        day = b["today"] - timedelta(days=1)  # it has started, so the difference counts
        ola = b["shift"](b["ola"], day)
        assert report(api, b, ola, "06:00", "15:00").status_code == 201

        body, _ = ask(api, b, monkeypatch, manager_plan(hours_changes=[set_hours("Pracownik", day, "06:00", "14:30")]))

        assert body["lines"][0].endswith("Czekające zgłoszenie (06:00–15:00) przestanie czekać.")
        assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 200
        assert dict(HoursChange.objects.values_list("by_manager", "status")) == {False: "replaced", True: "approved"}

    def test_same_hours_change_nothing_and_unusable_parts_block_the_plan(self, api, bakery, with_key, monkeypatch):
        b = bakery
        b["shift"](b["ola"], b["today"])
        b["shift"](b["ewa"], b["today"])

        same, _ = ask(api, b, monkeypatch, manager_plan(hours_changes=[set_hours("Pracownik", b["today"], "06:00")]))
        assert same["lines"] == [] and not same["can_apply"]
        assert same["notes"] == [
            f"To już jest ustawione: godziny osoby Pracownik w {day_words(b['today'])} to 06:00–14:00."
        ]

        tomorrow = b["today"] + timedelta(days=1)
        blocked, _ = ask(
            api,
            b,
            monkeypatch,
            manager_plan(
                hours_changes=[
                    set_hours("Ewa", b["today"], end="12:00"),  # fine on its own
                    set_hours("Ewa", tomorrow, end="12:00"),
                    set_hours("Zenon", b["today"], end="12:00"),
                    set_hours("Pracownik", b["today"], "06:00", "07:00:00"),
                ],
                hours_decisions=[llm.HoursDecision(report=3, approve=True), llm.HoursDecision(report=4, approve=True)],
            ),
        )
        assert blocked["reply"] == services.BLOCKED_REPLY and blocked["lines"] == [] and not blocked["can_apply"]
        notes = " ".join(blocked["notes"])
        assert f"Ewa Nowak nie ma zmiany w {day_words(tomorrow)} w opublikowanym grafiku tego lokalu." in notes
        assert "Nie znalazłem w tym lokalu osoby „Zenon”." in notes
        assert "Godziny osoby Pracownik: nie rozumiem dnia albo godzin." in notes
        # Reports of another location (or made-up numbers) get one note that says where to decide them.
        assert notes.count("Nie znalazłem zgłoszenia godzin o tym numerze wśród zgłoszeń lokalu") == 1
        assert "Zgłoszenia innych lokali zatwierdzisz w czacie tamtego lokalu albo w „Godzinach”." in notes

    def test_overlapping_hours_are_refused_before_the_manager_accepts(self, api, bakery, with_key, monkeypatch):
        b = bakery
        b["shift"](b["ewa"], b["today"])
        b["shift"](b["ewa"], b["today"] + timedelta(days=1))

        # Into the next morning's shift.
        body, _ = ask(api, b, monkeypatch, manager_plan(hours_changes=[set_hours("Ewa", b["today"], "13:00", "07:00")]))

        assert not body["can_apply"]
        assert "Te godziny nachodzą na inną zmianę tej osoby" in " ".join(body["notes"])

    def test_the_plan_names_the_rules_the_hours_break(self, api, bakery, with_key, monkeypatch):
        """Accepting saves in spite of what the plan named; a problem that came later stops it."""
        b = bakery
        tomorrow, after = b["today"] + timedelta(days=1), b["today"] + timedelta(days=2)
        ewa = b["shift"](b["ewa"], tomorrow)
        RuleSetting.objects.create(
            location=b["location"], rule_code="min_rest_between_shifts", position=1, is_hard=True, params={"hours": 11}
        )
        late = manager_plan(hours_changes=[set_hours("Ewa", tomorrow, "15:00", "23:00")])
        unaware, _ = ask(api, b, monkeypatch, late)
        assert "przeszkód" not in unaware["lines"][0]
        b["shift"](b["ewa"], after)

        refused = api.post(f"/api/assistant-commands/{unaware['id']}/apply")
        assert refused.status_code == 409 and "Te godziny łamią zasady" in refused.json()["detail"]
        assert not HoursChange.objects.exists()

        body, _ = ask(api, b, monkeypatch, late)
        assert "Zapiszę to mimo przeszkód: " in body["lines"][0] and "7 h przerwy" in body["lines"][0]
        applied = api.post(f"/api/assistant-commands/{body['id']}/apply")

        assert applied.status_code == 200, applied.json()
        ewa.refresh_from_db()
        ewa.shift.refresh_from_db()
        assert ewa.forced and ewa.shift.start_at == at(tomorrow, 15) and ewa.shift.end_at == at(tomorrow, 23)

    def test_no_overtime_is_promised_for_a_shift_still_to_come(self, api, bakery, with_key, monkeypatch):
        b = bakery
        tomorrow, yesterday = b["today"] + timedelta(days=1), b["today"] - timedelta(days=1)
        b["shift"](b["ewa"], tomorrow)
        b["shift"](b["ewa"], yesterday)
        said = "Ewa będzie od 15:00 do 23:00 (dłużej o 2 h). Różnicę widać potem w „Godzinach”."

        plan = manager_plan(hours_changes=[set_hours("Ewa", tomorrow, "15:00", "23:00")], reply=said)
        ahead, _ = ask(api, b, monkeypatch, plan, text="Zmień Ewie jutro godziny na 15-23")
        plan = manager_plan(hours_changes=[set_hours("Ewa", yesterday, "06:00", "16:00")], reply=said)
        past, _ = ask(api, b, monkeypatch, plan, text="Ewa była wczoraj do 16")

        assert ahead["reply"] == "Ewa będzie od 15:00 do 23:00."
        assert past["reply"] == "Ewa będzie od 15:00 do 23:00. Różnicę widać potem w „Godzinach”."
        assert "(nadgodziny: +2 h)" in past["lines"][0] and "nadgodziny" not in ahead["lines"][0]

    def test_a_plan_that_went_stale_saves_nothing(self, api, bakery, with_key, monkeypatch):
        b = bakery
        ola = b["shift"](b["ola"], b["today"])
        b["shift"](b["ewa"], b["today"])
        sent = report(api, b, ola, "06:00", "15:00")
        answer = manager_plan(
            hours_decisions=[llm.HoursDecision(report=1, approve=True)],
            hours_changes=[set_hours("Ewa", b["today"], end="12:00")],
        )
        body, _ = ask(api, b, monkeypatch, answer)
        assert body["can_apply"] and len(body["lines"]) == 2
        api.login(user_of(b["ola"]))
        assert api.post(f"/api/hours-changes/{sent.json()['id']}/cancel").status_code == 200  # taken back meanwhile

        api.login(b["manager"])
        applied = api.post(f"/api/assistant-commands/{body['id']}/apply")

        assert applied.status_code == 409
        assert "Nic z tego planu się nie zapisało." in applied.json()["detail"]
        assert list(HoursChange.objects.values_list("status", flat=True)) == ["cancelled"]  # Ewa's hours neither
        assert not Notification.objects.filter(kind__in=["hours_approved", "hours_set"]).exists()
        assert AssistantCommand.objects.get(pk=body["id"]).status == AssistantCommand.Status.READY

    def test_a_plan_made_before_a_new_report_or_other_hours_saves_nothing(self, api, bakery, with_key, monkeypatch):
        b = bakery
        day = b["today"] - timedelta(days=1)  # it has started, so the difference counts
        ewa = b["shift"](b["ewa"], day)
        body, _ = ask(api, b, monkeypatch, manager_plan(hours_changes=[set_hours("Ewa", day, end="12:00")]))
        assert body["can_apply"]
        assert report(api, b, ewa, "06:00", "15:00", who=b["ewa"]).status_code == 201  # Ewa writes meanwhile

        api.login(b["manager"])
        applied = api.post(f"/api/assistant-commands/{body['id']}/apply")

        assert applied.status_code == 409
        assert applied.json()["detail"].startswith("Godziny tej zmiany zmieniły się od przygotowania propozycji.")
        assert list(HoursChange.objects.values_list("status", flat=True)) == ["pending"]  # her report still waits

        again, _ = ask(api, b, monkeypatch, manager_plan(hours_changes=[set_hours("Ewa", day, end="12:00")]))
        assert "Czekające zgłoszenie (06:00–15:00) przestanie czekać." in again["lines"][0]
        api.login(b["manager"])
        other = {"employee_id": str(b["ewa"].pk), "start_time": "06:00", "end_time": "13:00"}
        assert api.post(f"/api/assignments/{ewa.pk}/hours", other).status_code == 200  # the form meanwhile

        assert api.post(f"/api/assistant-commands/{again['id']}/apply").status_code == 409
        assert HoursChange.objects.get(status="approved").end_at == at(day, 13)

    def test_the_manager_tool_lists_waiting_reports(self, api, bakery):
        b = bakery
        ola = b["shift"](b["ola"], b["today"])
        b["shift"](b["ewa"], b["today"])
        assert report(api, b, ola, "06:00", "15:00", "Dostawa").status_code == 201

        box = tools.manager_toolbox(b["manager"], b["company"].pk, b["location"].pk)
        text, error = box.run("manager_hours_changes", {"date_from": None, "date_to": None, "person": "Pracownik"})

        assert not error and "+48" not in text
        data = json.loads(text)
        assert [(r["employee_name"], r["end_time"], r["reason"]) for r in data["pending"]] == [
            ("Pracownik", "15:00", "Dostawa")
        ]
        assert data["waiting"] == 1

    def test_all_waiting_reports_of_a_big_location_are_approved_with_one_command(
        self, api, bakery, with_key, monkeypatch
    ):
        """Live test, 28.11.2026: "zatwierdź wszystkie" with 17 reports hit the limit of 12 changes per command."""
        b = bakery
        for back in range(1, 8):
            for person in (b["ola"], b["ewa"]):
                assignment = b["shift"](person, b["today"] - timedelta(days=back))
                assert report(api, b, assignment, "06:00", "15:00", who=person).status_code == 201
        everything = [llm.HoursDecision(report=n, approve=True) for n in range(1, 15)]

        body, seen = ask(api, b, monkeypatch, manager_plan(hours_decisions=everything), text="Zatwierdź wszystkie.")

        assert "14. " in seen["context"] and len(body["lines"]) == 15 and body["can_apply"]
        # A long list that changes pay starts with its sum, so it is not accepted unread (Prelint on #96).
        assert body["lines"][0] == "Razem: zatwierdzę 14 zgłoszeń (nadgodziny +14 h)."
        assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 200
        assert set(HoursChange.objects.values_list("status", flat=True)) == {"approved"}
        too_many = [llm.HoursDecision(report=1, approve=True)] * (services.MAX_HOURS_DECISIONS + 1)
        body, _ = ask(api, b, monkeypatch, manager_plan(hours_decisions=too_many), text="Zatwierdź.")
        assert "Polecenie ma za dużo zmian. Podziel je na mniejsze części." in body["notes"]


def test_the_answer_schemas_carry_hours_and_null_means_unchanged():
    """On OpenRouter the answer is a tool call built from the models: the hours are in it, and a model that writes
    null for an hour that does not change is read as "unchanged", not refused."""
    employee = llm.answer_schema(llm.EmployeeReply)
    report_fields = employee["properties"]["hours_changes"]["items"]
    assert report_fields["required"] == ["date", "start_time", "end_time", "reason"]
    manager = llm.answer_schema(llm.CommandPlan)
    assert {"hours_changes", "hours_decisions"} <= set(manager["required"])

    raw = json.dumps(
        {
            "topic": "app",
            "answer": "",
            "preferences": [],
            "leave_to_manager": False,
            "replaces_request": None,
            "hours_changes": [{"date": "2026-11-21", "start_time": None, "end_time": "11:00", "reason": None}],
        }
    )
    [item] = llm.parse_answer(raw, llm.EmployeeReply, employee).hours_changes
    assert (item.start_time, item.end_time, item.reason) == ("", "11:00", "")


class TestWhichShift:
    """ "Dopisz Ewie pół godziny, bo została dłużej": the app asks which shift, the model does not guess one."""

    TEXT = "Chcę dopisać pół godziny pracy Ewie, bo została dłużej."

    @pytest.fixture
    def b(self, bakery, with_key, monkeypatch):
        # Noon in Warsaw: the shift of today has started, whenever the tests run.
        noon = at(bakery["today"], 12)
        monkeypatch.setattr("apps.assistant.which_shift.timezone.now", lambda: noon)
        return bakery

    def unknown(self, person="Ewa", **times):
        return llm.HoursSet(person=person, date="", **{"start_time": "", "end_time": "", "reason": "", **times})

    def test_the_last_shifts_are_shown_and_the_answer_makes_the_plan(self, api, b, monkeypatch):
        yesterday, before = (b["today"] - timedelta(days=n) for n in (1, 3))
        b["shift"](b["ewa"], yesterday)
        b["shift"](b["ewa"], before, (14, 0), (22, 0))
        b["shift"](b["ewa"], b["today"] - timedelta(days=20))  # too long ago
        b["shift"](b["ewa"], b["today"] + timedelta(days=1))  # not yet

        body, _ = ask(api, b, monkeypatch, manager_plan(reply="Dopiszę to.", hours_changes=[self.unknown()]), self.TEXT)

        assert body["question"] == (
            "Której zmiany to dotyczy? Napisz dzień. Ostatnie zmiany: Ewa Nowak: "
            f"{day_words(yesterday)}, 06:00–14:00; {day_words(before)}, 14:00–22:00."
        )
        assert not body["can_apply"] and body["lines"] == [] and body["notes"] == []

        # "tej drugiej": no day in the words, but the app's own question named it.
        done, _ = ask(
            api,
            b,
            monkeypatch,
            manager_plan(hours_changes=[set_hours("Ewa", before, end="22:30")]),
            "tej drugiej",
        )
        assert done["can_apply"] and "14:00–22:30" in done["lines"][0]

    def test_a_day_the_model_guessed_is_not_taken(self, api, b, monkeypatch):
        for n in (0, 1):
            b["shift"](b["ewa"], b["today"] - timedelta(days=n))

        guess = manager_plan(hours_changes=[set_hours("Ewa", b["today"], end="14:30")])
        body, _ = ask(api, b, monkeypatch, guess, self.TEXT)
        assert body["question"].startswith("Której zmiany to dotyczy?") and not body["can_apply"]

    @pytest.mark.parametrize("words", ["dziś", "we wtorek", "31 grudnia", "28.12", "na ostatniej zmianie"])
    def test_a_day_in_the_message_needs_no_question(self, api, b, monkeypatch, words):
        for n in (0, 1):
            b["shift"](b["ewa"], b["today"] - timedelta(days=n))

        given = manager_plan(hours_changes=[set_hours("Ewa", b["today"], end="14:30")])
        body, _ = ask(api, b, monkeypatch, given, f"Dopisz Ewie pół godziny {words}.")
        assert body["question"] is None and body["can_apply"]

    def test_the_only_recent_shift_is_taken(self, api, b, monkeypatch):
        b["shift"](b["ewa"], b["today"] - timedelta(days=2))

        given = manager_plan(hours_changes=[self.unknown(end_time="14:30")])
        body, _ = ask(api, b, monkeypatch, given, "Ewa została do 14:30.")
        assert body["can_apply"] and day_words(b["today"] - timedelta(days=2)) in body["lines"][0]

        without_hours, _ = ask(api, b, monkeypatch, manager_plan(hours_changes=[self.unknown()]), self.TEXT)
        assert without_hours["question"] == (
            f"Czy chodzi o tę zmianę: Ewa Nowak, {day_words(b['today'] - timedelta(days=2))}, 06:00–14:00?"
        )

    def test_nobody_worked_lately(self, api, b, monkeypatch):
        body, _ = ask(api, b, monkeypatch, manager_plan(hours_changes=[self.unknown()]), self.TEXT)

        assert body["question"] is None and not body["can_apply"]
        assert "nie ma zmiany z ostatnich 14 dni" in body["notes"][0]
