"""Leave: "nie mogę" marked before anybody asked for availability, called leave by the employee and decided by the
manager (docs/plan.md 86)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.availability.models import AvailabilityDay
from apps.leave import services
from apps.leave.models import LeaveRequest
from apps.notifications.models import Notification
from apps.notifications.services import notification_text, push_path
from apps.scheduling.models import SchedulePeriod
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
    assert body["leaves"] == [{"id": str(waiting.pk), "status": "pending", "days": days}]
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
    assert text == ("Ola Nowak prosi o urlop: pon. 01.02 – śr. 03.02, śr. 10.02. Zatwierdź albo odrzuć w „Urlopy”.")
    scattered = {"days": [f"2027-02-{day:02d}" for day in (1, 3, 5, 7, 9)]}
    assert "pt. 05.02 i jeszcze 2 dni." in notification_text("leave_approved", scattered)


@pytest.mark.django_db(transaction=True)
def test_a_decision_waits_for_the_persons_own_change(api, bakery, waiting):
    """Withdrawn a moment before "Zatwierdź": the manager hears that it is gone."""
    first, second = behind(
        lambda: services.cancel(waiting, bakery["worker"]),
        lambda: services.decide(waiting, bakery["manager"], approve=True),
    )
    assert first.status == "cancelled" and second == 409
    assert not Notification.objects.filter(kind="leave_approved").exists()
