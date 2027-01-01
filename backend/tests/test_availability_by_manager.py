# ruff: noqa: F811  (the `shop` and `draft` fixtures are imported)
"""The manager (and the Grafikomat team) changes a person's availability (docs/plan.md, section 68)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.availability.models import AvailabilityDay, AvailabilitySubmission
from apps.notifications.models import Notification
from apps.notifications.services import notification_text, push_path
from apps.scheduling.models import Assignment, SchedulePeriod
from apps.staffing.models import EmployeeProfile
from apps.tenancy.models import Location, Membership, Role
from tests.conftest import at_once, next_phone
from tests.test_generation import MON, add_employee, shop  # noqa: F401  (fixture)
from tests.test_schedule_editing import draft  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


@pytest.fixture
def bakery(make_company, subscribe):
    data = make_company("Kłos")
    subscribe(data["company"])
    today = timezone.localdate()
    start = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
    data["start"], data["end"] = start, start + timedelta(days=27)
    data["period"] = SchedulePeriod.objects.create(location=data["location"], start=start, end=data["end"])
    return data


def url(data, employee=None, period=None):
    return f"/api/periods/{(period or data['period']).pk}/availability/{(employee or data['employee']).pk}"


def put(api, path, data):
    return api.client.put(path, data, content_type="application/json")


def day(date, state="cannot", **hours):
    return {"date": str(date), "state": state, **hours}


def marks(employee):
    return {d.date: (d.state, d.source) for d in AvailabilityDay.objects.filter(employee=employee)}


def another_location(data, name="Rynek"):
    other = Location.objects.create(company=data["company"], name=name)
    data["employee"].extra_locations.add(other)
    return other


def manager_of(data, *locations):
    user = User.objects.create_user(next_phone(), first_name="Teresa")
    Membership.objects.create(company=data["company"], user=user, role=Role.MANAGER).locations.set(locations)
    return user


def test_the_manager_marks_days_with_and_without_hours(api, bakery):
    start = bakery["start"]
    api.login(bakery["manager"])

    saved = put(
        api,
        url(bakery),
        {"days": [day(start), day(start + timedelta(days=1), "prefer", from_time="06:00", to_time="14:00")]},
    )

    assert saved.status_code == 200, saved.content
    body = saved.json()
    assert [(d["state"], d["from_time"], d["by_manager"], d["late"]) for d in body["days"]] == [
        ("cannot", None, True, False),
        ("prefer", "06:00:00", True, False),
    ]
    assert body["submitted_at"] is None and body["locked"] == body["leave"] == body["arranged"] == []
    assert api.get(url(bakery)).json() == body
    [row] = api.get(f"/api/periods/{bakery['period'].pk}/availability").json()["employees"]
    assert row == {k: v for k, v in body.items() if k not in ("locked", "leave", "arranged")}
    # The person sees the same calendar and may still correct it.
    api.login(bakery["worker"])
    calendar = f"/api/me/calendar?company_id={bakery['company'].pk}&start={start}&end={bakery['end']}"
    assert [d["state"] for d in api.get(calendar).json()["days"]] == ["cannot", "prefer"]
    mine = put(api, "/api/me/calendar", {"company_id": str(bakery["company"].pk), "days": [day(start, "neutral")]})
    assert mine.status_code == 204
    assert marks(bakery["employee"])[start] == ("neutral", "manual")


def test_the_grafikomat_team_changes_it_too_without_a_name(api, bakery):
    team = User.objects.create_user(next_phone(), first_name="Piotr", last_name="Zespołowy", is_support=True)

    assert put(api.login(team), url(bakery), {"days": [day(bakery["start"])]}).status_code == 200

    note = Notification.objects.get(user=bakery["worker"])
    assert "Kierownik zmienił Twoje dyspozycje" in notification_text(note.kind, note.payload)
    assert "Zespołowy" not in str(note.payload)


def test_one_notification_says_which_days_changed(api, bakery):
    start = bakery["start"]
    AvailabilityDay.objects.create(employee=bakery["employee"], date=start, state="cannot")
    api.login(bakery["manager"])

    # The first day is already so, and the third one has nothing to clear.
    put(
        api,
        url(bakery),
        {"days": [day(start), day(start + timedelta(days=1)), day(start + timedelta(days=2), "neutral")]},
    )

    note = Notification.objects.get(user=bakery["worker"])
    assert note.kind == "availability_set" and note.payload["days"] == [str(start + timedelta(days=1))]
    assert marks(bakery["employee"]) == {
        start: ("cannot", "manual"),
        start + timedelta(days=1): ("cannot", "manager"),
    }
    [shown] = (
        api.login(bakery["worker"])
        .get(f"/api/me/notifications?company_id={bakery['company'].pk}")
        .json()["notifications"]
    )
    assert shown["link"] == "availability" and shown["month"] == start.strftime("%Y-%m")
    assert push_path(note.kind, note.payload) == f"/kiedy-moge?miesiac={start:%Y-%m}"
    # The same again changes nothing, so nobody hears about it.
    api.login(bakery["manager"])
    assert put(api, url(bakery), {"days": [day(start + timedelta(days=1))]}).status_code == 200
    assert Notification.objects.filter(user=bakery["worker"]).count() == 1


def test_the_notification_names_a_few_days_and_counts_the_rest():
    days = [f"2027-01-{n:02d}" for n in range(1, 11)]
    assert notification_text("availability_set", {"days": days[:2]}) == (
        "Kierownik zmienił Twoje dyspozycje: pt. 1 stycznia, sob. 2 stycznia. Sprawdź je w „Kiedy mogę”."
    )
    assert "wt. 5 stycznia i jeszcze 5 dni." in notification_text("availability_set", {"days": days})
    # "Komplet" names the period, so only days of other months need naming.
    january = {"complete": True, "start": "2027-01-01", "end": "2027-01-31", "location_name": "Rynek"}
    text = notification_text("availability_set", {**january, "days": days})
    assert "na okres 1–31 stycznia (Rynek)" in text and "inne dni" not in text
    text = notification_text("availability_set", {**january, "days": [*days, "2027-03-02"]})
    assert "Zmienił też inne dni: wt. 2 marca. Nie musisz" in text


def test_complete_means_nobody_waits_for_the_person(api, bakery):
    other = another_location(bakery)
    same_days = SchedulePeriod.objects.create(location=other, start=bakery["start"], end=bakery["end"])
    api.login(bakery["manager"])

    body = put(api, url(bakery), {"days": [day(bakery["start"])], "complete": True}).json()

    assert body["submitted_at"] and body["submitted_by_manager"] is True
    assert AvailabilitySubmission.objects.filter(period=same_days, by_manager=True).exists()
    note = Notification.objects.get(user=bakery["worker"])
    assert "Nie musisz ich już wysyłać" in notification_text(note.kind, note.payload)
    overview = api.get(f"/api/manager/overview?company_id={bakery['company'].pk}").json()
    assert overview["locations"][0]["period"]["missing"] == []
    asked = api.post(f"/api/periods/{bakery['period'].pk}/ask-availability", {"only_missing": True}).json()
    assert asked["notified"] == 0
    mine = f"/api/me/availability?company_id={bakery['company'].pk}&period_id={bakery['period'].pk}"
    assert api.login(bakery["worker"]).get(mine).json()["submitted_by_manager"] is True
    # Ticked by mistake: taking it back waits for the person again.
    api.login(bakery["manager"])
    assert put(api, url(bakery), {"complete": False}).json()["submitted_at"] is None
    assert not AvailabilitySubmission.objects.exists()


def test_the_persons_own_answer_is_never_taken_back(api, bakery):
    AvailabilitySubmission.objects.create(employee=bakery["employee"], period=bakery["period"])
    api.login(bakery["manager"])
    assert put(api, url(bakery), {"complete": True}).json()["submitted_by_manager"] is False
    assert put(api, url(bakery), {"complete": False}).json()["submitted_at"]
    assert not Notification.objects.exists()


def test_the_managers_change_is_not_late(api, bakery):
    period = bakery["period"]
    period.availability_deadline = timezone.localdate() - timedelta(days=3)
    period.save()
    AvailabilityDay.objects.create(employee=bakery["employee"], date=bakery["start"], state="cannot")
    api.login(bakery["manager"])
    grid, overview = f"/api/periods/{period.pk}/availability", f"/api/manager/overview?company_id={period.company_id}"
    assert api.get(grid).json()["employees"][0]["late_days"] == 1

    put(api, url(bakery), {"days": [day(bakery["start"], "prefer"), day(bakery["end"])]})

    assert api.get(grid).json()["employees"][0]["late_days"] == 0
    assert api.get(overview).json()["locations"][0]["period"]["late_days"] == 0


def test_months_without_a_period_can_be_changed_too(api, bakery):
    """Piotr, 28.12.2026: "mogę dać tylko zmianę na pewien okres"."""
    before, after = timezone.localdate(), bakery["end"] + timedelta(days=40)
    api.login(bakery["manager"])

    saved = put(api, url(bakery), {"days": [day(before), day(after, "prefer")]})

    assert saved.status_code == 200, saved.content
    assert saved.json()["days"] == []  # the answer is the period's row of the grid
    asked = api.get(f"{url(bakery)}?start={before}&end={after}").json()
    assert [(d["date"], d["state"], d["late"]) for d in asked["days"]] == [
        (str(before), "cannot", False),
        (str(after), "prefer", False),
    ]
    assert Notification.objects.get(user=bakery["worker"]).payload["days"] == [str(before), str(after)]
    # Days of other months never count as changed after this period's deadline.
    bakery["period"].availability_deadline = before - timedelta(days=3)
    bakery["period"].save()
    AvailabilityDay.objects.filter(date=after).update(source="manual")
    asked = api.get(f"{url(bakery)}?start={before}&end={after}").json()
    assert asked["late_days"] == 0 and not any(d["late"] for d in asked["days"])


def test_too_far_too_many_past_days_and_wrong_hours_are_refused(api, bakery):
    today = timezone.localdate()
    now = SchedulePeriod.objects.create(location=bakery["location"], start=today - timedelta(days=2), end=today)
    api.login(bakery["manager"])

    assert put(api, url(bakery), {"days": [day(today + timedelta(days=400))]}).status_code == 400
    assert api.get(f"{url(bakery)}?start={today}&end={today + timedelta(days=400)}").status_code == 400
    assert api.get(f"{url(bakery)}?start={today}&end={today - timedelta(days=1)}").status_code == 400
    assert put(api, url(bakery), {"days": [day(bakery["start"], from_time="09:00")]}).status_code == 400
    past = put(api, url(bakery, period=now), {"days": [day(today - timedelta(days=1)), day(today)]})
    assert past.status_code == 409 and "minęły" in past.json()["detail"]
    assert put(api, url(bakery, period=now), {"days": [day(today)]}).status_code == 200
    assert api.get(url(bakery, period=now)).json()["locked"] == [
        str(today - timedelta(days=2)),
        str(today - timedelta(days=1)),
    ]
    assert set(marks(bakery["employee"])) == {today}


def test_an_arranged_schedule_stays_and_shows_the_new_problem(api, shop, draft):
    row = Assignment.objects.filter(shift__version=draft, employee__isnull=False).select_related("shift").first()
    period = draft.period
    assert period.status == "draft"
    api.login(shop["manager"])

    saved = put(api, url(shop, row.employee, period), {"days": [day(row.shift.date)]})

    assert saved.status_code == 200, saved.content
    row.refresh_from_db()
    assert row.employee_id is not None
    # The window says that this schedule is already arranged.
    assert saved.json()["locked"] == [] and str(row.shift.date) in saved.json()["arranged"]
    refused = api.post(f"/api/versions/{draft.pk}/publish")
    assert refused.status_code == 409 and "nie mogę" in refused.json()["detail"]


def test_days_arranged_by_another_manager_are_closed(api, bakery):
    other = another_location(bakery)
    start = bakery["start"]
    SchedulePeriod.objects.create(location=other, start=start, end=start + timedelta(days=6), status="published")
    api.login(manager_of(bakery, bakery["location"]))

    assert api.get(url(bakery)).json()["locked"] == [str(start + timedelta(days=i)) for i in range(7)]
    refused = put(api, url(bakery), {"days": [day(start)]})
    assert refused.status_code == 409 and "innego lokalu" in refused.json()["detail"]
    assert put(api, url(bakery), {"days": [day(start + timedelta(days=7))]}).status_code == 200
    # Whoever runs both locations sees that schedule and decides.
    api.login(manager_of(bakery, bakery["location"], other))
    both = api.get(url(bakery)).json()
    assert both["locked"] == [] and len(both["arranged"]) == 7
    assert put(api, url(bakery), {"days": [day(start)]}).status_code == 200


def test_who_may_not_change_it(api, bakery, make_company, subscribe):
    body = {"days": [day(bakery["start"])]}
    other = Location.objects.create(company=bakery["company"], name="Rynek")
    stranger = make_company("Obca")
    subscribe(stranger["company"])
    for user, status in (
        (bakery["worker"], 403),
        (manager_of(bakery, other), 403),
        (stranger["manager"], 404),
    ):
        api.login(user)
        assert put(api, url(bakery), body).status_code == status
        assert api.get(url(bakery)).status_code == status
    # A person of another company or location through my own period.
    api.login(bakery["manager"])
    elsewhere = add_employee(bakery["company"], other, [], "Ewa")
    assert put(api, url(bakery, stranger["employee"]), body).status_code == 404
    assert put(api, url(bakery, elsewhere), body).status_code == 404
    EmployeeProfile.objects.filter(pk=bakery["employee"].pk).update(is_active=False)
    assert put(api, url(bakery), body).status_code == 404
    EmployeeProfile.objects.filter(pk=bakery["employee"].pk).update(is_active=True)
    subscribe(bakery["company"], days=-1)
    assert put(api, url(bakery), body).status_code == 402
    assert api.get(url(bakery)).status_code == 200
    assert not AvailabilityDay.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_the_manager_and_the_person_save_the_same_day_at_once(bakery):
    from django.test import Client

    clients = []
    for user in (bakery["manager"], bakery["worker"]):
        client = Client()
        client.force_login(user)
        clients.append(client)
    start = bakery["start"]

    statuses = at_once(
        lambda: clients[0].put(url(bakery), {"days": [day(start)]}, content_type="application/json").status_code,
        lambda: (
            clients[1]
            .put(
                "/api/me/calendar",
                {"company_id": str(bakery["company"].pk), "days": [day(start, "prefer")]},
                content_type="application/json",
            )
            .status_code
        ),
    )

    assert sorted(statuses) == [200, 204]
    assert marks(bakery["employee"])[start] in {("cannot", "manager"), ("prefer", "manual")}
