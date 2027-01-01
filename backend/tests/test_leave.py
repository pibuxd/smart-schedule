"""Leave: "nie mogę" marked before anybody asked for availability, called leave by the employee and decided by the
manager (docs/plan.md 86)."""

import json
from datetime import datetime, time, timedelta

import pytest
from django.db import connection
from django.utils import timezone

from apps.assistant import calendars, marking
from apps.assistant.context import without_leave
from apps.assistant.sent_fields import only_sent
from apps.assistant.services import _SystemContext
from apps.assistant.tools import employee_toolbox, manager_toolbox
from apps.availability.api import _Calendar
from apps.availability.models import AvailabilityDay
from apps.leave import services
from apps.leave.models import LeaveRequest
from apps.notifications.models import Notification
from apps.notifications.services import notification_text, notify, push_path
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion, Shift
from apps.staffing.models import Position
from apps.staffing.removal import remove_from_location
from apps.tenancy.models import Location, Membership, Role
from tests.conftest import behind, next_phone

pytestmark = pytest.mark.django_db


@pytest.fixture
def bakery(make_company, subscribe):
    data = make_company("Piekarnia")
    subscribe(data["company"])
    first = timezone.localdate() + timedelta(days=40)
    return {**data, "days": [first + timedelta(days=i) for i in range(5)]}


def put(api, path, data):
    return api.client.put(path, data, content_type="application/json")


def mark(api, data, days, state="cannot"):
    body = {"company_id": str(data["company"].pk), "days": [{"date": str(day), "state": state} for day in days]}
    return put(api, "/api/me/calendar", body)


def ask(api, data, days):
    return api.post("/api/me/leaves", {"company_id": str(data["company"].pk), "days": [str(day) for day in days]})


def calendar(api, data, days):
    span = f"start={days[0]}&end={days[-1]}"
    return api.get(f"/api/me/calendar?company_id={data['company'].pk}&{span}").json()


def tab(api, data):
    return api.get(f"/api/manager/leaves?company_id={data['company'].pk}").json()


@pytest.fixture
def waiting(api, bakery):
    """The person's leave for all five days, waiting for the manager; the person is logged in."""
    api.login(bakery["worker"])
    assert mark(api, bakery, bakery["days"]).status_code == 204
    response = ask(api, bakery, bakery["days"])
    assert response.status_code == 201, response.json()
    return LeaveRequest.objects.get()


def states(data):
    return dict(AvailabilityDay.objects.filter(employee=data["employee"]).values_list("date", "state"))


def test_the_question_is_only_about_days_nobody_asked_for(api, bakery):
    days = bakery["days"]
    asked = SchedulePeriod.objects.create(location=bakery["location"], start=days[0], end=days[1])
    api.login(bakery["worker"])
    # Opened by the manager, but "Poproś o dyspozycje" has not been pressed yet.
    assert calendar(api, bakery, days)["leave_askable"] == [str(day) for day in days]
    asked.availability_requested_at = timezone.now()
    asked.save()
    assert calendar(api, bakery, days)["leave_askable"] == [str(day) for day in days[2:]]
    asked.status = SchedulePeriod.Status.PUBLISHED
    asked.save()
    assert calendar(api, bakery, days)["leave_askable"] == [str(day) for day in days[2:]]


def test_an_extra_locations_request_counts_too(api, bakery):
    other = Location.objects.create(company=bakery["company"], name="Rynek")
    days = bakery["days"]
    SchedulePeriod.objects.create(location=other, start=days[0], end=days[-1], availability_requested_at=timezone.now())
    api.login(bakery["worker"])
    assert len(calendar(api, bakery, days)["leave_askable"]) == 5
    bakery["employee"].extra_locations.add(other)
    assert calendar(api, bakery, days)["leave_askable"] == []


def test_a_confirmed_leave_waits_in_the_managers_tab(api, bakery, waiting):
    days = [str(day) for day in bakery["days"]]
    body = calendar(api, bakery, bakery["days"])
    assert body["leaves"] == [{"id": str(waiting.pk), "status": "pending", "days": days, "own_decision": False}]
    assert body["leave_askable"] == [] and body["locked"] == []

    note = Notification.objects.get(user=bakery["manager"])
    assert note.kind == "leave_requested" and push_path(note.kind, note.payload) == "/kierownik/urlopy"
    listed = tab(api.login(bakery["manager"]), bakery)
    assert listed["waiting"] == 1 and listed["approved"] == listed["rejected"] == []
    [row] = listed["pending"]
    assert (row["employee_name"], row["location_name"], row["days"]) == ("Pracownik", "Piekarnia – lokal", days)


def test_approving_tells_the_person_and_changes_no_day(api, bakery, waiting):
    api.login(bakery["manager"])
    assert api.post(f"/api/leaves/{waiting.pk}/approve").json()["status"] == "approved"
    assert api.post(f"/api/leaves/{waiting.pk}/approve").status_code == 409
    listed = tab(api, bakery)
    assert listed["waiting"] == 0 and [row["id"] for row in listed["approved"]] == [str(waiting.pk)]
    assert set(states(bakery).values()) == {"cannot"}
    note = Notification.objects.get(user=bakery["worker"])
    assert "zatwierdził Twój urlop" in notification_text(note.kind, note.payload)
    assert push_path(note.kind, note.payload) == f"/kiedy-moge?miesiac={bakery['days'][0]:%Y-%m}"
    [shown] = (
        api.login(bakery["worker"])
        .get(f"/api/me/notifications?company_id={bakery['company'].pk}")
        .json()["notifications"]
    )
    assert shown["link"] == "availability" and shown["month"] == f"{bakery['days'][0]:%Y-%m}"


def test_a_refusal_leaves_the_days_closed_until_the_person_opens_them(api, bakery, waiting):
    api.login(bakery["manager"])
    assert api.post(f"/api/leaves/{waiting.pk}/reject").json()["status"] == "rejected"
    assert [row["id"] for row in tab(api, bakery)["rejected"]] == [str(waiting.pk)]
    assert set(states(bakery).values()) == {"cannot"}
    note = Notification.objects.get(user=bakery["worker"])
    assert "nie zatwierdził Twojego urlopu" in notification_text(note.kind, note.payload)

    api.login(bakery["worker"])
    assert calendar(api, bakery, bakery["days"])["leaves"][0]["status"] == "rejected"
    assert mark(api, bakery, bakery["days"][:1], "neutral").status_code == 204
    # Asked again, a leave of the same days is a new one.
    assert ask(api, bakery, bakery["days"][1:]).status_code == 201


def test_the_manager_can_take_the_approval_back(api, bakery, waiting):
    api.login(bakery["manager"])
    api.post(f"/api/leaves/{waiting.pk}/approve")
    assert api.post(f"/api/leaves/{waiting.pk}/reject").status_code == 200
    assert api.post(f"/api/leaves/{waiting.pk}/reject").status_code == 409
    note = Notification.objects.get(user=bakery["worker"], kind="leave_rejected")
    assert "cofnął zgodę na Twój urlop" in notification_text(note.kind, note.payload)


@pytest.mark.parametrize("approved", [False, True])
def test_the_person_withdraws_before_changing_the_days(api, bakery, waiting, approved):
    if approved:
        api.login(bakery["manager"]).post(f"/api/leaves/{waiting.pk}/approve")
        api.login(bakery["worker"])
    first = bakery["days"][:1]
    refused = mark(api, bakery, first, "prefer")
    assert refused.status_code == 409 and "urlop" in refused.json()["detail"]
    assert mark(api, bakery, first).status_code == 204  # the same again (a save sent twice) is no change

    assert api.post(f"/api/leaves/{waiting.pk}/cancel").json()["status"] == "cancelled"
    assert api.post(f"/api/leaves/{waiting.pk}/cancel").status_code == 409
    assert Notification.objects.filter(user=bakery["manager"], kind="leave_cancelled").exists() == approved
    assert calendar(api, bakery, bakery["days"])["leaves"] == []
    assert mark(api, bakery, first, "prefer").status_code == 204
    assert tab(api.login(bakery["manager"]), bakery)["pending"] == []


def test_only_marked_days_ahead_and_only_once(api, bakery, waiting):
    after = bakery["days"][-1] + timedelta(days=1)
    assert "nie mogę" in ask(api, bakery, [after]).json()["detail"]
    mark(api, bakery, [after])
    assert "już zgłoszona" in ask(api, bakery, [bakery["days"][-1], after]).json()["detail"]
    yesterday = timezone.localdate() - timedelta(days=1)
    AvailabilityDay.objects.create(employee=bakery["employee"], date=yesterday, state="cannot")
    assert ask(api, bakery, [yesterday]).status_code == 409
    assert ask(api, bakery, []).status_code == 422
    assert LeaveRequest.objects.count() == 1


def test_filling_a_month_at_once_goes_around_the_leave(api, bakery, waiting):
    days = bakery["days"]
    period = SchedulePeriod.objects.create(location=bakery["location"], start=days[0], end=days[-1] + timedelta(days=7))
    body = {
        "company_id": str(bakery["company"].pk),
        "period_id": str(period.pk),
        "weekdays": list(range(7)),
        "state": "prefer",
        "repeat_until": str(period.end),
    }
    assert api.post("/api/me/availability/pattern", body).status_code == 200
    saved = states(bakery)
    assert {saved[day] for day in days} == {"cannot"} and saved[period.end] == "prefer"


def test_a_manager_who_opens_a_day_takes_it_out_of_the_leave(api, bakery, waiting):
    days = bakery["days"]
    period = SchedulePeriod.objects.create(location=bakery["location"], start=days[0], end=days[-1])
    path = f"/api/periods/{period.pk}/availability/{bakery['employee'].pk}"
    api.login(bakery["manager"])

    def open_days(dates):
        return put(api, path, {"days": [{"date": str(day), "state": "neutral"} for day in dates]}).status_code

    assert open_days(days[:2]) == 200
    waiting.refresh_from_db()
    assert waiting.dates == days[2:] and waiting.first_day == days[2] and waiting.status == "pending"
    assert open_days(days[2:]) == 200
    waiting.refresh_from_db()
    assert waiting.status == "cancelled" and tab(api, bakery)["waiting"] == 0


def test_only_managers_of_the_main_location_decide(api, bakery, waiting):
    rynek = Location.objects.create(company=bakery["company"], name="Rynek")
    teresa = bakery["manager"].__class__.objects.create_user(next_phone(), first_name="Teresa")
    membership = Membership.objects.create(company=bakery["company"], user=teresa, role=Role.MANAGER)
    membership.locations.add(rynek)
    api.login(teresa)
    assert tab(api, bakery)["pending"] == []
    assert api.post(f"/api/leaves/{waiting.pk}/approve").status_code == 403
    assert api.post(f"/api/leaves/{waiting.pk}/cancel").status_code == 404
    membership.locations.add(bakery["location"])
    assert api.post(f"/api/leaves/{waiting.pk}/approve").status_code == 200

    api.login(bakery["worker"])
    assert api.post(f"/api/leaves/{waiting.pk}/reject").status_code == 403
    assert api.get(f"/api/manager/leaves?company_id={bakery['company'].pk}").status_code == 403


def test_another_company_sees_nothing(api, bakery, waiting, make_company, subscribe):
    other = make_company("Kawiarnia")
    subscribe(other["company"])
    for user in (other["manager"], other["worker"]):
        api.login(user)
        for action in ("approve", "reject", "cancel"):
            assert api.post(f"/api/leaves/{waiting.pk}/{action}").status_code == 404
        assert ask(api, bakery, bakery["days"]).status_code == 404
        assert api.get(f"/api/manager/leaves?company_id={bakery['company'].pk}").status_code == 404
    assert tab(api.login(other["manager"]), other)["pending"] == []


def test_without_access_nothing_changes(api, bakery, waiting, subscribe):
    subscribe(bakery["company"], days=-1)
    assert ask(api, bakery, bakery["days"]).status_code == 402
    assert api.post(f"/api/leaves/{waiting.pk}/cancel").status_code == 402
    api.login(bakery["manager"])
    assert api.post(f"/api/leaves/{waiting.pk}/approve").status_code == 402
    assert tab(api, bakery)["waiting"] == 1


def test_a_removed_persons_leave_goes_away(api, bakery, waiting):
    remove_from_location(bakery["employee"], bakery["location"])
    assert tab(api.login(bakery["manager"]), bakery)["pending"] == []


def test_the_notification_names_stretches_of_days():
    text = notification_text(
        "leave_requested",
        {"employee_name": "Ola Nowak", "days": ["2027-02-01", "2027-02-02", "2027-02-03", "2027-02-10"]},
    )
    assert text == "Ola Nowak prosi o urlop: 1–3 lutego, 10 lutego. Zatwierdź albo odrzuć w „Urlopy”."
    over_the_month = {"days": ["2027-01-31", "2027-02-01"]}
    assert "urlop: 31 stycznia – 1 lutego." in notification_text("leave_approved", over_the_month)
    scattered = {"days": [f"2027-02-{day:02d}" for day in (1, 3, 5, 7, 9)]}
    assert "3 lutego, 5 lutego i jeszcze 2 dni." in notification_text("leave_approved", scattered)


@pytest.mark.django_db(transaction=True)
def test_a_decision_waits_for_the_persons_own_change(api, bakery, waiting):
    """Withdrawn a moment before "Zatwierdź": the manager hears that it is gone."""
    first, second = behind(
        lambda: services.cancel(waiting, bakery["worker"]),
        lambda: services.decide(waiting, bakery["manager"], approve=True),
    )
    assert first.status == "cancelled" and second == 409
    assert not Notification.objects.filter(kind="leave_approved").exists()


# ------------------------------------------------------------------------------------------------ whose leave it is


def manager_of(data, *locations):
    user = data["manager"].__class__.objects.create_user(next_phone(), first_name="Teresa")
    membership = Membership.objects.create(company=data["company"], user=user, role=Role.MANAGER)
    membership.locations.add(*locations)
    return user


def promote(data, role):
    membership = data["employee"].membership
    membership.role = role
    membership.save()
    membership.locations.add(data["location"])


@pytest.mark.parametrize("role", [Role.MANAGER, Role.OWNER])
def test_a_managers_own_leave_is_approved_at_once(api, bakery, role):
    promote(bakery, role)
    api.login(bakery["worker"])
    days = bakery["days"]
    mark(api, bakery, days)
    assert calendar(api, bakery, days)["leave_needs_approval"] is False
    created = ask(api, bakery, days).json()
    assert (created["status"], created["own_decision"]) == ("approved", True)
    assert not Notification.objects.exists()

    # The others see whose decision it was and cannot take it back.
    api.login(bakery["manager"])
    listed = tab(api, bakery)
    assert listed["waiting"] == 0
    [row] = listed["approved"]
    assert row["own_decision"] is True and row["decided_by_name"] == row["employee_name"]
    assert api.post(f"/api/leaves/{created['id']}/reject").status_code == 409

    api.login(bakery["worker"])
    assert mark(api, bakery, days[:1], "prefer").status_code == 409
    assert api.post(f"/api/leaves/{created['id']}/cancel").status_code == 200
    assert not Notification.objects.exists()


def test_a_manager_of_another_location_asks_in_their_main_one(api, bakery):
    rynek = Location.objects.create(company=bakery["company"], name="Rynek")
    membership = bakery["employee"].membership
    membership.role = Role.MANAGER
    membership.save()
    membership.locations.add(rynek)
    api.login(bakery["worker"])
    mark(api, bakery, bakery["days"])
    assert calendar(api, bakery, bakery["days"])["leave_needs_approval"] is True
    leave = ask(api, bakery, bakery["days"]).json()
    assert leave["status"] == "pending"
    assert bakery["manager"].pk in Notification.objects.values_list("user_id", flat=True)
    assert api.post(f"/api/leaves/{leave['id']}/approve").status_code == 403


def test_somebody_promoted_while_their_leave_waits_approves_it_themselves(api, bakery, waiting):
    promote(bakery, Role.MANAGER)
    api.login(bakery["worker"])
    assert tab(api, bakery)["waiting"] == 1
    assert api.post(f"/api/leaves/{waiting.pk}/approve").json()["own_decision"] is True
    # No longer a manager: the leave is decided like everybody else's again.
    membership = bakery["employee"].membership
    membership.role = Role.EMPLOYEE
    membership.save()
    api.login(bakery["manager"])
    assert tab(api, bakery)["approved"][0]["own_decision"] is False
    assert api.post(f"/api/leaves/{waiting.pk}/reject").status_code == 200


@pytest.mark.parametrize("status", ["pending", "approved"])
def test_the_new_main_locations_manager_learns_about_a_waiting_leave(api, bakery, waiting, status):
    LeaveRequest.objects.update(status=status)
    rynek = Location.objects.create(company=bakery["company"], name="Rynek")
    teresa, both = manager_of(bakery, rynek), manager_of(bakery, rynek, bakery["location"])
    bakery["employee"].extra_locations.add(rynek)
    Notification.objects.all().delete()
    remove_from_location(bakery["employee"], bakery["location"])
    # Not the ones who decided about it before the move.
    notes = Notification.objects.filter(kind="leave_requested")
    assert [note.user for note in notes] == ([teresa] if status == "pending" else [])
    assert all(note.payload["location_name"] == "Rynek" for note in notes)
    assert not Notification.objects.filter(user=both).exists()
    assert len(tab(api.login(teresa), bakery)[status]) == 1


def test_code_from_before_leaves_can_still_remove_people(bakery, waiting):
    """After putting back an older version Django does not know the table: the database cleans up itself."""
    decider = manager_of(bakery, bakery["location"])
    LeaveRequest.objects.update(decided_by=decider)
    with connection.cursor() as cursor:
        cursor.execute(
            "DELETE FROM tenancy_membership_locations WHERE membership_id IN "
            "(SELECT id FROM tenancy_membership WHERE user_id = %s)",
            [decider.pk],
        )
        cursor.execute("DELETE FROM tenancy_membership WHERE user_id = %s", [decider.pk])
        cursor.execute("DELETE FROM accounts_user WHERE id = %s", [decider.pk])
        waiting.refresh_from_db()
        assert waiting.decided_by_id is None
        cursor.execute("DELETE FROM availability_availabilityday WHERE employee_id = %s", [bakery["employee"].pk])
        cursor.execute(
            "DELETE FROM staffing_employeeprofile_positions WHERE employeeprofile_id = %s", [bakery["employee"].pk]
        )
        cursor.execute("DELETE FROM staffing_employeeprofile WHERE id = %s", [bakery["employee"].pk])
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    assert not LeaveRequest.objects.exists()


# ------------------------------------------------------------------- "Automatyczne zatwierdzanie urlopów"


@pytest.fixture
def automatic(api, bakery):
    """The manager switched it on for the location; the employee is logged in with five days marked "nie mogę"."""
    api.login(bakery["manager"])
    assert switch(api, bakery["location"]).json()["leave_without_approval"] is True
    api.login(bakery["worker"])
    assert mark(api, bakery, bakery["days"]).status_code == 204
    return bakery


def switch(api, location, on=True):
    return api.patch(f"/api/locations/{location.pk}", {"leave_without_approval": on})


def on_shift(data, day, status=ScheduleVersion.Status.PUBLISHED, location=None):
    location = location or data["location"]
    period = SchedulePeriod.objects.create(location=location, start=day, end=day)
    version = ScheduleVersion.objects.create(
        period=period,
        number=1,
        status=status,
        published_at=None if status == ScheduleVersion.Status.DRAFT else timezone.now(),
    )
    start = timezone.make_aware(datetime.combine(day, time(8)))
    shift = Shift.objects.create(
        version=version,
        location=location,
        position=Position.objects.create(location=location, name="Kasa"),
        date=day,
        start_at=start,
        end_at=start + timedelta(hours=8),
        slot_key=f"{day}",
    )
    Assignment.objects.create(shift=shift, employee=data["employee"])


def test_only_a_manager_of_the_location_switches_it_and_it_starts_off(api, bakery, make_company, subscribe):
    other = make_company("Kawiarnia")
    subscribe(other["company"])
    rynek = Location.objects.create(company=bakery["company"], name="Rynek")
    for user, refused in ((bakery["worker"], 403), (manager_of(bakery, rynek), 403), (other["manager"], 404)):
        api.login(user)
        assert switch(api, bakery["location"]).status_code == refused
    mine = {"id": str(bakery["location"].pk), "name": "Piekarnia – lokal"}
    api.login(manager_of(bakery, bakery["location"]))  # of this location only, so "Rynek" is not on the list
    assert tab(api, bakery)["locations"] == [{**mine, "leave_without_approval": False}]
    assert switch(api, bakery["location"]).status_code == 200
    assert tab(api, bakery)["locations"] == [{**mine, "leave_without_approval": True}]
    subscribe(bakery["company"], days=-1)
    assert switch(api, bakery["location"], False).status_code == 402


def test_a_leave_is_approved_at_once_and_the_managers_hear_of_it(api, automatic):
    days = automatic["days"]
    assert calendar(api, automatic, days)["leave_needs_approval"] is False
    created = ask(api, automatic, days).json()
    assert (created["status"], created["own_decision"]) == ("approved", False)
    assert set(states(automatic).values()) == {"cannot"}

    note = Notification.objects.get()
    assert (note.user, note.kind) == (automatic["manager"], "leave_auto_approved")
    assert push_path(note.kind, note.payload) == "/kierownik/urlopy"
    assert "ma urlop" in notification_text(note.kind, note.payload)
    assert "Zatwierdził się automatycznie" in notification_text(note.kind, note.payload)

    listed = tab(api.login(automatic["manager"]), automatic)
    assert listed["waiting"] == 0
    [row] = listed["approved"]
    assert (row["auto_approved"], row["own_decision"], row["decided_by_name"]) == (True, False, "")


def test_what_waited_before_still_waits_and_switching_off_brings_the_decision_back(api, bakery, waiting):
    api.login(bakery["manager"])
    switch(api, bakery["location"])
    assert tab(api, bakery)["waiting"] == 1
    switch(api, bakery["location"], False)
    after = [bakery["days"][-1] + timedelta(days=i) for i in (1, 2)]
    api.login(bakery["worker"])
    mark(api, bakery, after)
    assert calendar(api, bakery, after)["leave_needs_approval"] is True
    assert ask(api, bakery, after).json()["status"] == "pending"


@pytest.mark.parametrize("status", [ScheduleVersion.Status.PUBLISHED, ScheduleVersion.Status.DRAFT])
@pytest.mark.parametrize("elsewhere", [False, True])
def test_a_leave_on_a_day_with_a_shift_waits_for_the_manager(api, automatic, status, elsewhere):
    days = automatic["days"]
    rynek = Location.objects.create(company=automatic["company"], name="Rynek") if elsewhere else None
    on_shift(automatic, days[2], status, rynek)
    assert ask(api, automatic, days[:2]).json()["status"] == "approved"
    assert ask(api, automatic, days[2:]).json()["status"] == "pending"
    note = Notification.objects.get(kind="leave_requested")
    assert note.user == automatic["manager"]
    text = notification_text(note.kind, note.payload)
    assert "ma wtedy zmianę w grafiku" in text and text.endswith("Zatwierdź albo odrzuć w „Urlopy”.")


def test_a_replaced_schedule_does_not_count(api, automatic):
    on_shift(automatic, automatic["days"][0], ScheduleVersion.Status.SUPERSEDED)
    assert ask(api, automatic, automatic["days"]).json()["status"] == "approved"


def test_days_a_manager_refused_are_not_approved_by_asking_again(api, automatic):
    days = automatic["days"]
    first = ask(api, automatic, days[:2]).json()
    api.login(automatic["manager"])
    assert api.post(f"/api/leaves/{first['id']}/reject").status_code == 200
    [row] = tab(api, automatic)["rejected"]
    assert row["auto_approved"] is False and row["decided_by_name"]
    worker_note = Notification.objects.get(user=automatic["worker"])
    assert "cofnął zgodę na Twój urlop" in notification_text(worker_note.kind, worker_note.payload)

    api.login(automatic["worker"])
    assert calendar(api, automatic, days)["leave_needs_approval"] is True
    assert calendar(api, automatic, days[2:])["leave_needs_approval"] is False
    assert ask(api, automatic, days[1:]).json()["status"] == "pending"
    note = Notification.objects.get(kind="leave_requested")
    assert "nie było wcześniej zgody" in notification_text(note.kind, note.payload)


def test_a_withdrawn_automatic_leave_can_be_asked_for_again(api, automatic):
    created = ask(api, automatic, automatic["days"]).json()
    assert api.post(f"/api/leaves/{created['id']}/cancel").status_code == 200
    assert Notification.objects.filter(user=automatic["manager"], kind="leave_cancelled").count() == 1
    assert ask(api, automatic, automatic["days"]).json()["status"] == "approved"


def test_the_main_locations_setting_decides(api, bakery):
    """An extra location that approves by itself has no say in a leave, and a manager's own leave stays their own."""
    rynek = Location.objects.create(company=bakery["company"], name="Rynek", leave_without_approval=True)
    bakery["employee"].extra_locations.add(rynek)
    api.login(bakery["worker"])
    mark(api, bakery, bakery["days"])
    assert ask(api, bakery, bakery["days"][:2]).json()["status"] == "pending"
    Location.objects.update(leave_without_approval=True)
    promote(bakery, Role.MANAGER)
    Notification.objects.all().delete()
    own = ask(api, bakery, bakery["days"][2:]).json()
    assert (own["status"], own["own_decision"]) == ("approved", True)
    assert not Notification.objects.exists() and not LeaveRequest.objects.get(pk=own["id"]).auto_approved


def test_code_from_before_the_setting_can_still_add_rows(bakery, waiting):
    """An older version put back does not name the new columns: the database fills them in."""
    with connection.cursor() as cursor:
        for table, column in (
            ("tenancy_location", "leave_without_approval"),
            ("leave_leaverequest", "auto_approved"),
        ):
            cursor.execute(
                "SELECT column_default FROM information_schema.columns WHERE table_name = %s AND column_name = %s",
                [table, column],
            )
            assert cursor.fetchone() == ("false",)


# ------------------------------------------------------------------------------------- opened by somebody else


def open_as(api, user, data, period, days):
    api.login(user)
    path = f"/api/periods/{period.pk}/availability/{data['employee'].pk}"
    return put(api, path, {"days": [{"date": str(day), "state": "neutral"} for day in days]})


def test_a_manager_of_an_extra_location_cannot_open_the_days_of_a_leave(api, bakery, waiting):
    days = bakery["days"]
    api.login(bakery["manager"]).post(f"/api/leaves/{waiting.pk}/approve")
    rynek = Location.objects.create(company=bakery["company"], name="Rynek")
    bakery["employee"].extra_locations.add(rynek)
    period = SchedulePeriod.objects.create(location=rynek, start=days[0], end=days[-1] + timedelta(days=3))
    teresa = manager_of(bakery, rynek)

    refused = open_as(api, teresa, bakery, period, days[:1])
    assert refused.status_code == 409 and "o którym nie decydujesz" in refused.json()["detail"]
    shown = api.get(f"/api/periods/{period.pk}/availability/{bakery['employee'].pk}").json()
    assert shown["leave"] == shown["locked"] == [str(day) for day in days]
    assert open_as(api, teresa, bakery, period, []).status_code == 200
    body = {"days": [{"date": str(period.end), "state": "prefer"}]}  # the other days stay hers to change
    assert put(api, f"/api/periods/{period.pk}/availability/{bakery['employee'].pk}", body).status_code == 200
    waiting.refresh_from_db()
    assert waiting.status == "approved" and waiting.dates == days

    # The owner decides about every leave; the manager who had approved this one learns about it.
    owner = manager_of(bakery, rynek)
    Membership.objects.filter(user=owner).update(role=Role.OWNER)
    assert open_as(api, owner, bakery, period, days[:1]).status_code == 200
    note = Notification.objects.get(user=bakery["manager"], kind="leave_cancelled")
    assert note.payload["days"] == [str(days[0])]
    assert "nie ma już urlopu" in notification_text(note.kind, note.payload)
    waiting.refresh_from_db()
    assert waiting.dates == days[1:]


def test_nobody_else_opens_the_days_of_a_managers_own_leave(api, bakery):
    promote(bakery, Role.MANAGER)
    days = bakery["days"]
    period = SchedulePeriod.objects.create(location=bakery["location"], start=days[0], end=days[-1])
    api.login(bakery["worker"])
    mark(api, bakery, days)
    ask(api, bakery, days)
    assert open_as(api, bakery["manager"], bakery, period, days[:1]).status_code == 409
    assert open_as(api, bakery["worker"], bakery, period, days[:1]).status_code == 200
    assert LeaveRequest.objects.get().dates == days[1:]


def test_a_request_offers_nothing_on_the_days_of_a_leave(bakery, waiting):
    """ "Nie mogę od 9 do 11" would open the rest of a day that is leave, and the save would be refused."""
    days = bakery["days"]
    AvailabilityDay.objects.create(employee=bakery["employee"], date=days[-1] + timedelta(days=1), state="cannot")
    seen = _Calendar(_SystemContext(bakery["company"]), bakery["employee"], days[0], days[-1] + timedelta(days=1))
    assert seen.offer(days[0], [("09:00", "11:00")]) is None
    assert seen.offer(days[-1] + timedelta(days=1), [("09:00", "11:00")]) is not None


def test_the_assistant_gets_no_leave_data(api, bakery, waiting):
    """Notifications about leave, and the fields of the calendars, stay out of what the model reads."""
    company, day = bakery["company"], str(bakery["days"][0])
    period = SchedulePeriod.objects.create(location=bakery["location"], start=bakery["days"][0], end=bakery["days"][-1])
    api.login(bakery["manager"])
    api.post(f"/api/leaves/{waiting.pk}/approve")
    api.post(f"/api/leaves/{waiting.pk}/reject")
    notify(company.pk, [bakery["manager"].pk], "leave_cancelled", {"employee_name": "Ola", "days": [day]})
    for user in (bakery["manager"], bakery["worker"]):
        notify(company.pk, [user.pk], "schedule_deleted", {})
    manager = manager_toolbox(bakery["manager"], company.pk, bakery["location"].pk)
    employee = employee_toolbox(bakery["worker"], company.pk)
    for box, kinds in (
        (manager, {"leave_requested", "leave_cancelled"}),
        (employee, {"leave_approved", "leave_rejected"}),
    ):
        user = bakery["manager"] if box is manager else bakery["worker"]
        assert kinds <= set(Notification.objects.filter(user=user).values_list("kind", flat=True))
        text, error = box.run("my_notifications", {})
        data = json.loads(text)
        assert not error and "urlop" not in text and "leave" not in text
        assert [row["kind"] for row in data["notifications"]] == ["schedule_deleted"] and data["unread"] == 1

    LeaveRequest.objects.update(status="approved", decided_by=None)
    rynek = Location.objects.create(company=company, name="Rynek")
    bakery["employee"].extra_locations.add(bakery["location"])
    bakery["employee"].home_location = rynek
    bakery["employee"].save()
    Membership.objects.filter(user=bakery["manager"]).update(role=Role.MANAGER)
    Membership.objects.get(user=bakery["manager"]).locations.add(bakery["location"])
    path = f"/api/periods/{period.pk}/availability/{bakery['employee'].pk}"
    api.login(bakery["manager"])
    seen = api.get(path).json()
    assert seen["leave"] and "leave" not in only_sent("/api/periods/{period_id}/availability/{employee_id}", seen)


def test_earlier_answers_reach_the_model_without_leave():
    said = f"Jasne. {marking.ON_LEAVE.format(days='pt. 08.01, pt. 15.01')} Tak już jest."
    assert without_leave(said) == "Jasne. Tak już jest."
    assert without_leave(calendars.ON_LEAVE.format(name="Ola", days="08.01")) == ""
    assert without_leave("Zmienię dyspozycje.") == "Zmienię dyspozycje." and without_leave(None) is None
