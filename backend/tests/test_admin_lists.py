"""The admin as a place to watch what happens (docs/plan.md section 85): newest first in every list, a menu by purpose
and "Co nowego" on the start page."""

import uuid
from datetime import date, datetime, timedelta

import pytest
from django.contrib import admin
from django.contrib.admin.utils import get_fields_from_path
from django.contrib.auth.models import Group, Permission
from django.db import connection
from django.db.models import DateField, F
from django.test.utils import CaptureQueriesContext
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from procrastinate.contrib.django.models import ProcrastinateJob

from apps.accounts.models import LoginCode, User
from apps.assistant.models import AssistantCommand, AssistantUsage, ManagerInstruction
from apps.availability.models import AvailabilityDay, AvailabilitySubmission, TextRequest
from apps.billing.models import AccessCode, AccessGrant, CodeAttempt, CodeRedemption, Subscription
from apps.core import admin_news, admin_site
from apps.core.admin_base import NewestFirstAdmin
from apps.core.demo_data import BAKERY_COMPANY_ID, create_demo_data
from apps.deletions.models import Deletion
from apps.leave.models import LeaveRequest
from apps.marketplace.models import ShiftClaim, ShiftOffer
from apps.notifications.models import Notification, PushDevice
from apps.pay.models import PersonalRate, PositionRate
from apps.scheduling.models import (
    Assignment,
    AssignmentEvent,
    GenerationRun,
    SchedulePeriod,
    ScheduleVersion,
    Shift,
)
from apps.scheduling.tasks import solve_schedule
from apps.staffing.models import (
    DaySetChoice,
    EmployeeProfile,
    LocationClosure,
    Position,
    ShiftType,
    SpareStaffingRule,
)
from apps.tenancy.invitations import MAX_PEOPLE
from apps.tenancy.models import (
    Company,
    DataAgreementAcceptance,
    Invitation,
    Location,
    LocationGroup,
    Membership,
)
from apps.worktime.models import HoursChange
from tests.conftest import next_phone

pytestmark = pytest.mark.django_db

START = reverse_lazy("admin:index")  # lazy: reading the urls while tests are collected builds the API with DEBUG on
MESSAGE = "Ania nie może z Kasią, telefon 601 999 888"


@pytest.fixture
def boss(client):
    boss = User.objects.create_superuser("+48500999999", "haslo-testowe-123", first_name="Szefowa")
    client.force_login(boss)
    return boss


def changelist(rf, user, model, **params):
    request = rf.get("/", params)
    request.user = user
    return admin.site.get_model_admin(model).get_changelist_instance(request)


def list_url(model) -> str:
    return reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_changelist")


def leading(order) -> tuple[str, bool]:
    """(path, descending) of the first item of an ordering."""
    if isinstance(order, str):
        return order.removeprefix("-"), order.startswith("-")
    return order.expression.name, order.descending


def one_of_each(n: int, at: datetime) -> dict:
    """One more event of every kind, about other people and places than the ones before it."""
    location = Location.objects.for_company(BAKERY_COMPANY_ID).order_by("name")[n % 4]
    people = EmployeeProfile.objects.for_company(BAKERY_COMPANY_ID).filter(home_location=location).order_by("pk")
    worker, other = people[n], people[n + 5]
    user = worker.membership.user
    day = at.date() + timedelta(days=n)
    period = SchedulePeriod.objects.filter(location=location).first()
    position = Position.objects.filter(location=location).order_by("name")[n % 2]
    client = User.objects.create_user(next_phone(), first_name=f"Klientka{n}", date_joined=at)
    company = Company.objects.create(name=f"Firma {n}", created_by=client, created_at=at)
    code = AccessCode.objects.create(code_hash=uuid.uuid4().hex, prefix=f"K{n}", created_by=client, created_at=at)
    run = GenerationRun.objects.create(location=location, status="failed", error=MESSAGE, created_at=at)
    version = ScheduleVersion.objects.create(
        period=period, number=n + 1, status="superseded", created_at=at, published_at=at
    )
    shift = Shift.objects.create(
        version=version,
        location=location,
        date=day,
        position=position,
        start_at=at,
        end_at=at + timedelta(hours=8),
        slot_key=f"{day}/{n}",
    )
    assignment = Assignment.objects.create(shift=shift, employee=worker)
    offer = ShiftOffer.objects.create(assignment=assignment, offered_by=worker, created_at=at)
    ShiftClaim.objects.create(offer=offer, employee=other, created_at=at)
    AssignmentEvent.objects.create(
        location=location, period=period, slot_key=shift.slot_key, from_employee=worker, to_employee=other, at=at
    )
    HoursChange.objects.create(
        location=location,
        period=period,
        slot_key=shift.slot_key,
        employee=worker,
        date=day,
        planned_start_at=at,
        planned_end_at=at + timedelta(hours=8),
        start_at=at,
        end_at=at + timedelta(hours=9),
        reason=MESSAGE,
        created_at=at,
    )
    AssistantCommand.objects.create(
        location=location, text=MESSAGE, plan={"reply": MESSAGE}, created_by=user, created_at=at
    )
    TextRequest.objects.create(employee=worker, month=day.replace(day=1), text=MESSAGE, reply=MESSAGE, created_at=at)
    leave = LeaveRequest(employee=worker, created_at=at)
    leave.set_dates([day])
    leave.save()
    Deletion.objects.create(
        company_id=BAKERY_COMPANY_ID, kind="schedule", location=location, deleted_by=user, deleted_at=at
    )
    DaySetChoice.objects.create(location=location, date=day, staffing_set=1)
    SpareStaffingRule.objects.create(
        location=location,
        weekday=n,
        staffing_set=2,
        shift_type=ShiftType.objects.filter(location=location).first(),
        position=position,
        count=1,
    )
    AssistantUsage.objects.create(
        kind="employee",
        location=location,
        user=user,
        message_id=uuid.uuid4(),
        calls=1,
        input_tokens=1,
        output_tokens=1,
        duration_ms=1,
        created_at=at,
    )
    ManagerInstruction.objects.create(location=location, employee=worker, data={}, position=1, created_at=at)
    AvailabilitySubmission.objects.update_or_create(employee=worker, period=period, defaults={"submitted_at": at})
    Invitation.objects.create(location=location, phone_e164=next_phone(), invited_by=user, created_at=at)
    DataAgreementAcceptance.objects.create(
        company=company, version="1", accepted_by=client, accepted_by_name=client.first_name, accepted_at=at
    )
    CodeRedemption.objects.create(company=company, code=code, user=client, days_added=30, redeemed_at=at)
    CodeAttempt.objects.create(user=client, at=at)
    AccessGrant.objects.create(company=company, ends_at=at, granted_by=client, note=MESSAGE, created_at=at)
    Subscription.objects.create(company=company, ends_at=at)
    LoginCode.objects.create(
        phone_e164=client.phone_e164, code_hash="x", created_at=at, expires_at=at + timedelta(minutes=5)
    )
    Notification.objects.create(company=company, user=user, kind="schedule_published", created_at=at)
    PushDevice.objects.create(user=user, platform="ios", token=uuid.uuid4().hex, session_key="s", seen_at=at)
    PersonalRate.objects.create(employee=worker, position=position, valid_from=day, hourly_rate=40)
    PositionRate.objects.create(position=position, valid_from=day, hourly_rate=40)
    LocationClosure.objects.create(location=location, date=day)
    LocationGroup.objects.create(company=company, name="Grupa")
    Group.objects.create(name=f"Grupa {n}")
    solve_schedule.defer(run_id=str(run.pk))
    return {"client": client, "worker": user, "company": company, "location": location}


@pytest.fixture
def busy(boss):
    """Demo data with three events of every kind today, an hour apart."""
    create_demo_data(today=date(2026, 11, 12))
    long_ago = timezone.now() - timedelta(days=400)
    for model, field in admin_dates():
        model._default_manager.exclude(pk=boss.pk).update(**{field: long_ago})
    now = timezone.now()
    return [one_of_each(n, now - timedelta(minutes=30 - 10 * n)) for n in range(3)]


def admin_dates():
    """The date of each kind on "Co nowego" that every row has."""
    from django.apps import apps

    kinds = {(apps.get_model(kind.model), kind.at) for kind in admin_news.KINDS}
    return [(model, field) for model, field in kinds if not model._meta.get_field(field).null]


# ----------------------------------------------------------------- lists


def test_every_list_starts_with_the_newest_rows(rf, boss):
    for model, model_admin in admin.site._registry.items():
        if model is Group:  # Django's own list, which has no dates
            continue
        label = model._meta.label
        assert isinstance(model_admin, NewestFirstAdmin), label
        cl = changelist(rf, boss, model)
        assert cl.queryset.totally_ordered, label
        path, descending = leading(cl.queryset.query.order_by[0])
        assert descending, label
        if model is ProcrastinateJob:  # its dates are on the events of the job
            assert path == "id"
            continue
        assert isinstance(get_fields_from_path(model, path)[-1], DateField), label
        if any(isinstance(field, DateField) and not field.null for field in model._meta.fields):
            # The rows have a date of their own: it is a column and the first filter.
            assert not path.startswith("company__"), label
            shown = [cl.get_ordering_field(name) for name in cl.list_display]
            assert path in shown, label
            assert cl.list_filter[0] == path, label


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        (User, "date_joined"),
        (LoginCode, "created_at"),
        (Company, "created_at"),
        (Membership, "created_at"),
        (EmployeeProfile, "membership__created_at"),
        (CodeAttempt, "at"),
        (CodeRedemption, "redeemed_at"),
        (Subscription, "updated_at"),
        (PushDevice, "seen_at"),
        (AvailabilityDay, "updated_at"),
        (AvailabilitySubmission, "submitted_at"),
        (SchedulePeriod, "start"),
        (ScheduleVersion, "created_at"),
        (Shift, "date"),
        (Assignment, "shift__date"),
        (LocationClosure, "date"),
        (PositionRate, "valid_from"),
        (ManagerInstruction, "created_at"),
        (DataAgreementAcceptance, "accepted_at"),
        # Settings have no date: the companies registered last come first.
        (Position, "company__created_at"),
    ],
)
def test_the_date_that_counts_in_a_list(rf, boss, model, expected):
    assert leading(changelist(rf, boss, model).queryset.query.order_by[0]) == (expected, True)


def test_a_rate_from_the_start_is_below_the_dated_ones(rf, busy, boss):
    dates = [rate.valid_from for rate in changelist(rf, boss, PositionRate).queryset]
    dated = [day for day in dates if day]
    assert len(dated) == 3 and dated == sorted(dated, reverse=True)
    assert None in dates and dates[:3] == dated


def test_choices_stay_in_the_order_of_names(rf, boss):
    for name in ("Ala", "Zenek"):  # the newest one is the last in the alphabet
        Company.objects.create(name=name)
    assert [company.name for company in changelist(rf, boss, Company).queryset] == ["Zenek", "Ala"]
    [companies] = [spec for spec in changelist(rf, boss, Location).filter_specs if spec.title == "firma"]
    assert [name for _, name in companies.lookup_choices] == ["Ala", "Zenek"]


def test_a_list_asks_the_database_the_same_number_of_times_for_one_row_and_for_many(client, busy, monkeypatch):
    checked = set()
    client.get(list_url(Group))  # what Django reads once, like the kinds of content
    for model, model_admin in admin.site._registry.items():
        if model._default_manager.count() < 2:
            continue
        queries = {}
        for rows in (1, 50):
            monkeypatch.setattr(model_admin, "list_per_page", rows)
            with CaptureQueriesContext(connection) as captured:
                assert client.get(list_url(model)).status_code == 200
            queries[rows] = len(captured)
        assert queries[1] == queries[50], model._meta.label
        checked.add(model)
    assert len(checked) >= 42  # the data above has rows for nearly every list


def test_a_long_message_is_cut_in_the_list_and_whole_on_its_page(client, busy):
    text = "Bardzo długa prośba. " * 20
    request = TextRequest.objects.order_by("-created_at").first()
    TextRequest.objects.filter(pk=request.pk).update(text=text)
    page = client.get(list_url(TextRequest)).content.decode()
    assert "Bardzo długa prośba. Bardzo" in page and text.strip() not in page
    change = client.get(reverse("admin:availability_textrequest_change", args=[request.pk]))
    assert text.strip() in change.content.decode()


def test_every_kind_of_deletion_has_a_polish_name_in_the_admin():
    from apps.deletions.admin import KIND_NAMES
    from apps.deletions.kinds import KINDS

    assert set(KINDS) == set(KIND_NAMES)


def test_deletions_are_filtered_by_what_was_deleted_in_polish(client, busy):
    page = client.get(list_url(Deletion), {"kind": "schedule"})
    assert page.context["cl"].result_count == 3 and "stawka stanowiska" in page.content.decode()
    assert client.get(list_url(Deletion), {"kind": "period"}).context["cl"].result_count == 0


def test_hours_of_a_shift_are_shown_in_polish_time(client, boss, make_company):
    shop = make_company("Sklep")
    period = SchedulePeriod.objects.create(location=shop["location"], start=date(2027, 1, 1), end=date(2027, 1, 31))
    version = ScheduleVersion.objects.create(period=period, number=1)
    start = timezone.make_aware(datetime(2027, 1, 5, 6))
    shift = Shift.objects.create(
        version=version,
        location=shop["location"],
        position=shop["position"],
        date=date(2027, 1, 5),
        start_at=start,
        end_at=start + timedelta(hours=8),
        slot_key="2027-01-05/1",
    )
    assert "6:00–14:00" in client.get(list_url(Shift)).content.decode()
    shift.refresh_from_db()
    assert str(shift) == "05.01.2027 06:00–14:00 Sprzedawca"


# ----------------------------------------------------------------- the start page


def menu(client) -> dict[str, list[str]]:
    return {
        group["name"]: [entry["model"]._meta.label for entry in group["models"]]
        for group in client.get(START).context["app_list"]
    }


def test_the_menu_has_every_list_once(client, boss, monkeypatch):
    shown = [label for labels in menu(client).values() for label in labels]
    assert sorted(shown) == sorted(model._meta.label for model in admin.site._registry)
    named = [label for _, _, labels in admin_site.GROUPS for label in labels]
    assert set(named) <= set(shown)  # no misspelt or removed model

    # A model nobody has put in a group is still there, at the end.
    monkeypatch.setattr(admin_site, "GROUPS", admin_site.GROUPS[:-1])
    groups = menu(client)
    assert list(groups)[-1] == "Pozostałe"
    assert "accounts.LoginCode" in groups["Pozostałe"]


def test_the_page_of_one_app_and_its_polish_name_stay(client, boss):
    page = client.get(reverse("admin:app_list", args=["scheduling"]))
    assert page.status_code == 200
    assert "Grafiki" in page.content.decode()
    assert {entry["object_name"] for app in page.context["app_list"] for entry in app["models"]} >= {"Shift"}


def news(client) -> list[admin_news.Event]:
    return client.get(START).context["news"]


def test_what_is_new_is_in_one_list_newest_first(client, boss, busy):
    events = news(client)
    assert [event.at for event in events] == sorted((event.at for event in events), reverse=True)
    assert len(events) == admin_news.LINES
    assert events[0].who == boss.full_name  # the account made last, by the fixture
    latest = {event.what for event in events[1 : 1 + len(admin_news.KINDS)]}
    assert latest == {kind.what for kind in admin_news.KINDS}
    request = next(event for event in events if event.what == "Wiadomość pracownika do asystenta")
    assert request.who == busy[2]["worker"].full_name
    assert (request.company, request.location) == ("Piekarnia Złoty Kłos", busy[2]["location"].name)
    assert request.state == "nowa"
    row = TextRequest.objects.order_by("-created_at").first()
    assert request.url == reverse("admin:availability_textrequest_change", args=[row.pk])
    assert client.get(request.url).status_code == 200


def test_what_is_new_never_shows_a_message_or_a_number(client, busy):
    page = client.get(START).content.decode()
    assert "Klientka2" in page
    assert MESSAGE not in page and "601 999 888" not in page
    phones = {
        *User.objects.values_list("phone_e164", flat=True),
        *Invitation.objects.values_list("phone_e164", flat=True),
    }
    phones.discard("+48500999999")  # the logged-in person's own, in the header
    assert not [phone for phone in phones if phone in page]


def test_what_is_new_takes_as_many_queries_for_more_events(client, busy):
    client.get(START)
    with CaptureQueriesContext(connection) as before:
        client.get(START)
    for n in range(3, 6):
        one_of_each(n, timezone.now())
    with CaptureQueriesContext(connection) as after:
        client.get(START)
    assert len(after) == len(before) <= len(admin_news.KINDS) + 5


def test_a_staff_account_sees_only_the_events_of_lists_it_may_open(client, busy):
    helper = User.objects.create_user(next_phone(), is_staff=True)
    client.force_login(helper)
    assert news(client) == []
    helper.user_permissions.set(Permission.objects.filter(codename__in=("view_shiftoffer", "view_company")))
    client.force_login(User.objects.get(pk=helper.pk))
    assert {event.what for event in news(client)} == {"Oddana zmiana", "Nowa firma"}
    assert [labels for labels in menu(client).values()] == [["marketplace.ShiftOffer"], ["tenancy.Company"]]


def test_people_invited_together_are_one_line(client, boss, make_company):
    shop = make_company("Sklep")
    old = timezone.now() - timedelta(hours=3)
    for model, field in admin_dates():
        model._default_manager.update(**{field: old})
    now = timezone.now()
    for n in range(30):
        Invitation.objects.create(
            location=shop["location"], phone_e164=next_phone(), created_at=now - timedelta(seconds=n)
        )
    first, second, *_ = news(client)
    assert (first.what, first.count, first.state) == ("Zaproszenie", 30, "oczekuje")
    assert first.at == now and first.list_url == list_url(Invitation)
    assert second.what != "Zaproszenie" and second.at == old


def test_one_long_list_of_people_does_not_push_out_everything_else():
    assert admin_news.ROWS_PER_KIND > MAX_PEOPLE


def test_the_list_ends_where_a_kind_may_have_more_rows_than_were_read(client, boss, make_company, monkeypatch):
    monkeypatch.setattr(admin_news, "ROWS_PER_KIND", 5)
    shop = make_company("Sklep")
    # Noon of yesterday: the list joins the events of one day, and these must not fall on both sides of midnight.
    now = timezone.localtime().replace(hour=12, minute=0) - timedelta(days=1)
    for model, field in admin_dates():
        model._default_manager.update(**{field: now - timedelta(days=2)})
    for n in range(8):
        Invitation.objects.create(
            location=shop["location"], phone_e164=next_phone(), created_at=now - timedelta(minutes=n)
        )
    # Three older invitations were not read, so the company from two days ago would wrongly look like the next event.
    assert [(event.what, event.count) for event in news(client)] == [("Zaproszenie", 5)]


def test_a_failed_arrangement_stands_out(client, busy):
    events = [event for event in news(client) if event.what == "Układanie grafiku nie udało się"]
    assert events and all(event.failed for event in events)
    GenerationRun.objects.update(status="succeeded", finished_at=F("created_at"))
    assert not [event for event in news(client) if event.what == "Układanie grafiku nie udało się"]
