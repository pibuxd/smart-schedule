# ruff: noqa: F811  (the `draft` fixture and its bakery are imported)
"""The manager's assistant approves or turns down a volunteer for a given-away shift, once the manager accepts the
plan (docs/plan.md 80)."""

from datetime import timedelta

import pytest

from apps.assistant import claims, llm, services
from apps.assistant.models import AssistantCommand
from apps.availability.models import AvailabilityDay
from apps.marketplace import services as marketplace
from apps.marketplace.models import ShiftClaim, ShiftOffer
from apps.notifications.models import Notification
from apps.scheduling.models import Assignment
from tests.test_assistant import plan, run
from tests.test_assistant import with_key as with_key
from tests.test_assistant_shifts import DAY, on, people, published  # noqa: F401  (fixtures)
from tests.test_generation import MON, add_employee, shop  # noqa: F401  (fixture of `draft`)
from tests.test_schedule_editing import draft  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db
TUE = MON + timedelta(days=1)


def shift_of(person, version, day) -> Assignment:
    return Assignment.objects.get(shift__version=version, shift__date=day, employee=person)


def wants(person, giver, version, day=MON) -> ShiftClaim:
    """`giver` gives the day's shift away and `person` volunteers."""
    row = shift_of(giver, version, day)
    offer = ShiftOffer.objects.filter(assignment=row).first() or marketplace.offer_shift(row, giver)[0]
    return marketplace.claim_offer(offer, person)


def decide(api, shop, monkeypatch, *decisions, text="Zatwierdź.", **more):
    api.login(shop["manager"])
    rows = [llm.ClaimDecision(claim=number, approve=approve) for number, approve in decisions]
    return run(api, shop, monkeypatch, plan(claim_decisions=rows, **more), text=text)


def accept(api, body):
    return api.post(f"/api/assistant-commands/{body['id']}/apply")


def test_the_volunteer_gets_the_shift_after_the_manager_accepts(api, shop, published, people, with_key, monkeypatch):
    ola, _ewa, jan = people.values()
    claim = wants(jan, ola, published)
    Notification.objects.all().delete()

    body = decide(api, shop, monkeypatch, (1, True), text="Zatwierdź Jana za Olę w poniedziałek.")

    assert body["lines"] == [
        f"Zatwierdzę oddaną zmianę: Jan Nowak, {DAY(MON)}, 06:00–14:00, Sprzedawca. Zastąpi osobę: Ola Nowak."
    ]
    assert body["notes"] == [claims.SAVED_NOTE] and body["decides_claims"] and body["outside_agreements"]
    assert body["can_apply"] and on(published, MON) == ["Ola", "Ewa"]  # tried out, nothing kept
    claim.refresh_from_db()
    assert claim.status == "pending" and not Notification.objects.exists()

    applied = accept(api, body)

    assert applied.status_code == 200, applied.json()
    assert applied.json()["notes"] == []
    claim.refresh_from_db()
    assert claim.status == "approved" and claim.decided_by == shop["manager"]
    assert on(published, MON) == ["Jan", "Ewa"]
    assert {n.kind for n in Notification.objects.all()} == {"claim_approved", "offer_taken"}


def test_the_model_sees_the_volunteers_by_number(api, shop, published, people, with_key, monkeypatch):
    ola, _ewa, jan = people.values()
    wants(jan, ola, published)
    seen = []
    monkeypatch.setattr(llm, "plan_command", lambda text, context, toolbox=None: seen.append(context) or plan())
    api.login(shop["manager"])
    made = api.post(f"/api/locations/{shop['location'].pk}/assistant-commands", {"text": "Kto chce zmianę Oli?"})
    services.run_command(made.json()["id"])
    [context] = seen
    listed = context.split("numery do claim_decisions):\n")[1].splitlines()[0]
    assert listed == f"1. Jan Nowak za osobę Ola Nowak: {DAY(MON)}, 06:00–14:00, Sprzedawca."


def test_a_volunteer_turned_down(api, shop, published, people, with_key, monkeypatch):
    ola, _ewa, jan = people.values()
    claim = wants(jan, ola, published)
    body = decide(api, shop, monkeypatch, (1, False), text="Nie, Jan nie może wziąć tej zmiany.")
    assert body["lines"] == [f"Odmówię: Jan Nowak, {DAY(MON)}, 06:00–14:00, Sprzedawca. Zmianę nadal ma: Ola Nowak."]
    assert accept(api, body).status_code == 200
    claim.refresh_from_db()
    assert claim.status == "rejected" and claim.offer.status == "open" and on(published, MON) == ["Ola", "Ewa"]


@pytest.fixture
def two(shop, published, people):
    """Two people want Ola's Monday shift: Jan first, then Ala."""
    ola, _ewa, jan = people.values()
    ala = add_employee(shop["company"], shop["location"], [shop["position"]], "Ala")
    return [wants(jan, ola, published), wants(ala, ola, published)]


def test_one_of_two_volunteers(api, shop, published, two, with_key, monkeypatch):
    """Approving one turns the other down by itself, also when the model says so too."""
    body = decide(api, shop, monkeypatch, (2, True), (1, False), text="Zatwierdź Alę.")
    assert len(body["lines"]) == 1 and body["lines"][0].startswith("Zatwierdzę oddaną zmianę: Ala")
    assert any("odmowę dostanie: Jan Nowak" in note for note in body["notes"])
    assert accept(api, body).status_code == 200
    assert [ShiftClaim.objects.get(pk=claim.pk).status for claim in two] == ["rejected", "approved"]


def test_one_shift_goes_to_one_person(api, shop, published, two, with_key, monkeypatch):
    body = decide(api, shop, monkeypatch, (1, True), (2, True))
    assert not body["can_apply"] and claims.ONE_PERSON in body["notes"]
    contradictory = decide(api, shop, monkeypatch, (1, True), (1, False))
    assert not contradictory["can_apply"] and claims.CONTRADICTION in contradictory["notes"]


def test_somebody_who_cannot_take_it_any_more(api, shop, published, people, with_key, monkeypatch):
    ola, _ewa, jan = people.values()
    wants(jan, ola, published)
    AvailabilityDay.objects.create(employee=jan, date=MON, state="cannot")
    body = decide(api, shop, monkeypatch, (1, True))
    assert not body["can_apply"] and "„nie mogę”" in body["notes"][0]
    assert body["notes"][0].endswith("Jeśli mimo to ma ją wziąć, napisz „wpisz mimo to”.")


def test_the_model_sees_who_of_the_volunteers_cannot_take_it(shop, published, two):
    """Asked "Annę czy Katarzynę?", the manager chose the one who cannot (real model, C4)."""
    AvailabilityDay.objects.create(employee=two[0].employee, date=MON, state="cannot")
    jan, ala = claims.lines_for(claims.waiting(shop["location"]))
    assert "Przeszkoda: Jan Nowak ma zaznaczone „nie mogę”" in jan and "Przeszkoda" not in ala


def test_a_number_that_is_not_on_the_list(api, shop, published, people, with_key, monkeypatch):
    body = decide(api, shop, monkeypatch, (3, True))
    assert not body["can_apply"] and claims.UNKNOWN.format(location=shop["location"].name) in body["notes"]


def test_decided_with_the_button_meanwhile(api, shop, published, people, with_key, monkeypatch):
    ola, _ewa, jan = people.values()
    claim = wants(jan, ola, published)
    body = decide(api, shop, monkeypatch, (1, True))
    marketplace.reject_claim(claim, shop["manager"])
    refused = accept(api, body)
    assert refused.status_code == 409 and services.NOTHING_SAVED in refused.json()["detail"]
    assert on(published, MON) == ["Ola", "Ewa"]
    assert AssistantCommand.objects.get(pk=body["id"]).status == AssistantCommand.Status.READY


def test_volunteers_of_another_location_are_not_listed(shop, published, people):
    from apps.tenancy.models import Location

    ola, _ewa, jan = people.values()
    wants(jan, ola, published)
    assert len(claims.waiting(shop["location"])) == 1
    other = Location.objects.create(company=shop["company"], name="Rynek")
    assert claims.waiting(other) == []


def test_only_a_manager_of_the_location(api, shop, published, people, make_company, with_key, monkeypatch):
    ola, ewa, jan = people.values()
    wants(jan, ola, published)
    body = decide(api, shop, monkeypatch, (1, True))
    api.login(ewa.membership.user)
    assert accept(api, body).status_code == 403
    api.login(make_company("Inna firma")["manager"])
    assert accept(api, body).status_code == 404
    assert on(published, MON) == ["Ola", "Ewa"]
