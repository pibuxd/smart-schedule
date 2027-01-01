"""An invited employee works in the location before accepting (docs/plan.md, section 69): the manager sets them up and
puts them in the schedule like anyone else, and the person takes the same profile over by accepting."""

# ruff: noqa: F811  (the `shop` and `draft` fixtures are imported)

import re
from importlib import import_module

import pytest
from django.apps import apps
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.availability.models import AvailabilityDay
from apps.notifications.models import Notification
from apps.notifications.services import notification_text, notify, push_path
from apps.pay.models import PersonalRate
from apps.scheduling.generation import request_generation, run_generation
from apps.scheduling.models import Assignment
from apps.staffing import removal
from apps.staffing.models import EmployeeProfile, Position
from apps.tenancy import invitations, testers
from apps.tenancy.models import Company, Invitation, InvitationStatus, Location, Membership, Role
from tests.conftest import at_once, behind
from tests.test_generation import FAST, MON, _ctx, shop  # noqa: F401  (fixture)
from tests.test_schedule_editing import draft  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

PHONE = "+48602300400"
OTHER = "+48602300401"
ACCOUNT = "PL 61 1090 1014 0000 0712 1981 2874"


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


@pytest.fixture
def rynek(a):
    return Location.objects.create(company=a["company"], name="Rynek")


def invite(api, data, phone=PHONE, location=None, status=201, **fields):
    """The owner invites; the employee's row on the people list ({} for a manager)."""
    location = location or data["location"]
    api.login(data["manager"])
    response = api.post(f"/api/locations/{location.pk}/invitations", {"phone": phone, **fields})
    assert response.status_code == status, response.json()
    return row(api, phone, location)


def people(api, location) -> list[dict]:
    return api.get(f"/api/locations/{location.pk}/employees").json()


def row(api, phone, location) -> dict:
    return next((p for p in people(api, location) if p["phone"] == phone), {})


def edit(api, employee, **fields):
    return api.patch(f"/api/employees/{employee['id']}", fields)


def answer(api, user, action="accept", location=None):
    waiting = Invitation.objects.filter(phone_e164=user.phone_e164, status=InvitationStatus.PENDING)
    if location is not None:
        waiting = waiting.filter(location=location)
    api.login(user)
    return api.post(f"/api/invitations/{waiting.get().pk}/{action}")


def remove(api, employee, location):
    return api.client.delete(f"/api/employees/{employee['id']}?location_id={location.pk}")


def stand_ins():
    return User.objects.exclude(invited_phone="")


# --- on the list and editable from the moment of inviting ---------------------------------------------


def test_an_invited_person_is_on_the_list_at_once(api, a):
    invited = invite(api, a, first_name="Ewa", last_name="Lis", position_ids=[str(a["position"].pk)])

    assert (invited["first_name"], invited["last_name"], invited["phone"]) == ("Ewa", "Lis", PHONE)
    assert invited["invited"] is True and invited["is_active"] is True
    assert invited["invitation_id"] == str(Invitation.objects.get().pk)
    assert invited["position_ids"] == [str(a["position"].pk)]
    working = row(api, a["worker"].phone_e164, a["location"])
    assert working["invited"] is False and working["invitation_id"] is None


def test_everything_about_an_invited_person_can_be_set(api, a):
    invited = invite(api, a, first_name="Ewka")
    baker = Position.objects.create(location=a["location"], name="Piekarz")

    changed = edit(
        api,
        invited,
        first_name="Ewa",
        last_name="Lis",
        position_ids=[str(baker.pk)],
        experience=3,
        max_hours_month=160,
        target_hours_month=120,
        bank_account=ACCOUNT,
    )
    rate = api.post(f"/api/employees/{invited['id']}/rates", {"position_id": str(baker.pk), "hourly_rate": "32.50"})

    assert changed.status_code == 200 and rate.status_code in (200, 201), rate.json()
    saved = row(api, PHONE, a["location"])
    assert (saved["first_name"], saved["last_name"]) == ("Ewa", "Lis")
    assert saved["position_ids"] == [str(baker.pk)] and saved["experience"] == 3
    assert (saved["max_hours_month"], saved["target_hours_month"]) == (160, 120)
    assert saved["bank_account"] == ACCOUNT and saved["other_company"] is False
    assert PersonalRate.objects.get().employee_id == EmployeeProfile.objects.get(pk=invited["id"]).pk
    # The person sees the corrected name on the invitation.
    api.login(User.objects.create_user(PHONE))
    assert Invitation.objects.get().first_name == "Ewa" and Invitation.objects.get().last_name == "Lis"
    # Nobody to tell about the bank account yet.
    assert not Notification.objects.exists()


def test_other_companies_and_locations_cannot_touch_an_invited_person(api, a, b, rynek):
    invited = invite(api, a)

    api.login(b["manager"])
    assert edit(api, invited, first_name="Ola").status_code == 404
    assert edit(api, invited, phone=OTHER).status_code == 404
    assert remove(api, invited, a["location"]).status_code == 404
    elsewhere = User.objects.create_user("+48602300499")
    Membership.objects.create(company=a["company"], user=elsewhere, role=Role.MANAGER).locations.add(rynek)
    api.login(elsewhere)
    assert edit(api, invited, first_name="Ola").status_code == 403
    assert edit(api, invited, phone=OTHER).status_code == 403
    api.login(a["worker"])
    assert edit(api, invited, first_name="Ola").status_code == 403
    assert User.objects.get(invited_phone=PHONE).first_name == ""


def test_the_company_learns_nothing_about_an_existing_account(api, a, b):
    """The number may already be somebody's account, in another company or none."""
    account = User.objects.create_user(PHONE, first_name="Ewa", last_name="Lis", bank_account=ACCOUNT)
    Membership.objects.create(company=b["company"], user=account)

    invited = invite(api, a, first_name="Pani Ewa")

    assert (invited["first_name"], invited["last_name"]) == ("Pani Ewa", "")
    assert invited["bank_account"] == "" and invited["other_company"] is False
    assert edit(api, invited, first_name="Ewelina", bank_account="11 2222").status_code == 200
    account.refresh_from_db()
    assert (account.first_name, account.bank_account) == ("Ewa", ACCOUNT)
    # And the person has no access until they accept.
    api.login(account)
    assert [c["name"] for c in api.get("/api/me").json()["companies"]] == ["B"]
    assert api.get(f"/api/me/schedule?company_id={a['company'].pk}").status_code == 404


def test_the_stand_in_is_never_an_account(api, a):
    invite(api, a)
    stand_in = stand_ins().get()

    assert not stand_in.is_active and not stand_in.has_usable_password() and stand_in.phone_e164.startswith("~")
    assert str(stand_in) == PHONE
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.filter(pk=stand_in.pk).update(is_active=True)


# --- the phone number ---------------------------------------------------------------------------------


def test_a_wrong_number_can_be_corrected_until_the_person_accepts(api, a, rynek, sms_outbox):
    invited = invite(api, a, OTHER, first_name="Ewa")
    invite(api, a, OTHER, rynek)

    changed = edit(api, invited, phone="602 300 400")

    assert changed.status_code == 200 and changed.json()["phone"] == PHONE
    assert changed.json()["invitation_id"] == invited["invitation_id"]
    assert changed.json()["revision"] != invited["revision"]
    assert set(Invitation.objects.values_list("phone_e164", flat=True)) == {PHONE}  # both locations
    # The right number logs in and accepts; the wrong one gets nothing.
    assert api.post("/api/auth/request-code", {"phone": OTHER, "purpose": "login"}).status_code != 200
    api.logout()
    assert api.post("/api/auth/request-code", {"phone": PHONE, "purpose": "login"}).status_code == 200
    code = re.search(r"\b(\d{6})\b", sms_outbox[-1][1]).group(1)
    assert api.post("/api/auth/verify-code", {"phone": PHONE, "code": code}).status_code == 200
    user = User.objects.get(phone_e164=PHONE)
    assert answer(api, user, location=a["location"]).status_code == 200
    assert str(user.memberships.get().employee_profile.pk) == invited["id"]
    # From now on it is their login.
    api.login(a["manager"])
    refused = edit(api, invited, phone=OTHER)
    assert refused.status_code == 409 and "administrator Grafikomatu" in refused.json()["detail"]


def test_a_corrected_number_is_checked(api, a):
    invited = invite(api, a)
    invite(api, a, OTHER)

    assert edit(api, invited, phone="12345").status_code == 400
    assert edit(api, invited, phone="+49 30 901820").status_code == 400  # a landline gets no code
    for taken in (OTHER, a["worker"].phone_e164, a["manager"].phone_e164):
        refused = edit(api, invited, phone=taken)
        assert refused.status_code == 409 and "jest już w tej firmie" in refused.json()["detail"]
    assert edit(api, invited, phone=PHONE, first_name="Ewa").json()["first_name"] == "Ewa"  # the same number
    assert row(api, PHONE, a["location"])["id"] == invited["id"]


# --- accepting ----------------------------------------------------------------------------------------


def test_accepting_takes_over_what_was_set_up(api, a):
    invited = invite(api, a, first_name="Ewa", last_name="Lis", position_ids=[str(a["position"].pk)])
    edit(api, invited, max_hours_month=100, bank_account=ACCOUNT)
    profile = EmployeeProfile.objects.get(pk=invited["id"])
    AvailabilityDay.objects.create(employee=profile, date=MON, state="cannot")
    user = User.objects.create_user(PHONE)

    assert answer(api, user).status_code == 200

    user.refresh_from_db()
    assert (user.full_name, user.bank_account) == ("Ewa Lis", ACCOUNT)
    mine = EmployeeProfile.objects.get(membership__user=user)
    assert mine.pk == profile.pk and mine.max_hours_month == 100
    assert AvailabilityDay.objects.get().employee == mine
    assert not stand_ins().exists() and Membership.objects.filter(company=a["company"]).count() == 3
    told = Notification.objects.get(user=user)
    assert told.kind == "bank_account_set" and told.payload["ending"] == ACCOUNT[-4:]
    api.login(a["manager"])
    saved = row(api, PHONE, a["location"])
    assert saved["id"] == invited["id"] and saved["invited"] is False and saved["invitation_id"] is None


def test_accepting_leaves_the_accounts_own_data(api, a, b):
    account = User.objects.create_user(PHONE, first_name="Ewa", last_name="Lis")
    Membership.objects.create(company=b["company"], user=account)
    invited = invite(api, a, first_name="Ewka", last_name="L.")
    edit(api, invited, bank_account=ACCOUNT)

    assert answer(api, account).status_code == 200

    account.refresh_from_db()
    # Another company uses the account, so this one does not write a bank account number into it.
    assert (account.full_name, account.bank_account) == ("Ewa Lis", "")
    assert not Notification.objects.filter(kind="bank_account_set").exists()


def test_invited_to_two_locations_before_accepting_one(api, a, rynek):
    invited = invite(api, a, position_ids=[str(a["position"].pk)])
    seller = Position.objects.create(location=rynek, name="Sprzedawca")

    second = invite(api, a, location=rynek, first_name="Ewa", position_ids=[str(seller.pk)])

    assert second["id"] == invited["id"] and second["first_name"] == "Ewa"
    assert second["is_home"] is False and second["invitation_id"] != invited["invitation_id"]
    user = User.objects.create_user(PHONE)
    assert answer(api, user, location=rynek).status_code == 200
    profile = user.memberships.get().employee_profile
    assert profile.home_location == a["location"] and set(profile.extra_locations.all()) == {rynek}
    # The other invitation still waits; declining it takes that location away.
    api.login(a["manager"])
    waiting = row(api, PHONE, a["location"])
    assert waiting["invited"] is False and waiting["invitation_id"] == invited["invitation_id"]
    assert answer(api, user, "decline").status_code == 200
    profile.refresh_from_db()
    assert profile.home_location == rynek and not profile.extra_locations.exists()


def test_somebody_from_another_location_is_added_at_once(api, a, rynek):
    seller = Position.objects.create(location=rynek, name="Sprzedawca")

    invited = invite(api, a, a["worker"].phone_e164, rynek, first_name="Ktoś", position_ids=[str(seller.pk)])

    assert invited["id"] == str(a["employee"].pk) and invited["first_name"] == "Pracownik"
    assert invited["invited"] is False and invited["invitation_id"] is not None
    assert invited["position_ids"] == [str(seller.pk)]
    # They have an account, so the number is their login.
    assert edit(api, invited, phone=OTHER).status_code == 409
    assert answer(api, a["worker"], "decline").status_code == 200
    a["employee"].refresh_from_db()
    assert a["employee"].home_location == a["location"] and not a["employee"].works_in(rynek)
    assert a["employee"].removed_at is None


def test_a_manager_invitation_accepted_first_takes_the_profile_too(api, a, rynek):
    invited = invite(api, a, first_name="Ewa")
    assert invite(api, a, location=rynek, role="manager") == {}
    user = User.objects.create_user(PHONE)

    assert answer(api, user, location=rynek).status_code == 200

    membership = user.memberships.get()
    assert membership.role == Role.MANAGER and str(membership.employee_profile.pk) == invited["id"]
    assert not stand_ins().exists()
    assert answer(api, user).status_code == 200
    membership.refresh_from_db()
    assert membership.role == Role.MANAGER


def test_a_lost_invitation_can_be_sent_again(api, a):
    """Deleted in the admin: the person stays on the list, and without a new invitation they would never get in."""
    invited = invite(api, a, first_name="Ewa")
    Invitation.objects.all().delete()
    assert row(api, PHONE, a["location"])["invitation_id"] is None

    again = invite(api, a)

    assert again["id"] == invited["id"] and again["first_name"] == "Ewa" and again["invitation_id"] is not None


def test_an_invited_manager_is_not_on_the_people_list(api, a):
    assert invite(api, a, role="manager") == {}
    assert not stand_ins().exists()


def test_the_teams_hidden_account_joins_with_the_waiting_profile(api, a):
    user = User.objects.create_user(PHONE)
    Membership.objects.create(company=a["company"], user=user, role=Role.OWNER, hidden=True)
    invited = invite(api, a, first_name="Ewa")
    assert invited["invited"] is True  # nobody in the company learns that the account is already here

    assert answer(api, user).status_code == 200

    membership = user.memberships.get()
    assert not membership.hidden and str(membership.employee_profile.pk) == invited["id"]
    assert not stand_ins().exists()


def test_accepting_an_invitation_without_a_profile_still_works(api, a):
    """Made in the admin, or before the change."""
    user = User.objects.create_user(PHONE)
    invitation = Invitation.objects.create(location=a["location"], phone_e164=PHONE)
    invitation.positions.set([a["position"]])

    assert answer(api, user).status_code == 200

    profile = user.memberships.get().employee_profile
    assert profile.home_location == a["location"] and set(profile.positions.all()) == {a["position"]}


# --- not accepting ------------------------------------------------------------------------------------


@pytest.mark.parametrize("how", ["cancel", "remove", "decline"])
def test_the_person_goes_when_the_invitation_ends(api, a, how):
    invited = invite(api, a, first_name="Ewa", last_name="Lis")
    if how == "cancel":
        response = api.post(f"/api/invitations/{invited['invitation_id']}/cancel")
    elif how == "remove":
        response = remove(api, invited, a["location"])
    else:
        response = answer(api, User.objects.create_user(PHONE), "decline")

    assert response.status_code in (200, 204)
    expected = InvitationStatus.DECLINED if how == "decline" else InvitationStatus.CANCELLED
    assert Invitation.objects.get().status == expected
    assert not stand_ins().exists() and not EmployeeProfile.objects.filter(pk=invited["id"]).exists()
    told = Notification.objects.filter(kind="invitation_declined")
    assert told.count() == (how == "decline")
    if how == "decline":
        assert told.get().user == a["manager"]
        assert notification_text("invitation_declined", told.get().payload) == (
            f"Ewa Lis: zaproszenie do lokalu {a['location'].name} odrzucone. "
            "Tej osoby nie ma już na liście pracowników."
        )
        assert push_path("invitation_declined", told.get().payload).endswith("/pracownicy")
    # The number can be invited again.
    assert invite(api, a)["invited"] is True


def test_someone_removed_earlier_gets_back_in_only_after_accepting(api, shop, draft):
    person = shop["people"][1]
    user = person.membership.user
    user.bank_account = ACCOUNT
    user.save()
    api.login(shop["manager"])
    assert remove(api, {"id": person.pk}, shop["location"]).status_code == 200

    invited = invite(api, shop, user.phone_e164)

    assert invited["id"] == str(person.pk) and invited["invited"] is True
    assert invited["first_name"] == "Ewa" and invited["bank_account"] == ""
    api.login(user)
    assert api.get("/api/me").json()["companies"] == []
    assert api.get(f"/api/me/schedule?company_id={shop['company'].pk}").status_code == 404
    assert answer(api, user).status_code == 200
    person.refresh_from_db()
    assert person.membership.user == user and person.removed_at is None
    assert not stand_ins().exists()
    user.refresh_from_db()
    assert user.bank_account == ACCOUNT


# --- schedules ----------------------------------------------------------------------------------------


def test_the_schedule_is_arranged_with_people_who_have_not_accepted(api, shop):
    """The one the manager needs on the first day: the whole crew invited, nobody logged in yet."""
    for person in shop["people"]:
        assert removal.remove_employee(person)
    for number, name in enumerate(("Ola", "Ewa", "Jan")):
        invite(api, shop, f"+4860230041{number}", first_name=name, position_ids=[str(shop["position"].pk)])
    invite(api, shop, "+48602300419", first_name="Bez zmian")  # no position, so no shifts: nothing to tell them

    run = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST)

    version = run.versions.get()
    assert version.scores["holes"] == 0
    body = api.get(f"/api/versions/{version.pk}").json()
    assert body["not_joined"] == ["Ewa", "Jan", "Ola"]
    published = api.post(f"/api/versions/{version.pk}/publish")
    assert published.status_code == 200
    # Nobody sees it yet, and the answer says so instead of "ludzie widzą już swoje zmiany".
    assert published.json()["seen_by"] == 0 and published.json()["notified"] == 0
    assert published.json()["not_joined"] == ["Ewa", "Jan", "Ola"]
    assert not Notification.objects.filter(kind="schedule_published").exists()

    # Whoever accepts sees their shifts at once.
    user = User.objects.create_user("+48602300410")
    assert answer(api, user).status_code == 200
    mine = Assignment.objects.filter(shift__version=version, employee__membership__user=user).count()
    shown = api.get(f"/api/me/schedule?company_id={shop['company'].pk}").json()
    assert mine and len(shown["shifts"]) == mine
    api.login(shop["manager"])
    assert api.get(f"/api/versions/{version.pk}").json()["not_joined"] == ["Ewa", "Jan"]

    # Whoever declines leaves shifts behind, and the manager hears about it.
    assert answer(api, User.objects.create_user("+48602300411"), "decline").status_code == 200
    told = Notification.objects.get(kind="invitation_declined")
    assert told.payload["count"] >= 1
    assert "W grafiku są wolne zmiany" in notification_text(told.kind, told.payload)
    # A notification from before 31.12.2026 is about shifts that stayed with the person.
    assert "W grafiku ma jeszcze" in notification_text(told.kind, {**told.payload, "freed": False})
    assert not Assignment.objects.filter(employee__membership__user__invited_phone="+48602300411").exists()
    left = User.objects.get(invited_phone="+48602300411")
    assert left.first_name == "Ewa" and left.memberships.get().employee_profile.removed_at is not None


def test_asking_for_availability_counts_only_those_who_can_read_it(api, shop):
    invite(api, shop, first_name="Zofia")

    asked = api.post(f"/api/periods/{shop['period'].pk}/ask-availability", {}).json()

    assert asked["notified"] == 3
    assert not Notification.objects.filter(user__in=stand_ins()).exists()


def test_notify_skips_people_who_have_not_accepted(api, a):
    invite(api, a)
    waiting = stand_ins().get()

    assert notify(a["company"].pk, [waiting.pk, a["worker"].pk], "bank_account_set", {"ending": "1234"}) == 1
    assert Notification.objects.get().user == a["worker"]


# --- accounts, companies, the store test ----------------------------------------------------------------


def test_deleting_an_account_forgets_its_unanswered_invitations(api, a, b, shop):
    """Nobody keeps the name and number of a deleted account, also where the person never joined."""
    invite(api, a, first_name="Ewa", last_name="Lis")
    invite(api, shop, first_name="Ewa", last_name="Lis", position_ids=[str(shop["position"].pk)])
    for person in shop["people"][1:]:
        assert removal.remove_employee(person)
    run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST)
    user = User.objects.create_user(PHONE)
    api.login(user)

    assert api.post("/api/me/delete-account", {}).status_code == 204

    assert not stand_ins().exists() and not Invitation.objects.exists()
    assert not Membership.objects.filter(company=a["company"], user__first_name="Ewa").exists()
    [kept] = User.objects.filter(deleted_at__isnull=False)  # shifts in a saved schedule
    assert kept.full_name == "Osoba usunięta" and kept.memberships.get().company == shop["company"]


def test_an_owner_whose_people_never_joined_can_delete_the_account(api, a):
    a["employee"].membership.delete()
    invite(api, a)

    assert api.get("/api/me/account-deletion").json()["handovers"] == []


def test_deleting_a_company_leaves_no_invited_people(a, api):
    invite(api, a)

    Company.objects.filter(pk=a["company"].pk).delete()

    assert not stand_ins().exists()


def test_invited_people_take_no_testers_places(api, a, settings):
    settings.TESTERS_EMPLOYEES = 3
    before = testers.places(a["location"])
    invite(api, a)

    assert testers.places(a["location"]) == before


def test_the_managers_own_unanswered_invitation_ends_with_joining_the_schedule(api, a):
    """An invitation from before the change, so the manager is not on the list yet."""
    phone = a["manager"].phone_e164
    Invitation.objects.create(location=a["location"], phone_e164=phone)
    api.login(a["manager"])

    assert api.post(f"/api/locations/{a['location'].pk}/employees/me").status_code in (200, 201)

    assert Invitation.objects.get().status == InvitationStatus.ACCEPTED
    assert row(api, phone, a["location"])["invitation_id"] is None


def test_people_invited_earlier_get_their_place_on_the_list(api, a, b, rynek):
    """The data migration: unanswered invitations from before the change."""
    both = {"phone_e164": PHONE, "first_name": "Ewa", "last_name": "Lis"}
    first = Invitation.objects.create(location=a["location"], **both)
    first.positions.set([a["position"]])
    Invitation.objects.create(location=rynek, **both)
    Invitation.objects.create(location=b["location"], **both)
    Invitation.objects.create(location=rynek, phone_e164=a["worker"].phone_e164)  # works here already
    Invitation.objects.create(location=rynek, phone_e164=OTHER, role=Role.MANAGER)
    Invitation.objects.create(
        location=rynek, phone_e164=OTHER, status=InvitationStatus.DECLINED, decided_at=timezone.now()
    )

    import_module("apps.staffing.migrations.0009_invited_people_in_the_schedule").add_invited_people(apps, None)

    assert stand_ins().count() == 2 and all(not u.has_usable_password() for u in stand_ins())
    api.login(a["manager"])
    invited = row(api, PHONE, a["location"])
    assert invited["first_name"] == "Ewa" and invited["position_ids"] == [str(a["position"].pk)]
    assert row(api, PHONE, rynek)["id"] == invited["id"]
    assert not a["employee"].extra_locations.exists()
    user = User.objects.create_user(PHONE)
    assert answer(api, user, location=a["location"]).status_code == 200
    assert str(user.memberships.get().employee_profile.pk) == invited["id"]


# --- two people at once ---------------------------------------------------------------------------------


@pytest.mark.django_db(transaction=True)
class TestAtOnce:
    def test_two_managers_invite_the_same_number_to_two_locations(self, a, rynek):
        def to(location):
            return lambda: invitations.create_invitation(location, PHONE, Role.EMPLOYEE, a["manager"], "Ewa").pk

        assert len(set(at_once(to(a["location"]), to(rynek)))) == 2

        profile = EmployeeProfile.objects.get(membership__user=stand_ins().get())
        assert {profile.home_location, *profile.extra_locations.all()} == {a["location"], rynek}

    def test_accepting_while_the_manager_removes_the_person(self, a):
        invitation = invitations.create_invitation(a["location"], PHONE, Role.EMPLOYEE, a["manager"])
        profile = EmployeeProfile.objects.get(membership__user=stand_ins().get())
        user = User.objects.create_user(PHONE)

        def accept():
            invitations.accept_invitation(invitation.pk, user)

        def remove():
            removal.remove_from_location(profile, a["location"])

        assert behind(accept, remove) == (None, None)
        assert not EmployeeProfile.objects.filter(pk=profile.pk).exists() and not stand_ins().exists()

    def test_accepting_after_the_manager_removed_the_person(self, a):
        invitation = invitations.create_invitation(a["location"], PHONE, Role.EMPLOYEE, a["manager"])
        profile = EmployeeProfile.objects.get(membership__user=stand_ins().get())
        user = User.objects.create_user(PHONE)

        first, second = behind(
            lambda: removal.remove_from_location(profile, a["location"]),
            lambda: invitations.accept_invitation(invitation.pk, user),
        )
        assert (first, second) == (None, 409)
        assert not user.memberships.exists()

    def test_a_number_corrected_while_it_is_being_invited(self, api, a, client):
        invited = invite(api, a)

        def correct():
            return edit(api, invited, phone=OTHER).status_code

        first, second = behind(
            lambda: invitations.create_invitation(a["location"], OTHER, Role.EMPLOYEE, a["manager"]) and None, correct
        )
        assert (first, second) == (None, 409)
        assert stand_ins().count() == 2
