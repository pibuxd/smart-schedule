"""Invitations: the manager invites by phone number, the invited person accepts or declines in the app."""

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.staffing.models import EmployeeProfile
from apps.tenancy import invitations
from apps.tenancy.models import Invitation, InvitationStatus, Location, Membership, Role
from tests.conftest import at_once

pytestmark = pytest.mark.django_db

PHONE = "+48602300400"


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


def invite(api, location, phone=PHONE, **fields):
    return api.post(f"/api/locations/{location.id}/invitations", {"phone": phone, **fields})


# --- the manager's side -------------------------------------------------------------------------------


def test_manager_invites_by_phone_number_and_no_sms_is_sent(api, a, sms_outbox):
    api.login(a["manager"])

    response = invite(api, a["location"], "602 300 400", first_name="Ewa", last_name="Lis")

    assert response.status_code == 201
    body = response.json()
    assert body["phone"] == PHONE
    assert body["status"] == "pending"
    assert body["role"] == "employee"
    assert sms_outbox == []
    invitation = Invitation.objects.get()
    assert invitation.company == a["company"]
    assert invitation.invited_by == a["manager"]

    listed = api.get(f"/api/locations/{a['location'].id}/invitations").json()
    assert [row["id"] for row in listed] == [body["id"]]


def test_manager_invites_a_number_from_another_country(api, a):
    api.login(a["manager"])

    response = invite(api, a["location"], "+380 50 123 45 67", first_name="Olena")
    assert response.status_code == 201
    assert response.json()["phone"] == "+380501234567"

    # Without its code the number reads as a wrong Polish one, and the message says how to write it.
    wrong = invite(api, a["location"], "050 123 4567")
    assert wrong.status_code == 400
    assert "+380" in wrong.json()["detail"]
    # A foreign landline cannot get the SMS code.
    landline = invite(api, a["location"], "+49 30 901820")
    assert landline.status_code == 400 and "komórki" in landline.json()["detail"]
    # Unless the superadmin has added that number (a real mobile the number data misreads): then it is invited.
    User.objects.create_user("+49 30 901820")
    assert invite(api, a["location"], "+49 30 901820").status_code == 201


def test_one_pending_invitation_per_location_and_number(api, a):
    api.login(a["manager"])
    assert invite(api, a["location"]).status_code == 201

    response = invite(api, a["location"])
    assert response.status_code == 409
    assert "oczekujące zaproszenie" in response.json()["detail"]
    assert Invitation.objects.count() == 1

    # The same number can be invited to another location of the company.
    other = Location.objects.create(company=a["company"], name="Drugi lokal")
    assert invite(api, other).status_code == 201


@pytest.mark.parametrize(
    ("first", "second", "word"), [("employee", "manager", "pracownik"), ("manager", "employee", "kierownik")]
)
def test_a_number_waiting_in_the_other_role_says_what_to_do(api, a, first, second, word):
    api.login(a["manager"])
    assert invite(api, a["location"], role=first).status_code == 201

    refused = invite(api, a["location"], role=second)
    assert refused.status_code == 409
    problem = refused.json()["detail"]
    assert f"jako {word}. Gdy ta osoba je przyjmie, zaproś ją jeszcze raz" in problem
    assert invitations.short_problem(problem) == f"ma już zaproszenie jako {word}"

    # And that way works.
    person = User.objects.create_user(PHONE)
    api.login(person)
    assert api.post(f"/api/invitations/{Invitation.objects.get().id}/accept").status_code == 200
    api.login(a["manager"])
    assert invite(api, a["location"], role=second).status_code == 201
    api.login(person)
    waiting = Invitation.objects.get(status=InvitationStatus.PENDING)
    assert api.post(f"/api/invitations/{waiting.id}/accept").status_code == 200
    membership = Membership.objects.get(user=person)
    assert membership.role == Role.MANAGER and list(membership.locations.all()) == [a["location"]]
    assert membership.employee_profile.works_in(a["location"])


def test_invalid_phone_number_is_refused(api, a):
    api.login(a["manager"])
    assert invite(api, a["location"], "12345").status_code == 400
    assert invite(api, a["location"], "+49 30 901820").status_code == 400


def test_person_already_working_here_cannot_be_invited_again(api, a):
    api.login(a["manager"])

    response = invite(api, a["location"], a["worker"].phone_e164)

    assert response.status_code == 409
    assert "już pracuje w tym lokalu" in response.json()["detail"]


def test_person_from_another_location_gets_this_one_as_an_extra_location(api, a):
    """docs/plan.md, section 27: one number, several locations of the company; the main location stays."""
    other = Location.objects.create(company=a["company"], name="Rynek")
    api.login(a["manager"])  # the owner manages every location
    assert invite(api, other, a["worker"].phone_e164).status_code == 201

    api.login(a["worker"])
    assert api.post(f"/api/invitations/{Invitation.objects.get().id}/accept").status_code == 200

    profile = EmployeeProfile.objects.get(membership__user=a["worker"])
    assert profile.home_location == a["location"]
    assert set(profile.extra_locations.all()) == {other}
    assert profile.works_in(other) and profile.works_in(a["location"])
    # Now this location cannot invite the person again either.
    api.login(a["manager"])
    assert invite(api, other, a["worker"].phone_e164).status_code == 409


def test_employee_cannot_invite_or_see_invitations(api, a):
    api.login(a["worker"])

    assert invite(api, a["location"]).status_code == 403
    assert api.get(f"/api/locations/{a['location'].id}/invitations").status_code == 403


def test_manager_handles_only_assigned_locations(api, a):
    other = Location.objects.create(company=a["company"], name="Drugi lokal")
    manager = User.objects.create_user("+48602300499")
    membership = Membership.objects.create(company=a["company"], user=manager, role=Role.MANAGER)
    membership.locations.add(other)
    api.login(manager)

    assert invite(api, other).status_code == 201
    assert invite(api, a["location"]).status_code == 403
    # Only the owner invites other managers.
    assert invite(api, other, "+48602300401", role="manager").status_code == 403


def test_manager_cancels_a_pending_invitation(api, a):
    api.login(a["manager"])
    invitation_id = invite(api, a["location"]).json()["id"]

    response = api.post(f"/api/invitations/{invitation_id}/cancel")

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["decided_at"] is not None
    assert api.post(f"/api/invitations/{invitation_id}/cancel").status_code == 409
    # After cancelling, the number can be invited again.
    assert invite(api, a["location"]).status_code == 201


def test_other_company_gets_404_on_every_invitation_endpoint(api, a, b):
    api.login(a["manager"])
    invitation_id = invite(api, a["location"]).json()["id"]

    api.login(b["manager"])
    assert api.get(f"/api/locations/{a['location'].id}/invitations").status_code == 404
    assert invite(api, a["location"], "+48602300401").status_code == 404
    assert api.post(f"/api/invitations/{invitation_id}/cancel").status_code == 404
    assert api.post(f"/api/invitations/{invitation_id}/accept").status_code == 404
    assert api.post(f"/api/invitations/{invitation_id}/decline").status_code == 404
    assert Invitation.objects.get().status == InvitationStatus.PENDING


def test_invitation_endpoints_need_login(api, a):
    invitation = Invitation.objects.create(location=a["location"], phone_e164=PHONE)

    assert invite(api, a["location"]).status_code == 401
    assert api.get(f"/api/locations/{a['location'].id}/invitations").status_code == 401
    assert api.post(f"/api/invitations/{invitation.id}/accept").status_code == 401
    assert api.post(f"/api/invitations/{invitation.id}/cancel").status_code == 401


# --- the invited person's side ------------------------------------------------------------------------


def test_invited_person_sees_the_invitation_and_accepts_it(api, a):
    api.login(a["manager"])
    invitation_id = invite(api, a["location"], first_name="Ewa", last_name="Lis").json()["id"]
    user = User.objects.create_user(PHONE)
    api.login(user)

    listed = api.get("/api/me/invitations").json()
    assert len(listed) == 1
    assert listed[0]["company_name"] == "A"
    assert listed[0]["location_name"] == a["location"].name
    # The name as the manager wrote it: a person without a name yet sees whom the invitation is for.
    assert listed[0]["first_name"] == "Ewa"
    assert "last_name" not in listed[0]
    assert api.get("/api/me").json()["pending_invitations"] == 1

    response = api.post(f"/api/invitations/{invitation_id}/accept")
    assert response.status_code == 200

    membership = Membership.objects.get(user=user)
    assert membership.company == a["company"]
    assert membership.role == Role.EMPLOYEE
    profile = EmployeeProfile.objects.get(membership=membership)
    assert profile.home_location == a["location"]
    user.refresh_from_db()
    assert user.full_name == "Ewa Lis"

    me = api.get("/api/me").json()
    assert me["pending_invitations"] == 0
    assert [(c["name"], c["role"]) for c in me["companies"]] == [("A", "employee")]
    assert api.get("/api/me/invitations").json() == []
    assert api.post(f"/api/invitations/{invitation_id}/accept").status_code == 409


def test_accepting_does_not_overwrite_an_existing_name(api, a):
    Invitation.objects.create(location=a["location"], phone_e164=PHONE, first_name="Ewka", last_name="L.")
    user = User.objects.create_user(PHONE, first_name="Ewa", last_name="Lis")
    api.login(user)

    api.post(f"/api/invitations/{Invitation.objects.get().id}/accept")

    user.refresh_from_db()
    assert user.full_name == "Ewa Lis"


def test_declining_creates_nothing_and_allows_a_new_invitation(api, a):
    api.login(a["manager"])
    invitation_id = invite(api, a["location"]).json()["id"]
    user = User.objects.create_user(PHONE)
    api.login(user)

    response = api.post(f"/api/invitations/{invitation_id}/decline")

    assert response.status_code == 200
    assert not Membership.objects.filter(user=user).exists()
    assert Invitation.objects.get().status == InvitationStatus.DECLINED
    assert api.post(f"/api/invitations/{invitation_id}/accept").status_code == 409

    api.login(a["manager"])
    assert invite(api, a["location"]).status_code == 201


def test_cancelled_invitation_cannot_be_accepted(api, a):
    invitation = Invitation.objects.create(
        location=a["location"], phone_e164=PHONE, status=InvitationStatus.CANCELLED, decided_at=timezone.now()
    )
    user = User.objects.create_user(PHONE)
    api.login(user)

    assert api.get("/api/me/invitations").json() == []
    assert api.post(f"/api/invitations/{invitation.id}/accept").status_code == 409
    assert not Membership.objects.filter(user=user).exists()


def test_only_the_invited_number_can_answer(api, a):
    invitation = Invitation.objects.create(location=a["location"], phone_e164=PHONE)
    api.login(User.objects.create_user("+48602300401"))

    assert api.post(f"/api/invitations/{invitation.id}/accept").status_code == 404
    assert api.post(f"/api/invitations/{invitation.id}/decline").status_code == 404
    # A manager of the company cannot accept on the person's behalf either.
    api.login(a["manager"])
    assert api.post(f"/api/invitations/{invitation.id}/accept").status_code == 404
    assert Invitation.objects.get().status == InvitationStatus.PENDING


def test_owner_invites_a_manager_for_a_location(api, a):
    api.login(a["manager"])
    invitation_id = invite(api, a["location"], role="manager").json()["id"]
    user = User.objects.create_user(PHONE)
    api.login(user)

    assert api.post(f"/api/invitations/{invitation_id}/accept").status_code == 200

    membership = Membership.objects.get(user=user)
    assert membership.role == Role.MANAGER
    assert list(membership.locations.all()) == [a["location"]]
    assert not EmployeeProfile.objects.filter(membership=membership).exists()
    # The new manager can now invite employees to that location.
    assert invite(api, a["location"], "+48602300401").status_code == 201


def test_a_manager_invited_to_every_location_gets_them_all(api, a):
    """A manager of four locations sees all four invitations, also those sent after the first ones were accepted."""
    places = [a["location"], *(Location.objects.create(company=a["company"], name=f"Lokal {i}") for i in range(3))]
    person = User.objects.create_user(PHONE)

    def waiting():
        api.login(person)
        rows = api.get("/api/me/invitations").json()
        assert api.get("/api/me").json()["pending_invitations"] == len(rows)
        return rows

    api.login(a["manager"])
    for place in places[:2]:
        assert invite(api, place, role="manager").status_code == 201
    assert [i["location_name"] for i in waiting()] == [place.name for place in places[:2]]
    for i in waiting():
        assert api.post(f"/api/invitations/{i['id']}/accept").status_code == 200
    api.login(a["manager"])
    for place in places[2:]:
        assert invite(api, place, role="manager").status_code == 201
    assert [i["location_name"] for i in waiting()] == [place.name for place in places[2:]]
    for i in waiting():
        assert api.post(f"/api/invitations/{i['id']}/accept").status_code == 200

    overview = api.get(f"/api/manager/overview?company_id={a['company'].id}").json()
    assert {row["name"] for row in overview["locations"]} == {place.name for place in places}


def test_employee_invited_as_manager_keeps_the_employee_profile(api, a):
    api.login(a["manager"])
    invitation_id = invite(api, a["location"], a["worker"].phone_e164, role="manager").json()["id"]
    api.login(a["worker"])

    assert api.post(f"/api/invitations/{invitation_id}/accept").status_code == 200

    membership = Membership.objects.get(user=a["worker"])
    assert membership.role == Role.MANAGER
    assert membership.employee_profile == a["employee"]


def test_person_can_belong_to_two_companies(api, a, b):
    Invitation.objects.create(location=b["location"], phone_e164=a["worker"].phone_e164)
    api.login(a["worker"])

    api.post(f"/api/invitations/{Invitation.objects.get().id}/accept")

    assert sorted(c["name"] for c in api.get("/api/me").json()["companies"]) == ["A", "B"]


@pytest.mark.django_db(transaction=True)
def test_a_manager_accepts_work_in_two_locations_at_once(a):
    """Two cards on the invitations screen, both tapped before the first one answered."""
    second = Location.objects.create(company=a["company"], name="Druga")
    user = User.objects.create_user(PHONE)
    Membership.objects.create(company=a["company"], user=user, role=Role.MANAGER)
    both = [Invitation.objects.create(location=place, phone_e164=PHONE) for place in (a["location"], second)]

    at_once(*(lambda i=i: invitations.accept_invitation(i.pk, user) for i in both))

    profile = EmployeeProfile.objects.get(membership__user=user)
    assert {profile.home_location, *profile.extra_locations.all()} == {a["location"], second}


# --- read-only mode -----------------------------------------------------------------------------------


def test_expired_company_cannot_invite_but_invited_people_can_still_answer(api, a, subscribe):
    api.login(a["manager"])
    invitation_id = invite(api, a["location"]).json()["id"]
    subscribe(a["company"], days=-1)

    response = invite(api, a["location"], "+48602300401")
    assert response.status_code == 402
    assert "tylko oglądać" in response.json()["detail"]
    assert api.post(f"/api/invitations/{invitation_id}/cancel").status_code == 402
    assert api.get(f"/api/locations/{a['location'].id}/invitations").status_code == 200

    api.login(User.objects.create_user(PHONE))
    assert api.post(f"/api/invitations/{invitation_id}/accept").status_code == 200


def test_company_without_any_code_is_read_only(api, make_company):
    company = make_company("Bez kodu")
    api.login(company["manager"])

    response = invite(api, company["location"])
    assert response.status_code == 402
    assert "nie ma jeszcze kodu" in response.json()["detail"]
