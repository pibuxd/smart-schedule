# ruff: noqa: F811  (the `bakery` fixture is imported from test_worktime)
"""An employee's "oddaj moją zmianę w piątek": the assistant shows the shift with "Oddaj zmianę", the person gives it
away with that button (docs/plan.md 78)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.assistant import giveaway, llm, services
from apps.availability.models import TextRequest
from apps.marketplace.models import ShiftOffer
from apps.notifications.models import Notification
from apps.scheduling.models import ScheduleVersion
from tests.test_assistant_hours import day_words, write
from tests.test_worktime import at, bakery, user_of  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


@pytest.fixture
def with_key(settings):
    settings.OPENROUTER_API_KEY = "test-key"


def reply(*shifts, answer="", **fields) -> llm.EmployeeReply:
    values = {"preferences": [], "leave_to_manager": False, "replaces_request": None, "hours_changes": []}
    give = [llm.ShiftToGive(date=str(day), start_time=start) for day, start in shifts]
    return llm.EmployeeReply(topic="app", answer=answer, give_away=give, **{**values, **fields})


def read_again(api, b, row) -> dict:
    month = b["today"].replace(day=1)
    listed = api.get(f"/api/me/requests?company_id={b['company'].pk}&month={month}").json()
    return next(r for r in listed if r["id"] == row["id"])


def test_a_shift_from_the_chat_is_given_away_only_with_the_button(api, bakery, with_key, monkeypatch):
    b = bakery
    day = b["today"] + timedelta(days=2)
    shift = b["shift"](b["ola"], day)

    row, _ = write(
        api,
        b,
        monkeypatch,
        reply((day, ""), answer="Jasne. Oddałem Twoją zmianę. Osoby z lokalu dostaną powiadomienie."),
        text="Oddaj moją zmianę pojutrze.",
    )

    # Nothing has happened yet, and the words do not say it has.
    assert not ShiftOffer.objects.exists() and not Notification.objects.exists()
    assert row["status"] == "answered" and row["reply"] == f"Jasne. {giveaway.READY_ONE}"
    [card] = row["give_away"]
    assert card["assignment_id"] == str(shift.pk) and card["status"] is None and card["at_once"] is False
    assert (card["date"], card["start_time"], card["end_time"]) == (str(day), "06:00", "14:00")

    assert api.post(f"/api/me/shifts/{card['assignment_id']}/offer").status_code == 201

    offer = ShiftOffer.objects.get()
    assert offer.assignment_id == shift.pk and offer.offered_by_id == b["ola"].pk
    assert read_again(api, b, row)["give_away"][0]["status"] == "open"
    assert api.post(f"/api/offers/{offer.pk}/cancel").status_code == 200
    assert read_again(api, b, row)["give_away"][0]["status"] is None  # the person may change their mind again


def test_the_card_says_what_became_of_the_shift(api, bakery, with_key, monkeypatch):
    b = bakery
    day = b["today"] + timedelta(days=2)
    shift = b["shift"](b["ola"], day)
    b["location"].handover_without_approval = True
    b["location"].save()
    row, _ = write(api, b, monkeypatch, reply((day, "06:00")))
    assert row["give_away"][0]["at_once"] is True
    api.post(f"/api/me/shifts/{shift.pk}/offer")

    api.login(user_of(b["ewa"]))
    assert api.post(f"/api/offers/{ShiftOffer.objects.get().pk}/claim").status_code in (200, 201)

    api.login(user_of(b["ola"]))
    [card] = read_again(api, b, row)["give_away"]
    assert card["status"] == "given" and card["assignment_id"] is None


def test_a_shift_that_left_the_schedule_or_started_cannot_be_given_away(api, bakery, with_key, monkeypatch):
    b = bakery
    first, second = b["today"] + timedelta(days=2), b["today"] + timedelta(days=3)
    gone = b["shift"](b["ola"], first)
    b["shift"](b["ola"], second)
    row, _ = write(api, b, monkeypatch, reply((first, ""), (second, "")))
    assert row["reply"] == giveaway.READY_MANY and len(row["give_away"]) == 2

    gone.employee = b["ewa"]  # the manager changed the schedule
    gone.save()
    monkeypatch.setattr(timezone, "now", lambda: at(second, 7))

    assert [card["status"] for card in read_again(api, b, row)["give_away"]] == ["gone", "started"]


def test_two_shifts_on_one_day_are_both_shown_unless_the_hour_is_named(api, bakery, with_key, monkeypatch):
    b = bakery
    day = b["today"] + timedelta(days=2)
    b["shift"](b["ola"], day, (6, 0), (10, 0))
    b["shift"](b["ola"], day, (14, 0), (20, 0))

    both, _ = write(api, b, monkeypatch, reply((day, "")))
    one, _ = write(api, b, monkeypatch, reply((day, "14:00")))
    none, _ = write(api, b, monkeypatch, reply((day, "8:00")))

    assert [card["start_time"] for card in both["give_away"]] == ["06:00", "14:00"]
    assert [card["start_time"] for card in one["give_away"]] == ["14:00"]
    assert none["give_away"] == []
    assert "Nie masz zmiany od 8:00" in none["reply"] and "Masz wtedy 6:00–10:00 i 14:00–20:00." in none["reply"]


def test_what_cannot_be_given_away_is_explained(api, bakery, with_key, monkeypatch):
    b = bakery
    past, free = b["today"] - timedelta(days=1), b["today"] + timedelta(days=1)
    offered, others = b["today"] + timedelta(days=2), b["today"] + timedelta(days=3)
    b["shift"](b["ola"], past)
    ShiftOffer.objects.create(assignment=b["shift"](b["ola"], offered), offered_by=b["ola"])
    b["shift"](b["ewa"], others)  # somebody else's shift

    row, _ = write(
        api, b, monkeypatch, reply((past, ""), (free, ""), (offered, ""), answer="Przygotowałem oddanie tych zmian.")
    )
    theirs, _ = write(api, b, monkeypatch, reply((others, "")))

    assert row["status"] == "answered" and row["give_away"] == [] and theirs["give_away"] == []
    assert "Przygotowałem" not in row["reply"] and "nadal" not in row["reply"]
    assert f"{day_words(past)} 6:00–14:00 już się zaczęła" in row["reply"]
    assert f"Nie widzę Twojej zmiany w{'e' if free.weekday() == 1 else ''} {day_words(free)}" in row["reply"]
    assert f"{day_words(offered)} 6:00–14:00 już oddajesz" in row["reply"]
    assert "Nie widzę Twojej zmiany" in theirs["reply"] and services.NOT_UNDERSTOOD_REPLY not in theirs["reply"]


def test_a_shift_of_a_draft_is_not_known_to_the_employee(api, bakery, with_key, monkeypatch):
    b = bakery
    day = b["today"] + timedelta(days=2)
    draft = ScheduleVersion.objects.create(period=b["period"], number=2)
    b["shift"](b["ola"], day, version=draft)

    row, _ = write(api, b, monkeypatch, reply((day, "")))

    assert row["give_away"] == [] and "w opublikowanym grafiku" in row["reply"]


def test_other_wishes_of_the_message_are_saved_too(api, bakery, with_key, monkeypatch):
    b = bakery
    day = b["today"] + timedelta(days=2)
    b["shift"](b["ola"], day)
    wish = llm.Preference(
        type="wolne_dni",
        person=None,
        dates=[],
        weekdays=[5],
        shift_type=None,
        avoid_shift_type=False,
        max_hours=None,
        max_shifts=None,
        hours_period="period",
        min_days=None,
        shifts_per_day=None,
        lasting=True,  # this month's schedule is out already
        level="wazne",
        confidence=0.9,
    )

    row, _ = write(
        api, b, monkeypatch, reply((day, ""), preferences=[wish]), text="Oddaj zmianę. Na stałe wolne piątki."
    )

    saved = TextRequest.objects.get()
    assert saved.status != TextRequest.Status.ANSWERED and len(row["give_away"]) == 1
    assert giveaway.READY_ONE in row["reply"]


def test_a_rewritten_message_forgets_the_old_card(api, bakery, with_key, monkeypatch):
    b = bakery
    day = b["today"] + timedelta(days=2)
    b["shift"](b["ola"], day)
    row, _ = write(api, b, monkeypatch, reply((day, "")))

    changed = api.patch(f"/api/me/requests/{row['id']}", {"text": "Jednak przyjdę."})

    assert changed.status_code == 200, changed.json()
    assert changed.json()["give_away"] == [] and TextRequest.objects.get().cards is None


def test_a_complaint_about_the_manager_keeps_no_card(api, bakery, with_key, monkeypatch):
    b = bakery
    day = b["today"] + timedelta(days=2)
    b["shift"](b["ola"], day)

    row, _ = write(api, b, monkeypatch, reply((day, ""), answer="Nie przekazuję tej wiadomości kierownikowi."))

    assert row["give_away"] == [] and services.COMPLAINT_NOTE in row["reply"]


def test_somebody_ill_reads_to_call_the_manager_above_the_card(api, bakery, with_key, monkeypatch):
    b = bakery
    day = b["today"] + timedelta(days=2)
    b["shift"](b["ola"], day)
    row, _ = write(api, b, monkeypatch, reply((day, "")), text="Jestem chora, nie przyjdę pojutrze.")
    assert row["reply"] == f"{giveaway.CALL} {giveaway.READY_ONE}" and len(row["give_away"]) == 1
