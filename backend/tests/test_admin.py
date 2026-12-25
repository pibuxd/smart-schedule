"""Every admin list and form opens for the superadmin (smoke test on demo data)."""

from datetime import date

import pytest
from django.contrib import admin
from django.urls import reverse

from apps.accounts.models import User
from apps.core.demo_data import create_demo_data


@pytest.fixture
def superadmin_client(client, db):
    create_demo_data(today=date(2026, 11, 12))
    client.force_login(User.objects.create_superuser("+48500999999", "haslo-testowe-123"))
    return client


def test_all_admin_pages_open(superadmin_client):
    for model in admin.site._registry:
        meta = model._meta
        changelist = reverse(f"admin:{meta.app_label}_{meta.model_name}_changelist")
        assert superadmin_client.get(changelist).status_code == 200, changelist
        obj = model._default_manager.first()
        if obj is not None:
            change = reverse(f"admin:{meta.app_label}_{meta.model_name}_change", args=[obj.pk])
            assert superadmin_client.get(change).status_code == 200, change


def test_a_request_opens_without_the_requests_of_everybody_else(superadmin_client):
    from apps.availability.models import TextRequest

    request, other = TextRequest.objects.all()[:2]
    TextRequest.objects.filter(pk=other.pk).update(text="Prośba kogoś innego")
    page = superadmin_client.get(reverse("admin:availability_textrequest_change", args=[request.pk]))
    assert "Prośba kogoś innego" not in page.content.decode()


def test_deleting_a_company_counts_its_rows_instead_of_listing_them(superadmin_client, django_assert_max_num_queries):
    from django.contrib.auth.models import Permission

    from apps.core.demo_data import BAKERY_COMPANY_ID, CAFE_COMPANY_ID
    from apps.staffing.models import EmployeeProfile
    from apps.tenancy.models import Company

    delete = reverse("admin:tenancy_company_delete", args=[BAKERY_COMPANY_ID])
    people = EmployeeProfile.objects.for_company(BAKERY_COMPANY_ID).count()
    with django_assert_max_num_queries(60):  # it was a few for every row: a minute for a year of schedules
        page = superadmin_client.get(delete)
    assert f"Pracownicy: {people}" in page.content.decode()
    assert superadmin_client.post(delete, {"post": "yes"}).status_code == 302
    assert [str(pk) for pk in Company.objects.values_list("pk", flat=True)] == [str(CAFE_COMPANY_ID)]

    # A staff account that may delete companies, but not what is in them, is refused as before.
    helper = User.objects.create_user("+48500999998", is_staff=True)
    helper.user_permissions.set(Permission.objects.filter(codename__in=("view_company", "delete_company")))
    superadmin_client.force_login(helper)
    delete = reverse("admin:tenancy_company_delete", args=[CAFE_COMPANY_ID])
    assert superadmin_client.post(delete, {"post": "yes"}).status_code == 403


def test_adding_without_the_required_fields_asks_for_them(superadmin_client):
    # Company-owned rows take their company from a parent (a location, a person): an empty one was an error 500.
    for model in admin.site._registry:
        meta = model._meta
        add = reverse(f"admin:{meta.app_label}_{meta.model_name}_add")
        if superadmin_client.get(add).status_code == 200:
            assert superadmin_client.post(add, {"_save": "1"}).status_code == 200, add
    response = superadmin_client.post(reverse("admin:tenancy_invitation_add"), {"phone_e164": "+48601222333"})
    assert response.context["adminform"].form.errors["location"] == ["To pole jest wymagane."]


def test_superadmin_can_add_user_with_normalized_phone(superadmin_client):
    response = superadmin_client.post(
        reverse("admin:accounts_user_add"),
        {"phone_e164": "601 222 333", "first_name": "Ola", "last_name": "Nowak", "usable_password": "false"},
    )
    assert response.status_code == 302, response.content.decode()[:2000]
    assert User.objects.filter(phone_e164="+48601222333").exists()


def test_superadmin_may_add_a_foreign_number_that_is_not_called_a_mobile(superadmin_client, api, sms_outbox):
    # Managers cannot invite it (codes come by SMS); the superadmin can let in a real mobile the data misreads.
    response = superadmin_client.post(
        reverse("admin:accounts_user_add"),
        {"phone_e164": "+49 30 901820", "first_name": "Jonas", "last_name": "", "usable_password": "false"},
    )
    assert response.status_code == 302, response.content.decode()[:2000]
    assert User.objects.filter(phone_e164="+4930901820").exists()
    assert api.post("/api/auth/request-code", {"phone": "+49 30 901820", "purpose": "login"}).status_code == 200
    assert sms_outbox[-1][0] == "+4930901820"


def test_a_person_invited_in_the_admin_can_log_in(superadmin_client, api, sms_outbox):
    from apps.tenancy.models import Invitation, Location

    form = {
        "location": Location.objects.first().pk,
        "phone_e164": "601 222 333",
        "role": "employee",
        "status": "pending",
        "invited_by": User.objects.get(is_superuser=True).pk,
        "created_at_0": "2026-12-01",
        "created_at_1": "10:00",
    }
    add = reverse("admin:tenancy_invitation_add")
    response = superadmin_client.post(add, {**form, "phone_e164": "601 222"})
    assert response.context["adminform"].form.errors["phone_e164"]
    assert superadmin_client.post(add, form).status_code == 302
    # The number was kept as typed, so the login screen did not know the invited person.
    assert Invitation.objects.filter(phone_e164="+48601222333").exists()
    assert api.post("/api/auth/request-code", {"phone": "601 222 333", "purpose": "login"}).status_code == 200
    assert sms_outbox[-1][0] == "+48601222333"


def test_a_row_of_another_company_in_a_list_is_an_error_of_the_form(superadmin_client):
    from apps.core.demo_data import BAKERY_COMPANY_ID, CAFE_COMPANY_ID
    from apps.tenancy.models import Location, Membership, Role

    boss = User.objects.create_user("+48500999996")
    manager = Membership.objects.create(company_id=BAKERY_COMPANY_ID, user=boss, role=Role.MANAGER)
    own = Location.objects.for_company(BAKERY_COMPANY_ID).first()
    foreign = Location.objects.for_company(CAFE_COMPANY_ID).first()
    form = {
        "company": str(BAKERY_COMPANY_ID),
        "user": boss.pk,
        "role": "manager",
        "created_at_0": "2026-12-01",
        "created_at_1": "10:00",
    }
    change = reverse("admin:tenancy_membership_change", args=[manager.pk])
    other = {**form, "user": User.objects.create_user("+48500999997").pk}
    for url, data in ((change, form), (reverse("admin:tenancy_membership_add"), other)):
        response = superadmin_client.post(url, {**data, "locations": [own.pk, foreign.pk]})
        assert response.context["adminform"].form.errors["locations"] == ["Ten obiekt należy do innej firmy."]
    assert not manager.locations.exists()
    assert superadmin_client.post(change, {**form, "locations": [own.pk]}).status_code == 302
    assert set(manager.locations.all()) == {own}


def test_location_added_in_admin_gets_company_from_form(superadmin_client):
    from apps.core.demo_data import CAFE_COMPANY_ID
    from apps.tenancy.models import Location

    response = superadmin_client.post(
        reverse("admin:tenancy_location_add"),
        {
            "company": str(CAFE_COMPANY_ID),
            "name": "Kraków – Podgórze",
            "address": "",
            "timezone": "Europe/Warsaw",
            "schedule_period": "week",
            "availability_deadline_days": 3,
        },
    )
    assert response.status_code == 302, response.content.decode()[:2000]
    assert Location.objects.for_company(CAFE_COMPANY_ID).filter(name="Kraków – Podgórze").exists()
