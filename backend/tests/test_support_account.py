"""The Grafikomat team's hidden account (`User.is_support`, docs/plan.md section 58): it opens every company as an
owner to set it up, and nobody in the company sees it."""

import pytest
from django.utils import timezone

from apps.accounts.models import SUPPORT_NAME, User
from apps.billing.models import Subscription
from apps.notifications.services import location_manager_ids
from apps.staffing.models import EmployeeProfile
from apps.tenancy.models import Company, Invitation, Membership, Role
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


@pytest.fixture
def b(make_company, subscribe):
    company = make_company("B")
    subscribe(company["company"])
    return company


def test_the_team_sees_every_company_as_an_owner(api, team, a, b):
    me = api.login(team).get("/api/me").json()

    assert me["support"] is True
    assert [(c["name"], c["role"], c["support"]) for c in me["companies"]] == [
        ("A", "owner", True),
        ("B", "owner", True),
    ]
    # Seeing the list joins nothing yet.
    assert not Membership.objects.filter(user=team).exists()

    owner = api.login(a["manager"]).get("/api/me").json()
    assert owner["support"] is False
    assert [(c["name"], c["support"]) for c in owner["companies"]] == [("A", False)]


def test_a_company_where_the_team_account_really_works_keeps_its_role(api, team, a, b):
    Membership.objects.create(company=a["company"], user=team, role=Role.MANAGER)

    companies = api.login(team).get("/api/me").json()["companies"]

    assert [(c["name"], c["role"], c["support"]) for c in companies] == [
        ("A", "manager", False),
        ("B", "owner", True),
    ]


def test_the_team_opens_a_company_as_a_hidden_owner_and_can_set_it_up(api, team, a):
    api.login(team)

    overview = api.get(f"/api/manager/overview?company_id={a['company'].pk}")
    assert overview.status_code == 200
    assert overview.json()["role"] == "owner"
    membership = Membership.objects.get(user=team, company=a["company"])
    assert membership.hidden and membership.role == Role.OWNER

    created = api.post(f"/api/locations/{a['location'].pk}/positions", {"name": "Piekarz"})
    assert created.status_code == 201
    # A second request reuses the same access.
    assert api.get(f"/api/manager/overview?company_id={a['company'].pk}").status_code == 200
    assert Membership.objects.filter(user=team).count() == 1


def test_an_ordinary_owner_still_gets_404_from_another_company(api, a, b):
    api.login(a["manager"])

    assert api.get(f"/api/manager/overview?company_id={b['company'].pk}").status_code == 404
    assert api.get(f"/api/locations/{b['location'].pk}/setup").status_code == 404
    assert not Membership.objects.filter(user=a["manager"], company=b["company"]).exists()


def test_nobody_in_the_company_sees_the_team(api, team, a):
    api.login(team).get(f"/api/manager/overview?company_id={a['company'].pk}")

    api.login(a["manager"])
    people = api.get(f"/api/locations/{a['location'].pk}/employees").json()
    assert [p["first_name"] for p in people] == ["Pracownik"]
    overview = api.get(f"/api/manager/overview?company_id={a['company'].pk}").json()
    assert overview["locations"][0]["employees"] == 1
    # Notifications for the location's managers do not reach the team.
    assert location_manager_ids(a["location"]) == [a["manager"].pk]


def test_the_team_cannot_put_itself_on_the_schedule(api, team, a):
    response = api.login(team).post(f"/api/locations/{a['location'].pk}/employees/me")

    assert response.status_code == 403
    assert not EmployeeProfile.objects.filter(membership__user=team).exists()


def test_taking_the_flag_off_ends_the_access_at_once(api, team, a):
    api.login(team).get(f"/api/manager/overview?company_id={a['company'].pk}")
    team.is_support = False
    team.save(update_fields=["is_support"])

    assert api.get(f"/api/manager/overview?company_id={a['company'].pk}").status_code == 404
    assert api.get(f"/api/locations/{a['location'].pk}/setup").status_code == 404
    me = api.get("/api/me").json()
    assert me["support"] is False and me["companies"] == []


def test_the_team_registers_a_company_for_someone_else_with_a_trial_each_time(api, team):
    api.login(team)

    first = api.post("/api/companies", {"name": "Kawiarnia Ziarno"})
    second = api.post("/api/companies", {"name": "Bistro Pod Mostem"})

    assert first.status_code == second.status_code == 201
    assert first.json()["trial"] and second.json()["trial"]
    assert Subscription.objects.count() == 2
    assert set(Membership.objects.filter(user=team).values_list("role", "hidden")) == {(Role.OWNER, True)}


def test_the_team_invites_the_owner_who_then_runs_the_company(api, team, a):
    api.login(team)
    phone = next_phone()

    response = api.post(
        f"/api/locations/{a['location'].pk}/invitations", {"phone": phone, "role": "owner", "first_name": "Ola"}
    )
    assert response.status_code == 201
    assert response.json()["role"] == "owner"

    client = User.objects.create_user(phone)
    api.login(client)
    [invitation] = api.get("/api/me/invitations").json()
    assert invitation["role"] == "owner"
    assert invitation["invited_by_name"] == SUPPORT_NAME
    assert api.post(f"/api/invitations/{invitation['id']}/accept").status_code == 200

    membership = Membership.objects.get(user=client)
    assert membership.role == Role.OWNER and not membership.hidden
    assert not EmployeeProfile.objects.filter(membership=membership).exists()
    assert [c["role"] for c in api.get("/api/me").json()["companies"]] == ["owner"]
    # The team keeps its hidden access.
    assert Membership.objects.get(user=team, company=a["company"]).hidden


def test_only_the_team_invites_an_owner(api, a):
    api.login(a["manager"])

    response = api.post(f"/api/locations/{a['location'].pk}/invitations", {"phone": next_phone(), "role": "owner"})

    assert response.status_code == 403
    assert not Invitation.objects.exists()


def test_a_manager_who_accepts_an_owner_invitation_runs_every_location(api, team, a):
    deputy = User.objects.create_user(next_phone(), first_name="Ewa")
    membership = Membership.objects.create(company=a["company"], user=deputy, role=Role.MANAGER)
    membership.locations.add(a["location"])
    api.login(team)
    invited = api.post(f"/api/locations/{a['location'].pk}/invitations", {"phone": deputy.phone_e164, "role": "owner"})
    assert invited.status_code == 201

    api.login(deputy)
    assert api.post(f"/api/invitations/{invited.json()['id']}/accept").status_code == 200

    membership.refresh_from_db()
    assert membership.role == Role.OWNER
    assert not membership.locations.exists()
    # An owner cannot be invited as an owner again.
    api.login(team)
    again = api.post(f"/api/locations/{a['location'].pk}/invitations", {"phone": deputy.phone_e164, "role": "owner"})
    assert again.status_code == 409


def test_the_team_account_joining_for_real_becomes_visible(api, team, a):
    api.login(team).get(f"/api/manager/overview?company_id={a['company'].pk}")
    api.login(a["manager"])
    invited = api.post(f"/api/locations/{a['location'].pk}/invitations", {"phone": team.phone_e164})

    api.login(team)
    assert api.post(f"/api/invitations/{invited.json()['id']}/accept").status_code == 200

    membership = Membership.objects.get(user=team, company=a["company"])
    assert not membership.hidden and membership.role == Role.EMPLOYEE
    assert EmployeeProfile.objects.filter(membership=membership).exists()


def test_the_team_opens_a_company_that_once_removed_its_person(api, team, a):
    """Somebody of the team worked there and was removed; the membership stayed for the schedule history."""
    membership = Membership.objects.create(company=a["company"], user=team, role=Role.EMPLOYEE)
    profile = EmployeeProfile.objects.create(
        membership=membership, home_location=a["location"], is_active=False, removed_at=timezone.now()
    )
    api.login(team)
    assert [(c["name"], c["role"], c["support"]) for c in api.get("/api/me").json()["companies"]] == [
        ("A", "owner", True)
    ]

    assert api.get(f"/api/manager/overview?company_id={a['company'].pk}").status_code == 200

    membership.refresh_from_db()
    assert (membership.role, membership.hidden) == (Role.OWNER, True)
    profile.refresh_from_db()
    assert profile.removed_at is not None  # still off the schedule


def test_changes_by_the_team_are_signed_as_the_team(api, team, a):
    phone = next_phone()
    api.login(team).post(f"/api/locations/{a['location'].pk}/invitations", {"phone": phone})

    assert team.shown_name == SUPPORT_NAME
    assert a["manager"].shown_name == "Menedżer"
    # The record keeps who exactly it was.
    assert Invitation.objects.get().invited_by == team


def test_hidden_access_is_no_owner_when_the_real_owner_deletes_the_account(api, team, a):
    api.login(team).get(f"/api/manager/overview?company_id={a['company'].pk}")
    deputy = User.objects.create_user(next_phone(), first_name="Ewa", last_name="Zastępczyni")
    Membership.objects.create(company=a["company"], user=deputy, role=Role.MANAGER)

    [handover] = api.login(a["manager"]).get("/api/me/account-deletion").json()["handovers"]

    # The team neither counts as another owner nor can take the company over.
    assert [c["name"] for c in handover["candidates"]] == ["Ewa Zastępczyni"]


def test_deleting_a_team_account_needs_no_handovers(api, team, a, b):
    api.login(team)
    for shop in (a, b):
        api.get(f"/api/manager/overview?company_id={shop['company'].pk}")

    assert api.get("/api/me/account-deletion").json()["handovers"] == []
    assert api.post("/api/me/delete-account", {}).status_code == 204

    assert not User.objects.filter(pk=team.pk).exists()
    assert Company.objects.count() == 2
    assert Membership.objects.filter(company=a["company"], role=Role.OWNER).get().user == a["manager"]
