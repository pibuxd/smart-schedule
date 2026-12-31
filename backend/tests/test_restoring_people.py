# ruff: noqa: F811  (fixtures are imported from the other test modules)
""" "Usunięte" for people: taken off a location's list, a cancelled invitation, a manager's role (docs/plan.md
section 96)."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.accounts import deletion as accounts
from apps.accounts.models import User
from apps.assistant.models import ManagerInstruction
from apps.availability.models import AvailabilityDay, TextRequest
from apps.deletions.models import Deletion
from apps.leave.models import LeaveRequest
from apps.marketplace import services as marketplace
from apps.marketplace.models import ShiftOffer
from apps.notifications.models import Notification
from apps.notifications.services import LINKS, notification_text, push_path
from apps.pay.models import PersonalRate
from apps.scheduling.models import Assignment, AssignmentEvent, ScheduleVersion
from apps.staffing import removal
from apps.staffing.models import EmployeeProfile, Position, PositionExperience
from apps.tenancy import managers
from apps.tenancy.models import Invitation, InvitationStatus, Location, Membership, Role
from tests.conftest import at_once, next_phone
from tests.test_managers import add_manager, url, works_here
from tests.test_removing import me_companies, schedule, shop  # noqa: F401
from tests.test_restoring import at_time, changed, everything, listed, restore

pytestmark = pytest.mark.django_db


def same(before) -> dict:
    """What differs from `before`, except when somebody last logged in."""
    return {key: diff for key, diff in changed(before).items() if set(diff) != {"last_login"}}


def remove(api, shop, person=None, location=None):
    person, location = person or shop["employee"], location or shop["location"]
    return api.login(shop["manager"]).client.delete(f"/api/employees/{person.pk}?location_id={location.pk}")


def with_everything(shop):
    """What a person enters and a manager sets for them."""
    person, day = shop["employee"], shop["period"].start
    AvailabilityDay.objects.create(employee=person, date=day, state="cannot")
    TextRequest.objects.create(employee=person, period=shop["period"], text="Wolę rano", status="interpreted")
    leave = LeaveRequest(company=shop["company"], employee=person)
    leave.set_dates([day + timedelta(days=40)])
    leave.save()
    PositionExperience.objects.create(employee=person, position=shop["position"], level=3)
    PersonalRate.objects.create(employee=person, position=shop["position"], hourly_rate=Decimal("31.50"))
    ManagerInstruction.objects.create(
        location=shop["location"], employee=person, data={"type": "inne"}, position=1, source_text="Tylko rano"
    )


# ------------------------------------------------------------------------------------------ "Usuń z lokalu"


def test_a_person_nobody_scheduled_comes_back_with_everything_they_entered(api, shop):
    with_everything(shop)
    before = everything()

    deleted = remove(api, shop)

    assert deleted.status_code == 200 and not Membership.objects.filter(user=shop["worker"]).exists()
    assert not AvailabilityDay.objects.exists() and not LeaveRequest.objects.exists()
    (row,) = listed(api, shop["company"])["waiting"]
    assert (row["kind"], row["title"]) == ("person", "Pracownik: usunięcie z lokalu")
    assert me_companies(api, shop["worker"]) == []
    api.login(shop["manager"])
    answer = restore(api, deleted)
    assert answer.status_code == 200 and answer.json()["notes"] == []
    assert same(before) == {}
    told = Notification.objects.get(user=shop["worker"], kind="back_in_location")
    assert shop["location"].name in notification_text(told.kind, told.payload)
    assert push_path(told.kind, told.payload) == "/grafik" and told.kind in LINKS
    assert me_companies(api, shop["worker"]) == [str(shop["company"].pk)]
    api.login(shop["manager"])
    (earlier,) = listed(api, shop["company"])["earlier"]
    assert earlier["title"] == "Pracownik: usunięcie z lokalu" and earlier["restored_at"]


def test_a_person_with_shifts_comes_back_onto_them(api, shop):
    with_everything(shop)
    ahead = schedule(shop, published=True)
    offer, *_ = marketplace.offer_shift(ahead, shop["employee"])
    boss = add_manager(shop)
    before = everything()

    deleted = remove(api, shop)

    ahead.refresh_from_db()
    offer.refresh_from_db()
    assert ahead.employee_id is None and offer.status == ShiftOffer.Status.EXPIRED
    assert EmployeeProfile.objects.get(pk=shop["employee"].pk).removed_at is not None
    (row,) = listed(api, shop["company"])["waiting"]
    assert row["title"] == "Pracownik: usunięcie z lokalu (1 zmiana w grafiku)"
    answer = restore(api, deleted)
    assert answer.status_code == 200 and answer.json()["notes"] == []
    assert same(before) == {}
    assert not AssignmentEvent.objects.exists()
    told = Notification.objects.get(kind="person_back")
    assert told.user == boss.user and "Pracownik znowu pracuje" in notification_text(told.kind, told.payload)
    assert push_path(told.kind, told.payload).endswith("/grafik")
    assert Notification.objects.filter(user=shop["worker"], kind="back_in_location").count() == 1


def test_a_shift_somebody_else_has_by_now_stays_theirs(api, shop):
    ahead = schedule(shop, published=True)
    other = works_here(shop, add_manager(shop, first_name="Ewa"))
    deleted = remove(api, shop)
    Assignment.objects.filter(pk=ahead.pk).update(employee=other)

    answer = restore(api, deleted)

    assert answer.status_code == 200
    assert answer.json()["notes"] == [
        "1 zmiana tej osoby nie wróciła. Miejsce ma już kogoś innego, zmiana się zaczęła albo ta osoba ma wtedy "
        "inną zmianę."
    ]
    ahead.refresh_from_db()
    profile = EmployeeProfile.objects.get(pk=shop["employee"].pk)
    assert ahead.employee == other and profile.removed_at is None and profile.is_active
    assert AssignmentEvent.objects.count() == 1  # the history of that place says who left it


def test_a_shift_that_started_meanwhile_stays_empty(api, shop, monkeypatch, subscribe):
    ahead = schedule(shop, published=True)
    deleted = remove(api, shop)
    at_time(monkeypatch, ahead.shift.start_at + timedelta(hours=1))
    Deletion.objects.update(expires_at=timezone.now() + timedelta(hours=1))
    subscribe(shop["company"])

    answer = restore(api, deleted)

    assert answer.status_code == 200 and len(answer.json()["notes"]) == 1
    ahead.refresh_from_db()
    assert ahead.employee_id is None
    assert ScheduleVersion.objects.get().scores["holes"] >= 1


def test_drafts_get_the_person_back_too(api, shop):
    ahead = schedule(shop, published=False)
    before = everything()

    deleted = remove(api, shop)

    ahead.refresh_from_db()
    assert ahead.employee_id is None
    assert restore(api, deleted).status_code == 200
    assert same(before) == {}


@pytest.fixture
def rynek(shop):
    """The employee also works in a second location, with a position there."""
    location = Location.objects.create(company=shop["company"], name="Rynek")
    position = Position.objects.create(location=location, name="Barista")
    shop["employee"].extra_locations.add(location)
    shop["employee"].positions.add(position)
    return location


def test_a_person_taken_off_one_of_their_locations_comes_back_to_it(api, shop, rynek):
    before = everything()

    deleted = remove(api, shop, location=rynek)

    profile = EmployeeProfile.objects.get(pk=shop["employee"].pk)
    assert deleted.status_code == 200 and not profile.works_in(rynek) and profile.positions.count() == 1
    assert restore(api, deleted).status_code == 200
    assert same(before) == {}


def test_a_person_taken_off_their_main_location_gets_it_back_as_the_main_one(api, shop, rynek):
    before = everything()

    deleted = remove(api, shop)

    assert EmployeeProfile.objects.get(pk=shop["employee"].pk).home_location == rynek
    assert restore(api, deleted).status_code == 200
    assert same(before) == {}


def test_a_person_back_in_the_location_some_other_way_is_left_alone(api, shop, rynek):
    deleted = remove(api, shop, location=rynek)
    shop["employee"].extra_locations.add(rynek)

    answer = restore(api, deleted)

    assert answer.status_code == 409 and "jest już znowu" in answer.json()["detail"]


def test_a_person_invited_again_is_not_brought_back_twice(api, shop):
    deleted = remove(api, shop)
    invited = api.post(f"/api/locations/{shop['location'].pk}/invitations", {"phone": shop["worker"].phone_e164})
    assert invited.status_code == 201

    answer = restore(api, deleted)

    assert answer.status_code == 409 and "nowe zaproszenie" in answer.json()["detail"]
    assert Invitation.objects.filter(status=InvitationStatus.PENDING).count() == 1


def test_a_position_hidden_since_is_not_given_back(api, shop):
    schedule(shop, published=True)  # the position is in a schedule, so deleting it hides it
    cook = Position.objects.create(location=shop["location"], name="Kucharz")
    shop["employee"].positions.add(cook)
    deleted = remove(api, shop)
    assert api.client.delete(f"/api/positions/{shop['position'].pk}").status_code == 200

    assert restore(api, deleted).status_code == 200

    assert list(EmployeeProfile.objects.get(pk=shop["employee"].pk).positions.all()) == [cook]


def test_a_person_who_deleted_their_account_does_not_come_back(api, shop):
    with_everything(shop)
    deleted = remove(api, shop)

    accounts.delete_account(shop["worker"], {})

    entry = Deletion.objects.get(pk=deleted.json()["deletion_id"])
    assert entry.payload is None
    api.login(shop["manager"])
    answer = restore(api, deleted)
    assert answer.status_code == 409 and "usunęła konto" in answer.json()["detail"]
    (row,) = listed(api, shop["company"])["earlier"]
    assert row["title"] == "Osoba: usunięcie z lokalu" and not row["can_restore"]


def test_what_waits_about_a_person_never_names_them(api, shop):
    with_everything(shop)
    deleted = remove(api, shop)

    entry = Deletion.objects.get(pk=deleted.json()["deletion_id"])

    assert entry.facts == {"left": "company", "shifts": 0}


# -------------------------------------------------------------------------------------- a cancelled invitation


def test_an_invited_person_whose_invitation_was_cancelled_waits_for_an_answer_again(api, shop):
    api.login(shop["manager"])
    phone = next_phone()
    body = {"phone": phone, "first_name": "Ola", "last_name": "Nowa", "position_ids": [str(shop["position"].pk)]}
    invited = api.post(f"/api/locations/{shop['location'].pk}/invitations", body)
    assert invited.status_code == 201
    stand_in = User.objects.get(invited_phone=phone)
    before = everything()

    cancelled = api.post(f"/api/invitations/{invited.json()['id']}/cancel")

    assert cancelled.status_code == 200 and cancelled.json()["deletion_id"]
    assert not User.objects.filter(pk=stand_in.pk).exists()
    (row,) = listed(api, shop["company"])["waiting"]
    assert (row["kind"], row["title"]) == ("person", "Ola Nowa: usunięcie z lokalu")
    assert restore(api, cancelled).status_code == 200
    assert same(before) == {}
    assert Invitation.objects.get(pk=invited.json()["id"]).status == InvitationStatus.PENDING
    assert not Notification.objects.filter(kind="back_in_location").exists()  # nobody to tell yet


def test_the_invited_person_who_deletes_their_account_is_gone_from_what_waits(api, shop):
    api.login(shop["manager"])
    person = User.objects.create_user(next_phone(), first_name="Iga")
    invited = api.post(f"/api/locations/{shop['location'].pk}/invitations", {"phone": person.phone_e164})
    cancelled = api.post(f"/api/invitations/{invited.json()['id']}/cancel")
    assert Deletion.objects.get().payload is not None

    accounts.delete_account(person, {})

    assert Deletion.objects.get().payload is None
    assert restore(api, cancelled).status_code == 409


def test_what_removing_a_person_would_take_is_known_before(shop):
    from apps.deletions import effects

    ahead = schedule(shop, published=True)
    marketplace.offer_shift(ahead, shop["employee"])

    told = effects.of_person(shop["employee"], shop["location"])

    assert (told.what, told.shifts, told.open_offers, told.people) == ("person", 1, 1, 1)
    assert effects.of_position(shop["position"]).people == 1


def test_cancelling_a_managers_invitation_writes_nothing_down(api, shop):
    api.login(shop["manager"])
    invited = api.post(f"/api/locations/{shop['location'].pk}/invitations", {"phone": next_phone(), "role": "manager"})
    assert invited.status_code == 201

    cancelled = api.post(f"/api/invitations/{invited.json()['id']}/cancel")

    assert cancelled.status_code == 200 and cancelled.json()["deletion_id"] is None
    assert not Deletion.objects.exists()


def test_an_invitation_the_person_declined_is_not_the_managers_to_undo(api, shop):
    api.login(shop["manager"])
    person = User.objects.create_user(next_phone(), first_name="Iga")
    invited = api.post(f"/api/locations/{shop['location'].pk}/invitations", {"phone": person.phone_e164})

    assert api.login(person).post(f"/api/invitations/{invited.json()['id']}/decline").status_code == 200

    assert not Deletion.objects.exists()


# ------------------------------------------------------------------------------------------------- managers


def test_a_manager_taken_off_their_only_location_comes_back_with_access(api, shop):
    boss = add_manager(shop)
    api.login(shop["manager"])
    before = everything()

    taken = api.client.delete(url(shop, boss.pk))

    assert taken.status_code == 200 and not Membership.objects.filter(pk=boss.pk).exists()
    (row,) = listed(api, shop["company"])["waiting"]
    assert (row["kind"], row["title"]) == ("manager", "Beata: rola kierownika lokalu")
    assert restore(api, taken).status_code == 200
    assert same(before) == {}
    told = Notification.objects.get(user=boss.user, kind="made_manager")
    assert shop["location"].name in notification_text(told.kind, told.payload)
    assert me_companies(api, boss.user) == [str(shop["company"].pk)]


def test_a_manager_who_keeps_another_location_gets_this_one_back(api, shop):
    rynek = Location.objects.create(company=shop["company"], name="Rynek")
    boss = add_manager(shop, shop["location"], rynek)
    api.login(shop["manager"])
    before = everything()

    taken = api.client.delete(url(shop, boss.pk))

    assert list(Membership.objects.get(pk=boss.pk).locations.all()) == [rynek]
    assert restore(api, taken).status_code == 200
    assert same(before) == {}


def test_a_manager_who_also_left_the_shifts_comes_back_to_both(api, shop):
    boss = add_manager(shop)
    profile = works_here(shop, boss)
    ahead = schedule(shop, published=True)
    Assignment.objects.filter(pk=ahead.pk).update(employee=profile)
    api.login(shop["manager"])
    before = everything()

    taken = api.client.delete(url(shop, boss.pk, leave=True))

    assert taken.status_code == 200 and Deletion.objects.count() == 1
    assert Membership.objects.get(pk=boss.pk).role == Role.EMPLOYEE
    assert EmployeeProfile.objects.get(pk=profile.pk).removed_at is not None
    (row,) = listed(api, shop["company"])["waiting"]
    assert row["title"] == "Beata: usunięcie z lokalu (1 zmiana w grafiku)"
    assert restore(api, taken).status_code == 200
    assert same(before) == {}


def test_a_role_given_back_some_other_way_stays_as_it_is(api, shop):
    rynek = Location.objects.create(company=shop["company"], name="Rynek")
    boss = add_manager(shop, shop["location"], rynek)
    api.login(shop["manager"])
    taken = api.client.delete(url(shop, boss.pk))
    boss.locations.add(shop["location"])

    answer = restore(api, taken)

    assert answer.status_code == 409
    assert Membership.objects.get(pk=boss.pk).locations.count() == 2


def test_only_the_owner_brings_a_manager_back(api, shop):
    boss = add_manager(shop)
    other = add_manager(shop, first_name="Celina")
    profile = works_here(shop, boss)
    api.login(shop["manager"])
    role = api.client.delete(url(shop, other.pk))
    work = api.client.delete(f"/api/employees/{profile.pk}")  # the owner takes a manager off the shifts
    plain = remove(api, shop)

    api.login(boss.user)
    assert [row["kind"] for row in listed(api, shop["company"])["waiting"]] == ["person"]
    assert restore(api, role).status_code == 403 and restore(api, work).status_code == 403
    assert restore(api, plain).status_code == 200


def test_another_companys_owner_gets_nothing(api, shop, make_company):
    deleted = remove(api, shop)
    stranger = make_company("Obca")

    api.login(stranger["manager"])

    assert restore(api, deleted).status_code == 404
    assert listed(api, stranger["company"])["waiting"] == []


def test_the_assistant_removes_with_the_same_function(shop):
    deletion = removal.remove_from_location(shop["employee"], shop["location"], shop["manager"], via="assistant")

    assert (deletion.kind, deletion.via) == ("person", "assistant")
    boss = add_manager(shop)
    assert managers.take_role(boss, shop["location"], shop["manager"], via="assistant").via == "assistant"


@pytest.mark.django_db(transaction=True)
def test_restoring_a_person_and_inviting_them_again_at_once_leaves_one(api, shop):
    from apps.deletions import services
    from apps.tenancy import invitations
    from apps.tenancy.context import TenantContext

    deletion = removal.remove_from_location(shop["employee"], shop["location"], shop["manager"])
    owner = Membership.objects.select_related("user").get(user=shop["manager"])
    ctx = TenantContext(company=shop["company"], membership=owner)
    phone = shop["worker"].phone_e164

    def back():
        return services.restore(ctx, deletion.pk) and "back"

    def invite():
        return invitations.create_invitation(shop["location"], phone, Role.EMPLOYEE, shop["manager"]) and "invited"

    results = at_once(back, invite)

    assert Membership.objects.filter(company=shop["company"], hidden=False).count() == 2
    assert set(results) <= {"back", "invited", 409}
