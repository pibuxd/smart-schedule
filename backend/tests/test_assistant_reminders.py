"""The manager's assistant reminds people about their availability once the manager accepts (docs/plan.md 77)."""

from datetime import timedelta

import pytest

from apps.accounts.models import User
from apps.assistant import reminders
from apps.availability.models import AvailabilitySubmission
from apps.notifications.models import Notification
from apps.scheduling.models import SchedulePeriod
from tests.test_assistant import plan, run, shop  # noqa: F401  (fixture)
from tests.test_assistant import with_key as with_key

pytestmark = pytest.mark.django_db


def ask(api, shop, monkeypatch, *names, text="Przypomnij o dyspozycjach.", **more):  # noqa: F811
    api.login(shop["manager"])
    return run(api, shop, monkeypatch, plan(remind_availability=list(names), **more), text=text)


def accept(api, body):
    return api.post(f"/api/assistant-commands/{body['id']}/apply")


def label(period) -> str:
    return f"{period.start:%d.%m}–{period.end:%d.%m.%Y}"


def test_everyone_who_has_not_sent_it(api, shop, with_key, monkeypatch):  # noqa: F811
    period = shop["period"]
    AvailabilitySubmission.objects.create(employee=shop["kasia"], period=period)

    body = ask(api, shop, monkeypatch, "*")

    assert body["lines"] == [
        f"Przypomnę o dyspozycjach na okres {label(period)} (termin {period.deadline:%d.%m}): Anna."
    ]
    assert body["notes"] == [reminders.SENT_NOTE] and body["has_reminder"] and body["outside_agreements"]
    assert body["can_apply"] and not Notification.objects.exists()

    applied = accept(api, body)

    assert applied.status_code == 200, applied.json()
    assert applied.json()["notes"] == [] and applied.json()["status"] == "applied"
    [told] = Notification.objects.all()
    assert (told.user, told.kind) == (shop["worker"], "availability_requested")
    assert accept(api, body).status_code == 409 and Notification.objects.count() == 1


def test_only_the_people_named(api, shop, with_key, monkeypatch):  # noqa: F811
    AvailabilitySubmission.objects.create(employee=shop["kasia"], period=shop["period"])
    body = ask(api, shop, monkeypatch, "Anna", "Kasia")
    assert body["lines"][0].endswith(": Anna.")
    assert body["notes"][0].startswith("To już jest ustawione: Kasia ma już wysłane dyspozycje")
    unknown = ask(api, shop, monkeypatch, "Zenon")
    assert "Nie znalazłem w tym lokalu osoby „Zenon”." in unknown["notes"] and not unknown["can_apply"]


def test_somebody_who_sent_it_meanwhile_gets_no_reminder(api, shop, with_key, monkeypatch):  # noqa: F811
    body = ask(api, shop, monkeypatch, "*")
    AvailabilitySubmission.objects.create(employee=shop["employee"], period=shop["period"])
    assert accept(api, body).status_code == 200
    assert [n.user for n in Notification.objects.all()] == [shop["kasia"].membership.user]


def test_when_there_is_nobody_to_remind(api, shop, with_key, monkeypatch):  # noqa: F811
    for employee in (shop["employee"], shop["kasia"]):
        AvailabilitySubmission.objects.create(employee=employee, period=shop["period"])
    body = ask(api, shop, monkeypatch, "*")
    assert not body["can_apply"] and "wszyscy wysłali już dyspozycje" in body["notes"][0]


def test_periods_nobody_is_asked_about(api, shop, with_key, monkeypatch):  # noqa: F811
    period = SchedulePeriod.objects.filter(pk=shop["period"].pk)
    period.update(availability_requested_at=None)
    assert ask(api, shop, monkeypatch, "*")["notes"] == [reminders.NOT_ASKED.format(label=label(shop["period"]))]
    period.update(status="published")
    assert ask(api, shop, monkeypatch, "*")["notes"] == [reminders.NOBODY_COLLECTS]


def test_the_period_on_the_screen_comes_first(api, shop, with_key, monkeypatch):  # noqa: F811
    from apps.assistant import llm, services

    first = shop["period"]
    later = SchedulePeriod.objects.create(
        location=shop["location"],
        start=first.end + timedelta(days=1),
        end=first.end + timedelta(days=28),
        availability_requested_at=first.availability_requested_at,
    )
    api.login(shop["manager"])
    monkeypatch.setattr(llm, "plan_command", lambda *_: plan(remind_availability=["*"]))
    made = api.post(
        f"/api/locations/{shop['location'].pk}/assistant-commands",
        {"text": "Przypomnij im.", "screen_period_id": str(later.pk)},
    ).json()
    services.run_command(made["id"])
    assert label(later) in api.get(f"/api/assistant-commands/{made['id']}").json()["lines"][0]


def test_people_who_have_not_accepted_the_invitation(api, shop, with_key, monkeypatch):  # noqa: F811
    User.objects.filter(pk=shop["worker"].pk).update(invited_phone="+48600700800", phone_e164="~anna", is_active=False)
    body = ask(api, shop, monkeypatch, "*")
    assert body["lines"][0].endswith(": Kasia.") and any("nie przyjęli jeszcze" in note for note in body["notes"])
    alone = ask(api, shop, monkeypatch, "Anna")
    assert not alone["can_apply"] and alone["notes"][0].startswith("Bez przypomnienia")


def test_arranged_meanwhile_refuses_the_plan(api, shop, with_key, monkeypatch):  # noqa: F811
    body = ask(api, shop, monkeypatch, "*")
    SchedulePeriod.objects.filter(pk=shop["period"].pk).update(status="draft")
    refused = accept(api, body)
    assert refused.status_code == 409 and "Nic z tego planu się nie zapisało" in refused.json()["detail"]
    assert not Notification.objects.exists()


def test_only_a_manager_of_the_location_sends_it(api, shop, make_company, with_key, monkeypatch):  # noqa: F811
    body = ask(api, shop, monkeypatch, "*")
    api.login(shop["worker"])
    assert accept(api, body).status_code == 403
    api.login(make_company("Inna firma")["manager"])
    assert accept(api, body).status_code == 404
    assert not Notification.objects.exists()
