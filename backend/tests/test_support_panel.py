"""The Grafikomat team's panel ("Panel zespołu", docs/plan.md section 62): every company, how far its setup has got
and its access, which the team sets without a code."""

from datetime import date, time, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.accounts.models import User
from apps.billing.models import AccessGrant, Subscription
from apps.billing.services import subscription_state
from apps.scheduling.models import SchedulePeriod, ScheduleVersion
from apps.staffing.models import EmployeeProfile, StaffingRule
from apps.tenancy.models import Invitation, Location, Membership, Role
from tests.conftest import next_phone

pytestmark = pytest.mark.django_db


@pytest.fixture
def team():
    return User.objects.create_user(next_phone(), first_name="Piotr", last_name="Zespołowy", is_support=True)


@pytest.fixture
def a(make_company, subscribe):
    company = make_company("A")
    subscribe(company["company"])
    return company


def staff(company) -> StaffingRule:
    return StaffingRule.objects.create(
        location=company["location"],
        weekday=0,
        shift_type=company["shift_type"],
        position=company["position"],
        count=1,
    )


def publish(location, start: date, end: date) -> SchedulePeriod:
    period = SchedulePeriod.objects.create(location=location, start=start, end=end, status="published")
    ScheduleVersion.objects.create(period=period, number=1, status=ScheduleVersion.Status.PUBLISHED)
    return period


def rows(api) -> dict[str, dict]:
    response = api.get("/api/support/companies")
    assert response.status_code == 200
    return {row["name"]: row for row in response.json()}


def test_the_panel_is_only_for_the_team(api, a):
    company_id = a["company"].pk
    paths = ["/api/support/companies", f"/api/support/companies/{company_id}"]

    for path in paths:
        assert api.get(path).status_code == 401
    assert api.post(f"/api/support/companies/{company_id}/access", {"until": "2027-03-31"}).status_code == 401

    api.login(a["manager"])
    for path in paths:
        response = api.get(path)
        assert response.status_code == 403
        assert response.json()["detail"] == "To jest panel zespołu Grafikomatu."
    assert api.post(f"/api/support/companies/{company_id}/access", {"until": "2027-03-31"}).status_code == 403
    assert not AccessGrant.objects.exists()


def test_the_team_sees_every_company_and_what_it_still_lacks(api, team, a, make_company):
    b = make_company("B")
    staff(b)
    publish(b["location"], date(2026, 12, 1), date(2026, 12, 31))
    publish(b["location"], date(2027, 1, 1), date(2027, 1, 31))
    Invitation.objects.create(location=a["location"], phone_e164=next_phone(), invited_by=a["manager"])

    found = rows(api.login(team))

    assert list(found) == ["A", "B"]
    row = found["A"]
    assert row["location_names"] == ["A – lokal"]
    assert row["ready_locations"] == 0
    assert row["people"] == 1
    assert row["pending_invitations"] == 1
    assert row["owners"] == [{"name": "Menedżer", "phone": a["manager"].phone_e164}]
    assert row["owner_invitations"] == []
    assert row["access"]["kind"] == "code"
    assert row["access"]["read_only"] is False
    assert row["published_until"] is None
    # No staffing yet.
    assert row["next_step"] == "set_up_locations"
    assert row["created_by_team"] is False

    assert found["B"]["ready_locations"] == 1
    assert found["B"]["published_until"] == "2027-01-31"
    # B has no access at all, which the team sees, but its setup is done.
    assert found["B"]["access"] == {"kind": "none", "ends_at": None, "read_only": True, "days_left": 0}
    assert found["B"]["next_step"] is None
    # Looking joins no company.
    assert not Membership.objects.filter(user=team).exists()


def test_a_company_the_team_registers_goes_step_by_step(api, team):
    api.login(team)
    company_id = api.post("/api/companies", {"name": "Kawiarnia Nowa"}).json()["id"]

    row = rows(api)["Kawiarnia Nowa"]
    assert row["created_by_team"] is True
    assert row["access"]["kind"] == "trial"
    # The team's own access does not count as the owner.
    assert row["owners"] == []
    assert row["next_step"] == "add_location"

    created = api.post("/api/locations", {"company_id": company_id, "name": "Rynek"})
    assert created.status_code == 201, created.json()
    location_id = created.json()["id"]
    assert rows(api)["Kawiarnia Nowa"]["next_step"] == "set_up_locations"

    location = Location.objects.get(pk=location_id)
    position = api.post(f"/api/locations/{location_id}/positions", {"name": "Barista"}).json()
    shift = api.post(
        f"/api/locations/{location_id}/shift-types", {"name": "Ranna", "start_time": "07:00", "end_time": "15:00"}
    )
    assert shift.status_code == 201, shift.json()
    StaffingRule.objects.create(
        location=location, weekday=0, shift_type_id=shift.json()["id"], position_id=position["id"], count=1
    )
    worker = User.objects.create_user(next_phone(), first_name="Ola")
    membership = Membership.objects.create(company=location.company, user=worker)
    EmployeeProfile.objects.create(membership=membership, home_location=location)
    assert rows(api)["Kawiarnia Nowa"]["next_step"] == "invite_owner"

    owner_phone = next_phone()
    invited = api.post(
        f"/api/locations/{location_id}/invitations",
        {"phone": owner_phone, "role": "owner", "first_name": "Jan", "last_name": "Kowalski"},
    )
    assert invited.status_code == 201, invited.json()
    row = rows(api)["Kawiarnia Nowa"]
    assert [(i["name"], i["phone"], i["location_name"]) for i in row["owner_invitations"]] == [
        ("Jan Kowalski", owner_phone, "Rynek")
    ]
    # Waiting for the owner does not stop the first schedule.
    assert row["next_step"] == "first_schedule"

    publish(location, date(2027, 1, 1), date(2027, 1, 31))
    assert rows(api)["Kawiarnia Nowa"]["next_step"] is None


def test_a_schedule_of_an_archived_location_does_not_count(api, team, a, make_company):
    staff(a)
    old = Location.objects.create(company=a["company"], name="Zamknięty", archived_at=timezone.now())
    publish(old, date(2026, 11, 1), date(2026, 11, 30))

    row = rows(api.login(team))["A"]

    assert row["location_names"] == ["A – lokal"]
    assert row["published_until"] is None
    assert row["next_step"] == "first_schedule"


def test_companies_are_in_the_polish_alphabet(api, team, make_company):
    for name in ["Zajazd", "Łąka", "Lipa", "Świt", "Mak", "Ćma"]:
        make_company(name)

    assert list(rows(api.login(team))) == ["Ćma", "Lipa", "Łąka", "Mak", "Świt", "Zajazd"]


def test_the_list_reads_all_companies_in_the_same_few_queries(api, team, make_company):
    api.login(team)
    make_company("A")
    rows(api)  # The session and the user are read once.
    with CaptureQueriesContext(connection) as few:
        rows(api)
    for name in ["B", "C", "D", "E"]:
        staff(make_company(name))
    with CaptureQueriesContext(connection) as many:
        assert len(rows(api)) == 5
    assert len(many) == len(few)


def test_the_detail_shows_each_location_step_by_step(api, team, a, make_company):
    company = a["company"]
    second = Location.objects.create(company=company, name="B – drugi")
    Location.objects.create(company=company, name="Stary", archived_at=timezone.now())
    staff(a)
    # The employee also works in the second location; a manager runs it.
    a["employee"].extra_locations.add(second)
    manager = User.objects.create_user(next_phone(), first_name="Ewa", last_name="Kierowniczka")
    membership = Membership.objects.create(company=company, user=manager, role=Role.MANAGER)
    membership.locations.add(second)
    today = timezone.localdate()
    SchedulePeriod.objects.create(location=a["location"], start=today, end=today + timedelta(days=6))

    response = api.login(team).get(f"/api/support/companies/{company.pk}")

    assert response.status_code == 200
    body = response.json()
    assert body["company"]["name"] == "A"
    assert body["archived_locations"] == 1
    first, other = body["locations"]
    assert (first["name"], first["positions"], first["shift_types"], first["staffing_rules"]) == ("A – lokal", 1, 1, 1)
    assert first["employees"] == 1
    assert first["missing"] == []
    assert first["managers"] == []
    assert first["period"] == {
        "start": today.isoformat(),
        "end": (today + timedelta(days=6)).isoformat(),
        "status": "collecting",
    }
    assert (other["name"], other["positions"], other["employees"]) == ("B – drugi", 0, 1)
    assert other["missing"] == ["positions", "shift_types", "staffing"]
    assert other["managers"] == [{"name": "Ewa Kierowniczka", "phone": manager.phone_e164}]
    assert other["period"] is None
    assert body["access_history"] == []
    assert not Membership.objects.filter(user=team).exists()


def test_the_detail_of_an_unknown_company_is_404(api, team):
    api.login(team)
    unknown = "6a1e0000-0000-4000-8000-00000000dead"
    assert api.get(f"/api/support/companies/{unknown}").status_code == 404
    assert api.post(f"/api/support/companies/{unknown}/access", {"until": "2027-03-31"}).status_code == 404


def test_the_team_sets_access_without_a_code(api, team, make_company):
    company = make_company("A")["company"]
    api.login(team)
    until = timezone.localdate() + timedelta(days=90)

    response = api.post(
        f"/api/support/companies/{company.pk}/access", {"until": until.isoformat(), "note": " opłacone "}
    )

    assert response.status_code == 200, response.json()
    body = response.json()
    assert body["kind"] == "team"
    assert body["read_only"] is False
    subscription = Subscription.objects.get(company=company)
    assert subscription.source == Subscription.Source.TEAM
    # The whole last day counts, so the manager's "Dostęp" shows that day.
    assert timezone.localtime(subscription.ends_at).date() == until
    assert timezone.localtime(subscription.ends_at).hour == 23
    grant = AccessGrant.objects.get(company=company)
    assert (grant.previous_ends_at, grant.granted_by, grant.note) == (None, team, "opłacone")

    # The company can change things again, and its owner sees plain access, not a trial.
    owner_view = api.login(Membership.objects.get(company=company, role=Role.OWNER).user).get(
        f"/api/companies/{company.pk}/subscription"
    )
    assert owner_view.json()["read_only"] is False
    assert owner_view.json()["trial"] is False

    detail = api.login(team).get(f"/api/support/companies/{company.pk}").json()
    [history] = detail["access_history"]
    assert history["by"] == "Piotr Zespołowy"
    assert history["note"] == "opłacone"
    assert history["previous_ends_at"] is None


def test_setting_access_again_keeps_what_it_was_before(api, team, make_company, subscribe):
    company = make_company("A")["company"]
    before = subscribe(company, days=-3).ends_at
    api.login(team)
    until = timezone.localdate() + timedelta(days=10)

    assert api.post(f"/api/support/companies/{company.pk}/access", {"until": until.isoformat()}).status_code == 200
    # Shorter than now is fine too: the team corrects a mistake.
    sooner = timezone.localdate() + timedelta(days=2)
    assert api.post(f"/api/support/companies/{company.pk}/access", {"until": sooner.isoformat()}).status_code == 200

    first, second = AccessGrant.objects.filter(company=company).order_by("created_at")
    assert first.previous_ends_at == before
    assert second.previous_ends_at == first.ends_at
    assert timezone.localtime(Subscription.objects.get(company=company).ends_at).date() == sooner


@pytest.mark.parametrize(
    ("days", "message"),
    [(-1, "Wybierz dzisiejszy albo późniejszy dzień."), (3 * 366 + 1, "Dostęp ustawisz najwyżej na 3 lata naprzód.")],
)
def test_access_only_from_today_and_at_most_three_years_ahead(api, team, make_company, days, message):
    company = make_company("A")["company"]
    until = timezone.localdate() + timedelta(days=days)

    response = api.login(team).post(f"/api/support/companies/{company.pk}/access", {"until": until.isoformat()})

    assert response.status_code == 400
    assert response.json()["detail"] == message
    assert not Subscription.objects.filter(company=company).exists()
    assert not AccessGrant.objects.exists()


def test_access_until_today_lasts_to_the_end_of_the_day(api, team, make_company):
    company = make_company("A")["company"]
    api.login(team).post(f"/api/support/companies/{company.pk}/access", {"until": timezone.localdate().isoformat()})

    ends_at = timezone.localtime(Subscription.objects.get(company=company).ends_at)
    assert (ends_at.date(), ends_at.time()) == (timezone.localdate(), time(23, 59, 59))
    assert subscription_state(company.pk).read_only is False
