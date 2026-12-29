# ruff: noqa: F811  (the `bakery` fixture is imported from test_worktime)
"""An employee's "wezmę zmianę Ewy w piątek": the assistant shows the given-away shift with "Weź zmianę", the person
takes it with that button (docs/plan.md 80)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.assistant import llm, takeover
from apps.availability.models import AvailabilityDay, TextRequest
from apps.marketplace import services as marketplace
from apps.marketplace.models import ShiftClaim, ShiftOffer
from apps.staffing.models import Position
from tests.test_assistant_giveaway import read_again
from tests.test_assistant_giveaway import with_key as with_key
from tests.test_assistant_hours import day_words, write
from tests.test_worktime import at, bakery, user_of  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


def reply(*shifts, answer="", **fields) -> llm.EmployeeReply:
    values = {"preferences": [], "leave_to_manager": False, "replaces_request": None, "hours_changes": []}
    take = [llm.ShiftToTake(date=str(day), start_time=start) for day, start in shifts]
    return llm.EmployeeReply(topic="app", answer=answer, take_shift=take, **{**values, **fields})


def given_away(b, day, start=(6, 0), end=(14, 0), who="ewa", **more) -> ShiftOffer:
    return ShiftOffer.objects.create(assignment=b["shift"](b[who], day, start, end, **more), offered_by=b[who])


def test_a_shift_from_the_chat_is_taken_only_with_the_button(api, bakery, with_key, monkeypatch):
    b = bakery
    day = b["today"] + timedelta(days=2)
    offer = given_away(b, day)

    said = "Jasne. Biorę dla Ciebie tę zmianę. Kierownik dostanie powiadomienie."
    row, _ = write(api, b, monkeypatch, reply((day, ""), answer=said), text="Wezmę zmianę Ewy pojutrze.")

    assert not ShiftClaim.objects.exists()
    assert row["status"] == "answered" and row["reply"] == f"Jasne. {takeover.READY_ONE}"
    [card] = row["take_shifts"]
    assert card["offer_id"] == str(offer.pk) and card["status"] is None and card["at_once"] is False
    assert (card["date"], card["start_time"], card["end_time"]) == (str(day), "06:00", "14:00")
    assert card["offered_by_name"] == "Ewa Nowak" and row["give_away"] == []

    assert api.post(f"/api/offers/{offer.pk}/claim").status_code == 201
    assert read_again(api, b, row)["take_shifts"][0]["status"] == "waiting"
    marketplace.approve_claim(ShiftClaim.objects.get(), b["manager"])
    assert read_again(api, b, row)["take_shifts"][0]["status"] == "mine"


def test_the_card_says_what_became_of_it(api, bakery, with_key, monkeypatch):
    b = bakery
    days = [b["today"] + timedelta(days=n) for n in (2, 3, 4)]
    refused, ended, _started = (given_away(b, day) for day in days)
    row, _ = write(api, b, monkeypatch, reply(*((day, "") for day in days)))
    assert row["reply"] == takeover.READY_MANY and len(row["take_shifts"]) == 3

    marketplace.reject_claim(marketplace.claim_offer(refused, b["ola"]), b["manager"])
    marketplace.cancel_offer(ended, b["ewa"])
    monkeypatch.setattr(timezone, "now", lambda: at(days[2], 7))

    assert [c["status"] for c in read_again(api, b, row)["take_shifts"]] == ["rejected", "gone", "started"]


def test_where_nobody_has_to_approve(api, bakery, with_key, monkeypatch):
    b = bakery
    day = b["today"] + timedelta(days=2)
    b["location"].handover_without_approval = True
    b["location"].save()
    given_away(b, day)
    row, _ = write(api, b, monkeypatch, reply((day, "06:00")))
    assert row["take_shifts"][0]["at_once"] is True


def test_two_offers_on_one_day_are_both_shown_unless_the_hour_is_named(api, bakery, with_key, monkeypatch):
    b = bakery
    day = b["today"] + timedelta(days=2)
    given_away(b, day, (6, 0), (10, 0))
    given_away(b, day, (14, 0), (20, 0))
    both, _ = write(api, b, monkeypatch, reply((day, "")))
    one, _ = write(api, b, monkeypatch, reply((day, "14:00")))
    none, _ = write(api, b, monkeypatch, reply((day, "8:00")))
    assert [card["start_time"] for card in both["take_shifts"]] == ["06:00", "14:00"]
    assert [card["start_time"] for card in one["take_shifts"]] == ["14:00"]
    assert none["take_shifts"] == [] and "Do wzięcia jest wtedy 6:00–10:00 i 14:00–20:00." in none["reply"]


def test_what_cannot_be_taken_is_explained(api, bakery, with_key, monkeypatch):
    b = bakery
    nobody, busy, waiting = (b["today"] + timedelta(days=n) for n in (1, 2, 3))
    given_away(b, busy)
    AvailabilityDay.objects.create(employee=b["ola"], date=busy, state="cannot")
    marketplace.claim_offer(given_away(b, waiting), b["ola"])

    said = "Przygotowałem te zmiany do wzięcia."
    row, _ = write(api, b, monkeypatch, reply((nobody, ""), (busy, ""), (waiting, ""), answer=said))

    assert row["take_shifts"] == [] and "Przygotowałem" not in row["reply"] and row["status"] == "answered"
    assert f"{day_words(nobody)} nikt nie oddaje zmiany" in row["reply"]
    assert f"{day_words(busy)} 6:00–14:00 nie możesz wziąć" in row["reply"] and "„nie mogę”" in row["reply"]
    assert f"{day_words(waiting)} 6:00–14:00 już chcesz wziąć" in row["reply"]


def test_shifts_of_another_position_and_other_companies_are_not_told(api, bakery, make_company, with_key, monkeypatch):
    b = bakery
    day = b["today"] + timedelta(days=2)
    baker = Position.objects.create(location=b["location"], name="Piekarz")
    given_away(b, day, position=baker)
    row, _ = write(api, b, monkeypatch, reply((day, "")))
    assert row["take_shifts"] == [] and "nikt nie oddaje zmiany" in row["reply"]


def test_a_changed_message_forgets_its_cards(api, bakery, with_key, monkeypatch):
    b = bakery
    day = b["today"] + timedelta(days=2)
    given_away(b, day)
    row, _ = write(api, b, monkeypatch, reply((day, "")))
    changed = api.patch(f"/api/me/requests/{row['id']}", {"text": "Wolę ranne zmiany."})
    assert changed.json()["take_shifts"] == [] and TextRequest.objects.get().cards is None


def test_giving_one_away_and_taking_another(api, bakery, with_key, monkeypatch):
    b = bakery
    mine, theirs = b["today"] + timedelta(days=2), b["today"] + timedelta(days=3)
    b["shift"](b["ola"], mine)
    given_away(b, theirs)
    both = reply((theirs, ""), give_away=[llm.ShiftToGive(date=str(mine), start_time="")])
    row, _ = write(api, b, monkeypatch, both, text="Oddaj moją zmianę, a wezmę zmianę Ewy.")
    assert len(row["give_away"]) == len(row["take_shifts"]) == 1
    assert "nadal Twoja" in row["reply"] and takeover.READY_ONE in row["reply"]
