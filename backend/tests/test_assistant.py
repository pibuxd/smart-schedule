"""Stage 10: the assistant reads employees' requests and the manager's commands (with a fake API client)."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from threading import Barrier
from uuid import uuid4

import httpx2
import pytest
from anthropic import Anthropic, DefaultHttpxClient
from django.db import connections
from django.test import Client
from django.utils import timezone
from procrastinate.contrib.django.models import ProcrastinateJob

from apps.accounts.models import User
from apps.assistant import llm, readings, services
from apps.assistant.models import AssistantCommand, AssistantRuleSet, ManagerInstruction
from apps.availability.models import TextRequest
from apps.notifications.models import Notification
from apps.notifications.services import notification_text
from apps.rules.models import RuleSetting
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion, Shift
from apps.scheduling.problem_builder import build_problem
from apps.staffing.models import EmployeeProfile, ShiftType
from apps.tenancy.models import LocationGroup, Membership
from tests.conftest import next_phone


def add_worker(shop, first_name, last_name=""):
    user = User.objects.create_user(next_phone(), first_name=first_name, last_name=last_name)
    membership = Membership.objects.create(company=shop["company"], user=user)
    profile = EmployeeProfile.objects.create(membership=membership, home_location=shop["location"])
    profile.positions.add(shop["position"])
    return profile


@pytest.fixture
def shop(make_company, subscribe):
    data = make_company("Złoty Kłos")
    subscribe(data["company"])
    data["worker"].first_name = "Anna"
    data["worker"].save()
    data["employee"].positions.add(data["position"])
    data["kasia"] = add_worker(data, "Kasia")
    today = timezone.localdate()
    start = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
    end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    data["period"] = SchedulePeriod.objects.create(
        location=data["location"], start=start, end=end, availability_requested_at=timezone.now()
    )
    return data


@pytest.fixture
def with_key(settings):
    settings.OPENROUTER_API_KEY = "test-key"


def reading(**changes) -> llm.EmployeeReply:
    """The assistant's answer to one employee message with one preference (old-style keywords still work:
    scope="out_of_scope" is an unrelated message, type="inne" is left to the manager)."""
    reply = {
        "topic": "unrelated" if changes.pop("scope", "rules") == "out_of_scope" else "app",
        "answer": changes.pop("answer", ""),
        "leave_to_manager": changes.pop("leave_to_manager", False),
        "replaces_request": changes.pop("replaces_request", None),
    }
    changes.pop("summary", None)  # the app writes the summary itself
    values = {
        "type": "wolne_dni",
        "person": None,
        "shift_type": None,
        "avoid_shift_type": False,
        "max_hours": None,
        "max_shifts": None,
        "hours_period": "period",
        "min_days": None,
        "shifts_per_day": None,
        "dates": [],
        "weekdays": [5],
        "cannot": False,
        "level": "wazne",
        "confidence": 0.9,
    }
    values.update(changes)
    if reply["topic"] == "unrelated":
        preferences = []
    elif values["type"] == "inne":
        preferences, reply["leave_to_manager"] = [], True
    else:
        preferences = [llm.Preference(**values)]
    return llm.EmployeeReply(preferences=preferences, **reply)


def question(answer: str = "Masz zmianę w sobotę 21.11, 6:00–14:00.") -> llm.EmployeeReply:
    return llm.EmployeeReply(topic="app", answer=answer, preferences=[], leave_to_manager=False, replaces_request=None)


def plan(**changes) -> llm.CommandPlan:
    changes.pop("informational", None)
    values = {
        "topic": "unrelated" if changes.pop("scope", "rules") == "out_of_scope" else "app",
        "reply": "Gotowe.",
        "question": None,
        "rule_changes": [],
        "new_instructions": [],
        "remove_instructions": [],
    }
    return llm.CommandPlan(**{**values, **changes})


def instruction(**changes) -> llm.NewInstruction:
    values = {
        "type": "unikaj_osoby",
        "person": "Anna",
        "other_person": "Kasia" if changes.get("type", "unikaj_osoby") in ("unikaj_osoby", "preferuj_osobe") else None,
        "shift_type": None,
        "avoid_shift_type": False,
        "max_hours": None,
        "min_days": None,
        "shifts_per_day": None,
        "max_shifts": None,
        "hours_period": "period",
        "dates": [],
        "weekdays": [],
        "place": 1,
    }
    return llm.NewInstruction(**{**values, **changes})


def rule_change(code, **changes) -> llm.RuleChange:
    values = {
        "enabled": None,
        "no_exceptions": None,
        "number": None,
        "position": None,
        "shift_type": None,
        "place": None,
    }
    return llm.RuleChange(code=code, **{**values, **changes})


def send_request(api, shop, text="Wolałabym nie pracować w piątki."):
    return api.post(
        "/api/me/requests",
        {"company_id": str(shop["company"].pk), "period_id": str(shop["period"].pk), "text": text},
    )


# ----------------------------------------------------------------- employee requests


class TestRequests:
    def test_without_a_key_the_request_goes_to_the_manager_as_written(self, api, shop):
        api.login(shop["worker"])
        body = send_request(api, shop).json()
        assert body["status"] == "needs_manager" and body["summary"] is None
        assert not ProcrastinateJob.objects.filter(task_name="assistant.interpret_text_request").exists()
        built = build_problem([shop["period"]])
        assert [r.type for r in built.problem.requests] == ["other"]  # left to the manager, not scored

    def test_the_screen_is_told_when_the_assistant_reads_requests(self, api, shop, settings):
        api.login(shop["worker"])
        url = f"/api/me/availability?company_id={shop['company'].pk}"
        assert api.get(url).json()["period"]["assistant_reads"] is False
        settings.OPENROUTER_API_KEY = "test-key"
        assert api.get(url).json()["period"]["assistant_reads"] is True
        settings.OPENROUTER_API_KEY, settings.ANTHROPIC_API_KEY = "", "test-key"
        assert api.get(url).json()["period"]["assistant_reads"] is True

    def test_with_a_key_the_request_is_saved_and_queued_together(self, api, shop, with_key):
        api.login(shop["worker"])
        body = send_request(api, shop).json()
        assert body["status"] == "new"
        job = ProcrastinateJob.objects.get(task_name="assistant.interpret_text_request")
        assert job.queue_name == "assistant" and job.args["request_id"] == body["id"]

    def test_understood_request_reaches_the_generator(self, api, shop, with_key, monkeypatch):
        seen = {}

        def fake(text, context, toolbox=None):
            seen.update(text=text, context=context)
            return reading()

        monkeypatch.setattr(llm, "read_request", fake)
        api.login(shop["worker"])
        request_id = send_request(api, shop).json()["id"]
        assert services.interpret_request(request_id) == "interpreted"

        # Only the text, the period and first names of this location are sent: no surnames, phones or own name.
        assert seen["text"] == "Wolałabym nie pracować w piątki."
        assert "Kasia" in seen["context"] and "Anna" not in seen["context"] and "+48" not in seen["context"]
        [mine] = api.get(f"/api/me/requests?company_id={shop['company'].pk}&period_id={shop['period'].pk}").json()
        assert mine["status"] == "interpreted" and mine["summary"] == "Wolne w piątki."
        [request] = build_problem([shop["period"]]).problem.requests
        assert request.type == "days_off" and request.level == "wazne"
        assert request.dates and all(d.weekday() == 4 for d in request.dates)
        api.login(shop["manager"])
        [listed] = api.get(f"/api/periods/{shop['period'].pk}/requests").json()
        assert listed["summary"] == "Wolne w piątki."

    def test_a_request_for_a_month_without_a_period_is_read_for_that_month(self, api, shop, with_key, monkeypatch):
        seen = {}

        def fake(text, context, toolbox=None):
            seen["context"] = context
            return reading()

        monkeypatch.setattr(llm, "read_request", fake)
        first = (shop["period"].end + timedelta(days=1)).replace(day=1)
        api.login(shop["worker"])
        body = {"company_id": str(shop["company"].pk), "month": str(first), "text": "Wolne w piątki."}
        request_id = api.post("/api/me/requests", body).json()["id"]
        assert services.interpret_request(request_id) == "interpreted"
        last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        assert f"od {first.isoformat()} do {last.isoformat()}" in seen["context"]
        assert "Kasia" in seen["context"]  # the person's own location

    # A doubtful reading and an unknown person or shift are asked about first (tests/test_assistant_questions.py).
    @pytest.mark.parametrize(
        "answer",
        [
            reading(type="inne", weekdays=[]),
            reading(weekdays=[], dates=["2020-01-01"]),  # outside the period
        ],
    )
    def test_unsure_or_unusable_reading_goes_to_the_manager_without_interpretation(
        self, api, shop, with_key, monkeypatch, answer
    ):
        monkeypatch.setattr(llm, "read_request", lambda text, context, toolbox=None: answer)
        api.login(shop["worker"])
        request_id = send_request(api, shop).json()["id"]
        assert services.interpret_request(request_id) == "needs_manager"
        row = TextRequest.objects.get(pk=request_id)
        assert row.interpretation is None

    def test_wish_to_work_one_of_two_days_or_two_shifts_reaches_the_generator(self, api, shop, with_key, monkeypatch):
        start = shop["period"].start
        days = [(start + timedelta(days=11)).isoformat(), (start + timedelta(days=12)).isoformat()]
        answer = reading(type="chce_pracowac", weekdays=[], dates=days, min_days=1, summary="Praca 12 albo 13.")
        monkeypatch.setattr(llm, "read_request", lambda text, context, toolbox=None: answer)
        api.login(shop["worker"])
        request_id = send_request(api, shop, "chce albo 12stego albo 13stego").json()["id"]
        assert services.interpret_request(request_id) == "interpreted"
        [request] = build_problem([shop["period"]]).problem.requests
        assert (request.type, request.min_days, request.shifts_per_day) == ("want_work", 1, 1)
        assert sorted(d.isoformat() for d in request.dates) == days

        two = reading(type="chce_pracowac", weekdays=[], dates=days[:1], shifts_per_day=2, summary="Dwie zmiany.")
        monkeypatch.setattr(llm, "read_request", lambda text, context, toolbox=None: two)
        request_id = send_request(api, shop, "21 stycznia dwie zmiany pod rząd").json()["id"]
        assert services.interpret_request(request_id) == "interpreted"
        wish = next(r for r in build_problem([shop["period"]]).problem.requests if r.id == request_id)
        assert (wish.type, wish.min_days, wish.shifts_per_day) == ("want_work", None, 2)

    def test_not_together_on_closing_and_three_nights_a_week_reach_the_generator(
        self, api, shop, with_key, monkeypatch
    ):
        """Piotr's test, 20.11: Natalia's "Nie stawiajcie mnie z Zuzanną na zamknięciu" read as a general ban, and
        Roman's "nie więcej niż trzy nocki w tygodniu" was not understood at all."""
        closing = ShiftType.objects.create(
            location=shop["location"], name="Zamknięcie", start_time=time(14), end_time=time(22), is_closing=True
        )
        night = ShiftType.objects.create(location=shop["location"], name="Nocna", start_time=time(22), end_time=time(6))
        api.login(shop["worker"])
        not_on_closing = reading(type="unikaj_osoby", person="Kasia", shift_type="Zamknięcie", weekdays=[])
        monkeypatch.setattr(llm, "read_request", lambda text, context, toolbox=None: not_on_closing)
        first = send_request(api, shop, "Nie stawiajcie mnie z Kasią na zamknięciu, obie jesteśmy nowe").json()["id"]
        assert services.interpret_request(first) == "interpreted"
        assert TextRequest.objects.get(pk=first).interpretation["summary"] == (
            "Ty i Kasia: nie razem na zmianie „Zamknięcie”."
        )
        nights = reading(type="limit_zmian", shift_type="Nocna", max_shifts=3, hours_period="week", weekdays=[])
        monkeypatch.setattr(llm, "read_request", lambda text, context, toolbox=None: nights)
        second = send_request(api, shop, "Mogę brać nocki, ale nie więcej niż trzy w tygodniu.").json()["id"]
        assert services.interpret_request(second) == "interpreted"
        assert TextRequest.objects.get(pk=second).interpretation["summary"] == (
            "Najwyżej 3 zmiany „Nocna” w każdym tygodniu."
        )
        requests = {r.id: r for r in build_problem([shop["period"]]).problem.requests}
        avoid = requests[first]
        assert (avoid.type, avoid.subject_employee, avoid.shift_type) == (
            "avoid_person",
            str(shop["kasia"].pk),
            str(closing.pk),
        )
        cap = requests[second]
        assert (cap.type, cap.max_shifts, cap.shift_type, cap.weekly_hours) == (
            "shifts_limit",
            3,
            str(night.pk),
            True,
        )

    def test_hours_to_work_in_each_week_reach_the_generator(self, api, shop, with_key, monkeypatch):
        """Piotr, 26.11: "w pierwszym tygodniu chce 30 godzin wyrobić a w drugim 10 i najlepiej pod koniec tyg" went
        to the manager as text, because there were only limits ("najwyżej"), no number of hours to work."""
        start = shop["period"].start
        monday = start + timedelta(days=-start.weekday() % 7)
        weeks = [[monday + timedelta(days=7 * n + d) for d in range(7)] for n in range(2)]
        first = reading(
            type="cel_godzin",
            target_hours=30,
            hours_period="week",
            dates=[d.isoformat() for d in weeks[0]],
            weekdays=[],
            prefer_weekdays=[4, 5, 6, 7],
        ).preferences[0]
        second = first.model_copy(update={"target_hours": 10, "dates": [d.isoformat() for d in weeks[1]]})
        unsaid = llm.EmployeeReply(topic="app", answer="", preferences=[first, second], leave_to_manager=False)
        about = [p.model_copy(update={"hours_meaning": "about"}) for p in (first, second)]
        answers = [unsaid, unsaid.model_copy(update={"preferences": about, "answers_question": 1})]
        monkeypatch.setattr(llm, "read_request", lambda text, context, toolbox=None: answers.pop(0))
        api.login(shop["worker"])
        text = "w pierwszym tygodniu chce 30 godzin wyrobić a w drugim 10 i najlepiej pod koniec tyg"
        asked_id = send_request(api, shop, text).json()["id"]
        # Neither "około" nor "co najmniej": the app asks (Piotr, 26.11.2026), and nothing is saved yet.
        assert services.interpret_request(asked_id) == "answered"
        asked = TextRequest.objects.get(pk=asked_id)
        assert asked.question.startswith("Chodzi o około 30 i 10 godz., czy o co najmniej tyle")
        assert build_problem([shop["period"]]).problem.requests == ()
        request_id = send_request(api, shop, "około").json()["id"]
        assert services.interpret_request(request_id) == "interpreted"

        def span(days):
            return f"{days[0].day}.{days[0].month:02d}–{days[-1].day}.{days[-1].month:02d}"

        late = "najlepiej od czwartku do niedzieli"
        row = TextRequest.objects.get(pk=request_id)
        assert row.interpretation["summary"] == (
            f"Około 30 godz. w tygodniu {span(weeks[0])}, {late}; około 10 godz. w tygodniu {span(weeks[1])}, {late}."
        )
        assert row.lasting is False  # concrete weeks belong to this month
        requests = {r.id: r for r in build_problem([shop["period"]]).problem.requests}
        thirty, ten = requests[request_id], requests[f"{request_id}:2"]
        assert (thirty.type, thirty.target_hours, thirty.weekly_hours, sorted(thirty.dates)) == (
            "hours_target",
            30,
            True,
            weeks[0],
        )
        assert (ten.type, ten.target_hours, sorted(ten.dates)) == ("hours_target", 10, weeks[1])
        assert not thirty.at_least and not ten.at_least  # "wyrobić 30" is about 30
        assert {d.weekday() for d in thirty.preferred_dates} == {3, 4, 5, 6}
        assert all(shop["period"].start <= d <= shop["period"].end for d in thirty.preferred_dates)

    def test_manager_sees_why_a_request_was_not_read_and_can_hand_it_over_again(self, api, shop, settings, monkeypatch):
        api.login(shop["worker"])
        request_id = send_request(api, shop).json()["id"]  # no key yet
        api.login(shop["manager"])
        url = f"/api/periods/{shop['period'].pk}/requests"
        [listed] = api.get(url).json()
        assert (listed["unread_reason"], listed["can_reread"]) == ("off", False)  # still no key
        assert api.post(f"/api/requests/{request_id}/reread").status_code == 409

        settings.ANTHROPIC_API_KEY = "test-key"
        [listed] = api.get(url).json()
        assert listed["can_reread"] is True
        body = api.post(f"/api/requests/{request_id}/reread").json()
        assert (body["status"], body["unread_reason"], body["can_reread"]) == ("new", "", False)
        # The employee wrote it when only the manager read requests: they are told it went to the assistant.
        told = Notification.objects.get(user=shop["worker"], kind="request_to_assistant")
        assert "asystentowi AI" in notification_text(told.kind, told.payload)
        assert ProcrastinateJob.objects.filter(task_name="assistant.interpret_text_request").count() == 1
        monkeypatch.setattr(llm, "read_request", lambda text, context, toolbox=None: reading(type="inne", weekdays=[]))
        assert services.interpret_request(request_id) == "needs_manager"
        [listed] = api.get(url).json()
        assert (listed["unread_reason"], listed["can_reread"]) == ("unsure", False)  # it did read it

    def test_only_a_manager_of_the_location_hands_a_request_over(self, api, shop, make_company, with_key):
        api.login(shop["worker"])
        request_id = send_request(api, shop).json()["id"]
        TextRequest.objects.filter(pk=request_id).update(status="needs_manager", unread_reason="off")
        assert api.post(f"/api/requests/{request_id}/reread").status_code == 403
        api.login(make_company("Inna")["manager"])
        assert api.post(f"/api/requests/{request_id}/reread").status_code == 404

    def test_a_failed_call_leaves_the_request_to_the_manager(self, api, shop, with_key, monkeypatch):
        def broken(text, context, toolbox=None):
            raise llm.AssistantError("connection")

        monkeypatch.setattr(llm, "read_request", broken)
        api.login(shop["worker"])
        request_id = send_request(api, shop).json()["id"]
        assert services.interpret_request(request_id) == "needs_manager"
        assert services.interpret_request(request_id) == "skipped"  # a second run does nothing

    def test_person_and_shift_names_become_ids(self, api, shop, with_key, monkeypatch):
        answer = reading(type="unikaj_osoby", person="kasia", weekdays=[], summary="Bez zmian z Kasią.")
        monkeypatch.setattr(llm, "read_request", lambda text, context, toolbox=None: answer)
        api.login(shop["worker"])
        request_id = send_request(api, shop, "Nie chcę zmian z Kasią").json()["id"]
        services.interpret_request(request_id)
        data = TextRequest.objects.get(pk=request_id).interpretation
        assert data["subject_employee"] == str(shop["kasia"].pk) and data["type"] == "unikaj_osoby"

    def test_employee_says_it_was_misunderstood_or_rewrites(self, api, shop, with_key, monkeypatch):
        monkeypatch.setattr(llm, "read_request", lambda text, context, toolbox=None: reading())
        api.login(shop["worker"])
        request_id = send_request(api, shop).json()["id"]
        services.interpret_request(request_id)

        body = api.patch(f"/api/me/requests/{request_id}", {"understood": False}).json()
        assert body["status"] == "needs_manager" and body["summary"] is None
        assert TextRequest.objects.get(pk=request_id).employee_corrected is True

        body = api.patch(f"/api/me/requests/{request_id}", {"text": "Wolałabym wolne w soboty."}).json()
        assert body["status"] == "new" and body["text"] == "Wolałabym wolne w soboty."
        jobs = ProcrastinateJob.objects.filter(task_name="assistant.interpret_text_request")
        assert jobs.count() == 2
        # The job of the old wording does nothing; the new one reads the new text.
        assert services.interpret_request(request_id, text="Wolałabym nie pracować w piątki.") == "skipped"
        assert services.interpret_request(request_id, text="Wolałabym wolne w soboty.") == "interpreted"

    def test_cannot_change_a_colleagues_request_or_another_companys(self, api, shop, make_company):
        theirs = TextRequest.objects.create(employee=shop["kasia"], period=shop["period"], text="x")
        api.login(shop["worker"])
        assert api.patch(f"/api/me/requests/{theirs.pk}", {"understood": False}).status_code == 404
        other = make_company("Inna")
        api.login(other["worker"])
        assert api.patch(f"/api/me/requests/{theirs.pk}", {"understood": False}).status_code == 404

    def test_no_limit_of_requests_by_default(self, api, shop, settings):
        assert settings.TEXT_REQUESTS_PER_PERIOD == 0
        api.login(shop["worker"])
        assert {send_request(api, shop, f"Prośba {n}").status_code for n in range(12)} == {201}

    def test_limit_of_requests_per_period(self, api, shop, settings):
        settings.TEXT_REQUESTS_PER_PERIOD = 2
        api.login(shop["worker"])
        assert send_request(api, shop).status_code == 201
        assert send_request(api, shop).status_code == 201
        assert send_request(api, shop).status_code == 400


# ----------------------------------------------------------------- manager commands


def command(api, shop, text="Anna i Kasia nie mogą pracować razem."):
    return api.post(f"/api/locations/{shop['location'].pk}/assistant-commands", {"text": text})


def run(api, shop, monkeypatch, answer, text="Anna i Kasia nie mogą pracować razem."):
    monkeypatch.setattr(llm, "plan_command", lambda text, context, toolbox=None: answer)
    created = command(api, shop, text).json()
    assert services.run_command(created["id"]) == "ready"
    return api.get(f"/api/assistant-commands/{created['id']}").json()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("role", ["worker", "manager"])
def test_concurrent_chat_retries_create_one_message_and_job(api, shop, with_key, role):
    api.login(shop[role])
    payload = {"text": "Moja wiadomość", "client_message_id": str(uuid4())}
    if role == "worker":
        route = "/api/me/requests"
        payload.update(company_id=str(shop["company"].pk), period_id=str(shop["period"].pk))
        task = "assistant.interpret_text_request"
    else:
        route = f"/api/locations/{shop['location'].pk}/assistant-commands"
        task = "assistant.plan_assistant_command"
    barrier = Barrier(2)

    def send():
        client = Client()
        client.cookies.update(api.client.cookies)
        try:
            barrier.wait(timeout=10)
            response = client.post(route, payload, content_type="application/json")
            assert response.status_code == 201
            return response.json()["id"]
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, retry = [pool.submit(send) for _ in range(2)]
        message_id = first.result()
        assert retry.result() == message_id
    assert api.post(route, payload).json()["id"] == message_id
    jobs = ProcrastinateJob.objects.filter(task_name=task)
    assert jobs.count() == 1
    assert api.post(route, {**payload, "client_message_id": str(uuid4())}).json()["id"] != message_id
    assert jobs.count() == 2


class TestCommands:
    def test_without_a_key_the_assistant_is_off(self, api, shop):
        api.login(shop["manager"])
        response = command(api, shop)
        assert response.status_code == 201 and response.json()["status"] == "unavailable"
        assert api.get(f"/api/locations/{shop['location'].pk}/instructions").json()["assistant_enabled"] is False
        assert not ProcrastinateJob.objects.filter(task_name="assistant.plan_assistant_command").exists()

    def test_command_is_saved_and_queued_together(self, api, shop, with_key):
        api.login(shop["manager"])
        body = command(api, shop).json()
        assert body["status"] == "queued" and body["can_apply"] is False
        job = ProcrastinateJob.objects.get(task_name="assistant.plan_assistant_command")
        assert job.queue_name == "assistant" and job.args == {"command_id": body["id"]}

    def test_plan_changes_nothing_until_accepted(self, api, shop, with_key, monkeypatch):
        api.login(shop["manager"])
        body = run(api, shop, monkeypatch, plan(new_instructions=[instruction()]))
        assert body["status"] == "ready" and body["can_apply"] is True
        assert body["lines"] == ["Nowe polecenie: Anna i Kasia: osobno, nie na tej samej zmianie."]
        assert ManagerInstruction.objects.count() == 0

        applied = api.post(f"/api/assistant-commands/{body['id']}/apply")
        assert applied.status_code == 200 and applied.json()["status"] == "applied"
        row = ManagerInstruction.objects.get()
        assert row.employee == shop["employee"] and row.data["subject_employee"] == str(shop["kasia"].pk)
        assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 409  # only once

        listed = api.get(f"/api/locations/{shop['location'].pk}/instructions").json()
        assert [i["text"] for i in listed["items"]] == ["Anna i Kasia: osobno, nie na tej samej zmianie"]
        [request] = build_problem([shop["period"]]).problem.requests
        assert request.by_manager and request.rank == 1 and request.type == "avoid_person"

    def test_queued_appends_use_the_order_of_acceptance(self, api, shop, with_key, monkeypatch):
        api.login(shop["manager"])
        ids = [
            run(
                api,
                shop,
                monkeypatch,
                plan(new_instructions=[instruction(person=name, type="limit_godzin", max_hours=16, place=None)]),
            )["id"]
            for name in ("Anna", "Kasia")
        ]
        for pk in reversed(ids):
            assert api.post(f"/api/assistant-commands/{pk}/apply").status_code == 200
        assert list(ManagerInstruction.objects.order_by("position").values_list("employee_id", flat=True)) == [
            shop["kasia"].pk,
            shop["employee"].pk,
        ]

    def test_changing_one_rule_preserves_other_inherited_settings(self, api, shop, with_key, monkeypatch):
        api.login(shop["manager"])
        location = shop["location"]
        group = LocationGroup.objects.create(company=shop["company"], name="Grupa")
        location.group = group
        location.save()
        for rank, code in enumerate(("min_rest_between_shifts", "target_hours", "max_consecutive_days"), 1):
            RuleSetting.objects.create(group=group, rule_code=code, position=rank)
        RuleSetting.objects.create(location=location, rule_code="fair_weekends", position=1)
        for place in (None, 1):
            answer = plan(rule_changes=[rule_change("max_consecutive_days", number=4, place=place)])
            cmd = run(api, shop, monkeypatch, answer)
            assert api.post(f"/api/assistant-commands/{cmd['id']}/apply").status_code == 200
            items = api.get(f"/api/scopes/location/{location.pk}/rules").json()["items"]
            assert {i["code"] for i in items if i["source"] == "group"} == {
                "min_rest_between_shifts",
                "target_hours",
                "max_consecutive_days",
            }
            scoped = AssistantRuleSet.objects.get(period=shop["period"]).rules
            assert next(i for i in scoped if i["code"] == "max_consecutive_days")["params"]["days"] == 4
            if place:
                assert scoped[0]["code"] == "max_consecutive_days"
        RuleSetting.objects.filter(group=group, rule_code="min_rest_between_shifts").update(params={"hours": 18})
        items = api.get(f"/api/scopes/location/{location.pk}/rules").json()["items"]
        assert next(i for i in items if i["code"] == "min_rest_between_shifts")["params"]["hours"] == 18

    def test_weekly_limit_preview_uses_actual_assignments_and_changes_nothing_before_apply(
        self, api, shop, with_key, monkeypatch
    ):
        api.login(shop["manager"])
        period = shop["period"]
        version = ScheduleVersion.objects.create(
            period=period, number=1, status=ScheduleVersion.Status.PUBLISHED, published_at=timezone.now()
        )
        ScheduleVersion.objects.create(period=period, number=2)

        morning = ShiftType.objects.get(location=shop["location"])
        dates = [period.start + timedelta(days=d) for d in (0, 7, 14, 21)]
        for day in dates:
            start = timezone.make_aware(datetime.combine(day, time(6)))
            shift = Shift.objects.create(
                location=shop["location"],
                position=shop["position"],
                shift_type=morning,
                version=version,
                slot_key=f"{day}/{morning.pk}/{shop['position'].pk}/1",
                date=day,
                start_at=start,
                end_at=start + timedelta(hours=8),
            )
            Assignment.objects.create(shift=shift, employee=shop["employee"])
        answer = plan(
            new_instructions=[instruction(type="limit_godzin", max_hours=16, dates=[d.isoformat() for d in dates])]
        )
        body = run(api, shop, monkeypatch, answer, "Anna ma pracować najwyżej 16 godzin w każdym tygodniu.")
        assert "w każdym tygodniu" in body["lines"][0] and "100%" in body["effects"][0]
        assert "wersja 1, opublikowany" in body["effects"][0]
        assert not ManagerInstruction.objects.exists()
        assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 200
        assert build_problem([period]).problem.requests[0].weekly_hours
        removal = run(api, shop, monkeypatch, plan(remove_instructions=[1]))
        assert "Usuwane" in removal["effects"][0] and "100%" in removal["effects"][0]

    def test_dismissed_plan_changes_nothing(self, api, shop, with_key, monkeypatch):
        api.login(shop["manager"])
        body = run(api, shop, monkeypatch, plan(new_instructions=[instruction()]))
        assert api.post(f"/api/assistant-commands/{body['id']}/dismiss").json()["status"] == "dismissed"
        assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 409
        assert ManagerInstruction.objects.count() == 0

    def test_rule_changes_go_through_the_rule_list(self, api, shop, with_key, monkeypatch):
        RuleSetting.objects.create(location=shop["location"], rule_code="fair_weekends", position=1)
        api.login(shop["manager"])
        answer = plan(
            rule_changes=[
                rule_change("max_shifts_per_week", enabled=True, number=4, place=1),
                rule_change("fair_weekends", enabled=False),
            ]
        )
        body = run(api, shop, monkeypatch, answer, "Najwyżej 4 zmiany w tygodniu, to najważniejsze.")
        assert body["lines"] == [
            "Zasada „Zmiany w tygodniu”: włączę, liczba zmian: 4, miejsce 1 na liście zasad.",
            "Zasada „Równy podział weekendów”: wyłączę.",
        ]
        # Where the change goes and that a rule with exceptions is no promise (said by the app, not the model).
        assert body["notes"] == [services.RULES_GO_TO_AGREEMENTS + services.SOFT_RULES_NOTE]
        assert "„Ustaleniach”" in body["notes"][0] and "może ją złamać" in body["notes"][0]
        assert RuleSetting.objects.filter(location=shop["location"], rule_code="max_shifts_per_week").count() == 0

        assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 200
        first = RuleSetting.objects.get(location=shop["location"], position=1)
        assert first.rule_code == "fair_weekends" and first.enabled
        items = AssistantRuleSet.objects.get(period=shop["period"]).rules
        assert items[0]["code"] == "max_shifts_per_week"
        assert next(i for i in items if i["code"] == "fair_weekends")["enabled"] is False

    def test_importance_is_a_place_and_no_exceptions_get_a_warning(self, api, shop, with_key, monkeypatch):
        api.login(shop["manager"])
        answer = plan(
            rule_changes=[
                rule_change(code, enabled=True, no_exceptions=True)
                for code in ("min_rest_between_shifts", "max_consecutive_days", "max_hours_per_day")
            ]
        )
        body = run(api, shop, monkeypatch, answer, "Wszystko jest bardzo ważne i bez wyjątków!")
        assert any("Będziesz mieć 3 zasady „bez wyjątków”" in note for note in body["notes"])

    def test_unknown_names_are_dropped_not_guessed(self, api, shop, with_key, monkeypatch):
        api.login(shop["manager"])
        answer = plan(
            new_instructions=[
                instruction(person="Zenon"),
                instruction(type="typ_zmiany", other_person=None, shift_type="Nocna"),
                instruction(type="wolne_dni", other_person=None),  # no days
            ]
        )
        body = run(api, shop, monkeypatch, answer)
        assert body["lines"] == [] and body["can_apply"] is False and len(body["notes"]) == 3

    def test_a_command_waits_for_an_availability_request_when_no_period_is_open(self, api, shop, with_key, monkeypatch):
        shop["period"].availability_requested_at = None
        shop["period"].save()
        later = (shop["period"].end + timedelta(days=1) + timedelta(days=40)).replace(day=1)
        seen = {}

        def answer(text, context, toolbox=None):
            seen["context"] = context
            day = later.replace(day=12).isoformat()
            return plan(new_instructions=[instruction(type="wolne_dni", other_person=None, dates=[day])])

        monkeypatch.setattr(llm, "plan_command", answer)
        api.login(shop["manager"])
        created = command(api, shop, "Anna ma wolne 12 dnia tamtego miesiąca.").json()
        assert services.run_command(created["id"]) == "ready"
        assert f"od {shop['period'].start.isoformat()} do {shop['period'].end.isoformat()}" in seen["context"]
        assert "Ustalenia na okres: czekają na prośbę o dyspozycje" in seen["context"]
        body = api.get(f"/api/assistant-commands/{created['id']}").json()
        assert (
            "Polecenie o osobie „Anna” zadziała, gdy poprosisz o dyspozycje na te dni. "
            "Do tego czasu nie zmienia żadnego grafiku."
        ) in body["notes"]
        assert api.post(f"/api/assistant-commands/{created['id']}/apply").status_code == 200

        assert not build_problem([shop["period"]]).problem.requests  # not this period
        end = (later + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        new_period = SchedulePeriod.objects.create(location=shop["location"], start=later, end=end)
        assert not build_problem([new_period]).problem.requests
        assert api.post(f"/api/periods/{new_period.pk}/ask-availability").status_code == 200
        [request] = build_problem([new_period]).problem.requests
        assert request.by_manager and request.dates == {later.replace(day=12)}

    def test_a_command_about_days_outside_the_agreements_period_is_blocked(self, api, shop, with_key, monkeypatch):
        far = (timezone.localdate() + timedelta(days=400)).isoformat()
        api.login(shop["manager"])
        answer = plan(new_instructions=[instruction(type="wolne_dni", other_person=None, dates=[far])])
        body = run(api, shop, monkeypatch, answer)
        assert body["lines"] == [] and body["can_apply"] is False
        [note] = body["notes"]
        assert note.startswith("Polecenie o osobie „Anna” dotyczy dni spoza okresu ustaleń")
        assert "Nie zmieniłoby żadnego grafiku" in note and body["reply"] == services.BLOCKED_REPLY

    def test_days_partly_outside_the_agreements_period_are_trimmed(self, api, shop, with_key, monkeypatch):
        start = shop["period"].start
        api.login(shop["manager"])
        days = [(start - timedelta(days=1)).isoformat(), start.isoformat()]
        answer = plan(new_instructions=[instruction(type="wolne_dni", other_person=None, dates=days)])
        body = run(api, shop, monkeypatch, answer)
        assert body["can_apply"] is True and body["reply"] == "Gotowe."
        assert any("pominąłem dni spoza okresu ustaleń" in note for note in body["notes"])
        assert body["lines"] == [f"Nowe polecenie: Anna: wolne {start.day}.{start.month:02d}."]

    def test_a_question_is_shown_when_the_command_is_unclear(self, api, shop, with_key, monkeypatch):
        api.login(shop["manager"])
        body = run(api, shop, monkeypatch, plan(reply="Nie wiem, o kogo chodzi.", question="Która Anna?"))
        assert body["question"] == "Która Anna?" and body["can_apply"] is False

    def test_a_failed_call_is_reported(self, api, shop, with_key, monkeypatch):
        def broken(text, context, toolbox=None):
            raise llm.AssistantError("rate limit")

        monkeypatch.setattr(llm, "plan_command", broken)
        api.login(shop["manager"])
        created = command(api, shop).json()
        assert services.run_command(created["id"]) == "failed"
        assert services.run_command(created["id"]) == "skipped"
        assert api.get(f"/api/assistant-commands/{created['id']}").json()["status"] == "failed"

    def test_not_together_on_one_shift_and_a_shift_count_limit_become_instructions(
        self, api, shop, with_key, monkeypatch
    ):
        api.login(shop["manager"])
        morning = ShiftType.objects.get(location=shop["location"])
        answer = plan(
            new_instructions=[
                instruction(shift_type=morning.name),
                instruction(
                    person="Kasia",
                    type="limit_zmian",
                    other_person=None,
                    shift_type=morning.name,
                    max_shifts=2,
                    hours_period="week",
                    place=2,
                ),
            ]
        )
        body = run(api, shop, monkeypatch, answer, "Anna i Kasia nie razem rano; Kasia najwyżej 2 ranne w tygodniu.")
        api.post(f"/api/assistant-commands/{body['id']}/apply")
        items = api.get(f"/api/locations/{shop['location'].pk}/instructions").json()["items"]
        assert [i["text"] for i in items] == [
            "Anna i Kasia: nie razem na zmianie „Ranna”",
            "Kasia: najwyżej 2 zmiany „Ranna” w każdym tygodniu",
        ]
        avoid, cap = build_problem([shop["period"]]).problem.requests
        assert (avoid.type, avoid.shift_type, avoid.by_manager) == ("avoid_person", str(morning.pk), True)
        assert (cap.type, cap.max_shifts, cap.weekly_hours, cap.shift_type) == (
            "shifts_limit",
            2,
            True,
            str(morning.pk),
        )

    def test_hours_to_work_each_week_become_an_instruction(self, api, shop, with_key, monkeypatch):
        api.login(shop["manager"])
        answer = plan(
            new_instructions=[
                instruction(
                    person="Kasia",
                    type="cel_godzin",
                    target_hours=20,
                    hours_period="period",
                    prefer_weekdays=[6, 7],
                    at_least=True,
                    place=None,
                )
            ]
        )
        text = "Kasia ma mieć co najmniej 20 godzin w tygodniu, najlepiej w weekendy."
        body = run(api, shop, monkeypatch, answer, text)
        api.post(f"/api/assistant-commands/{body['id']}/apply")
        items = api.get(f"/api/locations/{shop['location'].pk}/instructions").json()["items"]
        # The unit the model dropped comes back from the text.
        assert [i["text"] for i in items] == ["Kasia: co najmniej 20 godz. w każdym tygodniu, najlepiej w weekendy"]
        [target] = build_problem([shop["period"]]).problem.requests
        assert (target.type, target.target_hours, target.weekly_hours, target.by_manager, target.at_least) == (
            "hours_target",
            20,
            True,
            True,
            True,
        )
        assert target.preferred_dates and {d.weekday() for d in target.preferred_dates} == {5, 6}

    def test_instructions_have_an_order_and_can_be_removed(self, api, shop, with_key, monkeypatch):
        api.login(shop["manager"])
        morning = ShiftType.objects.get(location=shop["location"])
        first = run(api, shop, monkeypatch, plan(new_instructions=[instruction()]))
        api.post(f"/api/assistant-commands/{first['id']}/apply")
        answer = plan(
            new_instructions=[
                instruction(person="Kasia", type="typ_zmiany", other_person=None, shift_type=morning.name)
            ]
        )
        second = run(api, shop, monkeypatch, answer, "Kasia tylko rano, to ważniejsze.")
        api.post(f"/api/assistant-commands/{second['id']}/apply")
        url = f"/api/locations/{shop['location'].pk}/instructions"
        items = api.get(url).json()["items"]
        assert [i["text"] for i in items] == [
            "Kasia: tylko zmiana „Ranna”",
            "Anna i Kasia: osobno, nie na tej samej zmianie",
        ]
        assert [r.rank for r in build_problem([shop["period"]]).problem.requests] == [1, 2]

        order = {"ids": [items[1]["id"], items[0]["id"]]}
        swapped = api.client.put(f"{url}/order", order, content_type="application/json")
        assert [i["id"] for i in swapped.json()["items"]] == order["ids"]
        bad = api.client.put(f"{url}/order", {"ids": order["ids"][:1]}, content_type="application/json")
        assert bad.status_code == 400

        assert api.client.delete(f"/api/instructions/{items[0]['id']}").status_code == 204
        assert [r.position for r in ManagerInstruction.objects.all()] == [1]

        # The assistant can remove one by its number on the list.
        third = run(api, shop, monkeypatch, plan(remove_instructions=[1]), "Usuń polecenie o Annie.")
        assert third["lines"] == ["Usunę polecenie: Anna i Kasia: osobno, nie na tej samej zmianie."]
        api.post(f"/api/assistant-commands/{third['id']}/apply")
        assert ManagerInstruction.objects.count() == 0

    def test_shift_with_free_hours_and_unexpected_errors_never_leave_a_command_waiting(
        self, api, shop, with_key, monkeypatch
    ):
        ShiftType.objects.create(location=shop["location"], name="Dostawy", kind=ShiftType.Kind.FLEXIBLE)
        seen = {}

        def fake(text, context, toolbox=None):
            seen["context"] = context
            return plan()

        monkeypatch.setattr(llm, "plan_command", fake)
        api.login(shop["manager"])
        assert services.run_command(command(api, shop).json()["id"]) == "ready"
        assert "Dostawy (dowolne godziny)" in seen["context"]

        def crash(text, context, toolbox=None):
            raise ValueError("boom")

        monkeypatch.setattr(llm, "plan_command", crash)
        assert services.run_command(command(api, shop).json()["id"]) == "failed"
        monkeypatch.setattr(llm, "read_request", crash)
        api.login(shop["worker"])
        assert services.interpret_request(send_request(api, shop).json()["id"]) == "needs_manager"

    def test_no_monthly_limit_by_default(self, api, shop, with_key, settings):
        assert settings.ASSISTANT_COMMANDS_MONTHLY_LIMIT == 0
        api.login(shop["manager"])
        assert {command(api, shop).status_code for _ in range(3)} == {201}

    def test_monthly_limit(self, api, shop, with_key, settings):
        settings.ASSISTANT_COMMANDS_MONTHLY_LIMIT = 1
        api.login(shop["manager"])
        assert command(api, shop).status_code == 201
        assert command(api, shop).status_code == 429

    def test_read_only_company_cannot_use_the_assistant(self, api, shop, subscribe):
        subscribe(shop["company"], days=-1)
        api.login(shop["manager"])
        assert command(api, shop).status_code == 402

    def test_employees_and_other_companies_are_kept_out(self, api, shop, make_company, with_key, monkeypatch):
        api.login(shop["manager"])
        body = run(api, shop, monkeypatch, plan(new_instructions=[instruction()]))
        api.post(f"/api/assistant-commands/{body['id']}/apply")
        row = ManagerInstruction.objects.get()
        location = shop["location"].pk
        order = {"ids": [str(row.pk)]}

        def attempts():
            return [
                command(api, shop).status_code,
                api.get(f"/api/assistant-commands/{body['id']}").status_code,
                api.post(f"/api/assistant-commands/{body['id']}/apply").status_code,
                api.post(f"/api/assistant-commands/{body['id']}/dismiss").status_code,
                api.get(f"/api/locations/{location}/instructions").status_code,
                api.client.put(
                    f"/api/locations/{location}/instructions/order", order, content_type="application/json"
                ).status_code,
                api.client.delete(f"/api/instructions/{row.pk}").status_code,
            ]

        api.login(shop["worker"])
        assert set(attempts()) == {403}
        api.login(make_company("Inna")["manager"])
        assert set(attempts()) == {404}
        assert ManagerInstruction.objects.count() == 1 and AssistantCommand.objects.count() == 1


# ----------------------------------------------------------------- small pieces


def test_labels_are_full_names_and_tell_namesakes_apart():
    """Piotr, 28.11.2026: always the whole name. With initials the model could not tell "Anna K." from
    "Anna K. (2)" in a hotel of 150 people."""
    people = [
        ("1", "Anna", "Kowalska"),
        ("2", "Anna", "Nowak"),
        ("3", "Ewa", ""),
        ("4", "Anna", "Kot"),
        ("5", "anna", "kowalska"),
    ]
    assert readings.labels(people) == {
        "Anna Kot": "4",
        "Anna Kowalska": "1",
        "anna kowalska (2)": "5",
        "Anna Nowak": "2",
        "Ewa": "3",
    }


def test_a_name_finds_the_one_person_it_can_mean():
    people = readings.labels(
        [("1", "Anna", "Kowalska"), ("2", "Anna", "Kamińska"), ("3", "Tomasz", "Nowak"), ("4", "Ewa", "Lis-Nowak")]
    )
    found = {
        name: readings.find_person(name, people)
        for name in (
            "Anna Kowalska",
            "anna kowalska",
            "Kowalska",
            "Kowalska Anna",
            "Anna Kow.",
            "Tomasz",
            "Tomasz N.",
            "Nowak",
            "Lis",
            "Anna",
            "Anna K.",
            "Tomek",
            "Jan",
            "",
        )
    }
    assert found == {
        "Anna Kowalska": "1",
        "anna kowalska": "1",
        "Kowalska": "1",
        "Kowalska Anna": "1",
        "Anna Kow.": None,  # not a word of the name, nor its first letter
        "Tomasz": "3",
        "Tomasz N.": "3",
        "Nowak": None,  # Tomasz Nowak or Ewa Lis-Nowak
        "Lis": "4",
        "Anna": None,  # two people: the app asks
        "Anna K.": None,
        "Tomek": None,  # nicknames are the model's job
        "Jan": None,
        "": None,
    }
    assert readings.candidates("Anna K.", people) == ["Anna Kamińska", "Anna Kowalska"]


def test_past_dates_make_an_instruction_inactive():
    today = timezone.localdate()
    assert readings.is_over({"dates": [str(today - timedelta(days=1))]}, today)
    assert not readings.is_over({"dates": [str(today)]}, today)
    assert not readings.is_over({"weekdays": [0], "dates": [str(today - timedelta(days=1))]}, today)


def test_the_sdk_call_sends_a_schema_and_reads_the_structured_answer(settings, monkeypatch):
    """The real SDK code path against a fake HTTP transport: no network, no real key."""
    settings.ANTHROPIC_API_KEY = "test-key"
    sent = {}
    answer = reading().model_dump()

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.update(json.loads(request.content))
        return httpx2.Response(
            200,
            json={
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": settings.ANTHROPIC_MODEL,
                "content": [{"type": "text", "text": json.dumps(answer)}],
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 10, "output_tokens": 10},
            },
        )

    client = Anthropic(api_key="test-key", http_client=DefaultHttpxClient(transport=httpx2.MockTransport(handler)))
    monkeypatch.setattr(llm, "anthropic_client", lambda: client)

    result = llm.read_request("Wolałabym nie pracować w piątki.", "Okres grafiku: …")

    assert result == reading()
    assert sent["model"] == settings.ANTHROPIC_MODEL
    assert sent["output_config"]["format"]["type"] == "json_schema"
    assert "Wolałabym nie pracować w piątki." in sent["messages"][0]["content"]


def test_a_refusal_or_cut_off_answer_is_an_error(settings, monkeypatch):
    settings.ANTHROPIC_API_KEY = "test-key"

    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            200,
            json={
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": settings.ANTHROPIC_MODEL,
                "content": [],
                "stop_reason": "refusal",
                "stop_sequence": None,
                "usage": {"input_tokens": 10, "output_tokens": 0},
            },
        )

    client = Anthropic(api_key="test-key", http_client=DefaultHttpxClient(transport=httpx2.MockTransport(handler)))
    monkeypatch.setattr(llm, "anthropic_client", lambda: client)
    with pytest.raises(llm.AssistantError):
        llm.plan_command("x", "y")


# ----------------------------------------------------------------- list of misses (superadmin)


class TestMisses:
    def test_unusable_answers_and_errors_are_kept_and_exported(self, api, shop, with_key, monkeypatch):
        import csv
        import io

        from django.core.management import call_command

        api.login(shop["worker"])
        # A doubtful reading is first confirmed with the person; still doubtful after that, the manager reads it.
        first = send_request(api, shop, "coś niejasnego").json()["id"]
        monkeypatch.setattr(llm, "read_request", lambda text, context, toolbox=None: reading(confidence=0.2))
        services.interpret_request(first)
        assert TextRequest.objects.get(pk=first).question.startswith("Czy dobrze rozumiem")
        doubtful = reading(confidence=0.2).model_copy(update={"answers_question": 1})
        monkeypatch.setattr(llm, "read_request", lambda text, context, toolbox=None: doubtful)
        for text in ("chyba tak", "może", "nie wiem"):  # asked up to three times in a row
            unsure = send_request(api, shop, text).json()["id"]
            services.interpret_request(unsure)
        row = TextRequest.objects.get(pk=unsure)
        assert row.unread_reason == "unsure" and row.assistant_answer["why"] == "pewność 0.20"
        assert row.assistant_answer["preferences"][0]["type"] == "wolne_dni"

        def broken(text, context, toolbox=None):
            raise llm.AssistantError("rate limit")

        failed = send_request(api, shop, "prośba przy błędzie").json()["id"]
        monkeypatch.setattr(llm, "read_request", broken)
        services.interpret_request(failed)
        assert TextRequest.objects.get(pk=failed).assistant_answer == {"error": "rate limit"}

        understood = send_request(api, shop, "Wolałabym nie pracować w piątki.").json()["id"]
        monkeypatch.setattr(llm, "read_request", lambda text, context, toolbox=None: reading())
        services.interpret_request(understood)
        assert TextRequest.objects.get(pk=understood).assistant_answer is None

        api.login(shop["manager"])
        asked = command(api, shop, "zrób coś").json()["id"]
        monkeypatch.setattr(llm, "plan_command", lambda text, context, toolbox=None: plan(question="Co dokładnie?"))
        services.run_command(asked)
        assert AssistantCommand.objects.get(pk=asked).assistant_answer["question"] == "Co dokładnie?"

        out = io.StringIO()
        call_command("assistant_misses", stdout=out)
        rows = list(csv.DictReader(io.StringIO(out.getvalue())))
        assert {(r["kind"], r["text"], r["reason"]) for r in rows} == {
            (
                "request",
                " | ".join(
                    [
                        *(
                            f"{text} | pytanie: Czy dobrze rozumiem: wolne w piątki? Odpisz „tak” albo napisz, co "
                            "poprawić."
                            for text in ("coś niejasnego", "chyba tak", "może")
                        ),
                        "odpowiedź: nie wiem",
                    ]
                ),
                "unsure",
            ),
            ("request", "prośba przy błędzie", "failed"),
            ("command", "zrób coś", "question"),
        }
        assert "pewność 0.20" in next(r for r in rows if r["text"].endswith("odpowiedź: nie wiem"))["assistant_answer"]
