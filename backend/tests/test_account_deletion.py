"""Deleting one's own account (docs/spec.md "Usuwanie konta", `apps/accounts/deletion.py`)."""

# ruff: noqa: F811  (the `market` and `shop` fixtures are imported)

import re
from importlib import import_module

import pytest
from django.apps import apps
from django.test import Client
from django.utils import timezone

from apps.accounts.models import LoginCode, User
from apps.availability.models import TextRequest
from apps.marketplace.models import ShiftOffer
from apps.notifications.models import Notification, PushDevice
from apps.notifications.services import notification_text, notify, push_path
from apps.scheduling.models import Assignment
from apps.staffing.models import EmployeeProfile
from apps.tenancy.models import Invitation, InvitationStatus, Membership, Role
from tests.conftest import at_once, next_phone
from tests.test_generation import shop  # noqa: F401  (fixture)
from tests.test_marketplace import market, offer, user_of  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


def test_someone_who_never_worked_a_shift_is_gone_for_good(api, make_company):
    shop = make_company()
    worker = shop["worker"]
    phone = worker.phone_e164
    notify(shop["company"].pk, [worker.pk], "bank_account_set", {"ending": "1234"})
    PushDevice.objects.create(user=worker, platform="ios", token="a" * 64, session_key="x")
    # The one the person came with, and one that still waits.
    named = {"location": shop["location"], "phone_e164": phone, "first_name": "Ola", "last_name": "Zielińska"}
    Invitation.objects.create(**named, status=InvitationStatus.ACCEPTED, decided_at=timezone.now())
    Invitation.objects.create(**named, invited_by=shop["manager"])
    api.login(worker)

    check = api.get("/api/me/account-deletion").json()
    assert check == {"handovers": [], "keeps_history": False}
    response = api.post("/api/me/delete-account", {})

    assert response.status_code == 204
    assert not User.objects.filter(pk=worker.pk).exists()
    assert not EmployeeProfile.objects.filter(pk=shop["employee"].pk).exists()
    assert not Notification.objects.exists() and not PushDevice.objects.exists()
    # Invitations carry the number and the name too.
    assert not Invitation.objects.filter(phone_e164=phone).exists()
    # Logged out, and the number can start again.
    assert api.get("/api/me").status_code == 401
    assert User.objects.create_user(phone).pk != worker.pk


def test_invitations_of_accounts_deleted_earlier_go_too(make_company):
    """Until 25.12.2026 a deleted account left its answered invitations, with the number and the name."""
    shop = make_company()
    accepted = {"location": shop["location"], "status": InvitationStatus.ACCEPTED, "decided_at": timezone.now()}
    declined = {**accepted, "status": InvitationStatus.DECLINED}
    Invitation.objects.create(phone_e164=next_phone(), first_name="Ola", **accepted)
    Invitation.objects.create(phone_e164=next_phone(), first_name="Iga", **declined)
    works = Invitation.objects.create(phone_e164=shop["worker"].phone_e164, **accepted)
    refused = Invitation.objects.create(phone_e164=shop["manager"].phone_e164, **declined)
    waits = Invitation.objects.create(phone_e164=next_phone(), location=shop["location"])

    import_module("apps.tenancy.migrations.0007_forget_deleted_accounts").forget_deleted_accounts(apps, None)

    assert set(Invitation.objects.all()) == {works, refused, waits}


def test_shifts_stay_in_history_as_a_deleted_person(api, market):
    m = market
    giver = m["giver"]
    user = user_of(giver)
    user.bank_account = "PL 61 1090 1014 0000 0712 1981 2874"
    user.save()
    TextRequest.objects.create(employee=giver, text="Nie mogę w sobotę", period=m["period"])
    assert offer(api, m).status_code == 201
    shifts = Assignment.objects.filter(employee=giver).count()
    old_phone = user.phone_e164

    assert api.get("/api/me/account-deletion").json()["keeps_history"] is True
    assert api.post("/api/me/delete-account", {}).status_code == 204

    user.refresh_from_db()
    assert (user.first_name, user.last_name, user.bank_account) == ("Osoba", "usunięta", "")
    assert not user.is_active and user.deleted_at and user.phone_e164 != old_phone
    assert not user.has_usable_password()
    giver.refresh_from_db()
    assert giver.removed_at and not giver.is_active
    assert Assignment.objects.filter(employee=giver).count() == shifts
    assert not TextRequest.objects.filter(employee=giver).exists()
    assert ShiftOffer.objects.get(offered_by=giver).status == "cancelled"
    # The manager's screens show the shift under the new name; the old number is free.
    api.login(m["manager"])
    [note] = Notification.objects.filter(user=m["manager"], kind="account_deleted")
    text = notification_text(note.kind, note.payload)
    assert "usunął konto" in text and m["location"].name in text and "„Osoba usunięta”" in text
    assert "zmianę" in text if note.payload["count"] == 1 else f"zmiany ({note.payload['count']})" in text
    assert push_path(note.kind, note.payload) == f"/kierownik/lokal/{m['location'].pk}/grafik?okres={m['period'].pk}"
    assert user.phone_e164 not in api.get(f"/api/locations/{m['location'].pk}/employees").content.decode()
    assert User.objects.create_user(old_phone).is_active


def test_an_owner_hands_the_company_to_a_manager(api, make_company):
    shop = make_company()
    owner = shop["manager"]
    deputy = User.objects.create_user(next_phone(), first_name="Ewa", last_name="Zastępczyni")
    Membership.objects.create(company=shop["company"], user=deputy, role=Role.MANAGER)
    api.login(owner)

    [handover] = api.get("/api/me/account-deletion").json()["handovers"]
    assert handover["company_name"] == shop["company"].name
    assert handover["candidates"] == [{"user_id": str(deputy.pk), "name": "Ewa Zastępczyni"}]
    refused = api.post("/api/me/delete-account", {})
    assert refused.status_code == 400 and "Wybierz kierownika" in refused.json()["detail"]
    # Someone who is not a manager of that company cannot be chosen.
    wrong = {"new_owners": [{"company_id": str(shop["company"].pk), "user_id": str(shop["worker"].pk)}]}
    assert api.post("/api/me/delete-account", wrong).status_code == 400

    chosen = {"new_owners": [{"company_id": str(shop["company"].pk), "user_id": str(deputy.pk)}]}
    assert api.post("/api/me/delete-account", chosen).status_code == 204

    assert Membership.objects.get(user=deputy).role == Role.OWNER
    note = Notification.objects.get(user=deputy)
    assert shop["company"].name in notification_text(note.kind, note.payload)
    assert push_path(note.kind, note.payload) == "/kierownik"
    assert not User.objects.filter(pk=owner.pk).exists()


def test_the_only_manager_of_a_company_with_people_cannot_leave_it_ownerless(api, make_company):
    shop = make_company()
    api.login(shop["manager"])

    [handover] = api.get("/api/me/account-deletion").json()["handovers"]
    assert handover["candidates"] == []
    response = api.post("/api/me/delete-account", {})

    assert response.status_code == 409 and "nie ma innego kierownika" in response.json()["detail"]
    assert User.objects.filter(pk=shop["manager"].pk, is_active=True).exists()


def test_an_owner_alone_in_the_company_just_goes(api, make_company):
    shop = make_company()
    shop["employee"].membership.delete()
    api.login(shop["manager"])

    assert api.get("/api/me/account-deletion").json()["handovers"] == []
    assert api.post("/api/me/delete-account", {}).status_code == 204
    assert not Membership.objects.filter(company=shop["company"]).exists()


def test_a_second_owner_needs_no_handover(api, make_company):
    shop = make_company()
    other = User.objects.create_user(next_phone())
    Membership.objects.create(company=shop["company"], user=other, role=Role.OWNER)
    api.login(shop["manager"])

    assert api.get("/api/me/account-deletion").json()["handovers"] == []
    assert api.post("/api/me/delete-account", {}).status_code == 204


def test_an_admin_account_is_deleted_only_in_the_admin(api):
    admin = User.objects.create_superuser(next_phone(), password="x-long-password")
    api.login(admin)

    response = api.post("/api/me/delete-account", {})

    assert response.status_code == 409
    assert User.objects.filter(pk=admin.pk).exists()


@pytest.mark.django_db(transaction=True)
def test_deleting_from_two_devices_at_once_deletes_once():
    """The app and an open website, or a repeated tap: the later one finds the account already gone."""
    person = User.objects.create_user(next_phone(), first_name="Ola")
    devices = [Client(), Client(), Client()]
    for device in devices:
        device.force_login(person)

    def delete(device):
        return device.post("/api/me/delete-account", {}, content_type="application/json").status_code

    assert at_once(*[lambda device=device: delete(device) for device in devices]) == [204, 204, 204]
    assert not User.objects.filter(pk=person.pk).exists()


def test_deleting_the_account_does_not_reset_the_sms_limit_of_the_address(api, sms_outbox, settings):
    """Register, log in, delete, register again...: every turn sends an SMS that somebody pays for."""
    settings.LOGIN_CODES_PER_IP_PER_HOUR = 3
    phone = next_phone()

    def turn() -> int:
        asked = api.post("/api/auth/request-code", {"phone": phone, "purpose": "register"}).status_code
        if asked == 200:
            code = re.search(r"\b(\d{6})\b", sms_outbox[-1][1]).group(1)
            assert api.post("/api/auth/verify-code", {"phone": phone, "code": code}).status_code == 200
            assert api.post("/api/me/delete-account", {}).status_code == 204
        return asked

    assert [turn() for _ in range(5)] == [200, 200, 200, 429, 429]
    assert not LoginCode.objects.filter(phone_e164=phone).exists()  # the number itself does go


def test_deleting_needs_a_login(api):
    assert api.post("/api/me/delete-account", {}).status_code == 401
    assert api.get("/api/me/account-deletion").status_code == 401
