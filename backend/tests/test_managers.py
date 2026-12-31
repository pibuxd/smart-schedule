"""Promoting an employee to a manager, taking the role away, and what happens to the shifts of whoever leaves
(docs/plan.md, section 84)."""

from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.marketplace import services as marketplace
from apps.marketplace.models import ShiftOffer
from apps.notifications.models import Notification
from apps.notifications.services import LINKS, notification_text, push_path
from apps.scheduling import generation
from apps.scheduling.models import Assignment, AssignmentEvent, SchedulePeriod, ScheduleVersion, Shift
from apps.staffing.models import EmployeeProfile, Position
from apps.tenancy.models import Invitation, InvitationStatus, Location, Membership, Role
from tests.conftest import at_once, behind, next_phone
from tests.test_removing import me_companies, schedule, shop  # noqa: F401

pytestmark = pytest.mark.django_db


def url(shop, manager=None, leave=False):  # noqa: F811
    base = f"/api/locations/{shop['location'].pk}/managers"
    return f"{base}/{manager}{'?leave=true' if leave else ''}" if manager else base


def make(api, shop, person=None):  # noqa: F811
    return api.login(shop["manager"]).post(url(shop), {"employee_id": str((person or shop["employee"]).pk)})


def add_manager(shop, *locations, first_name="Beata"):  # noqa: F811
    user = User.objects.create_user(next_phone(), first_name=first_name)
    membership = Membership.objects.create(company=shop["company"], user=user, role=Role.MANAGER)
    membership.locations.set(locations or [shop["location"]])
    return membership


def works_here(shop, membership):  # noqa: F811
    return EmployeeProfile.objects.create(membership=membership, home_location=shop["location"])


class TestPromote:
    def test_an_employee_runs_the_location_at_once_and_keeps_working(self, api, shop):  # noqa: F811
        location = f"/api/locations/{shop['location'].pk}"
        assert api.login(shop["worker"]).get(f"{location}/employees").status_code == 403
        invitations = Invitation.objects.count()

        made = make(api, shop)

        assert made.status_code == 201 and made.json()["employee_id"] == str(shop["employee"].pk)
        assert Invitation.objects.count() == invitations
        assert [m["id"] for m in api.get(url(shop)).json()] == [made.json()["id"]]
        [row] = api.get(f"{location}/employees").json()
        assert row["is_manager"] and row["position_ids"] == [str(shop["position"].pk)]
        told = Notification.objects.get(user=shop["worker"], kind="made_manager")
        assert shop["location"].name in notification_text(told.kind, told.payload)
        assert push_path(told.kind, told.payload) == "/kierownik" and told.kind in LINKS
        api.login(shop["worker"])
        assert api.get(f"{location}/employees").status_code == 200
        assert api.get(f"/api/me/schedule?company_id={shop['company'].pk}").status_code == 200

    def test_only_this_location(self, api, shop):  # noqa: F811
        rynek = Location.objects.create(company=shop["company"], name="Rynek")
        make(api, shop)
        assert api.login(shop["worker"]).get(f"/api/locations/{rynek.pk}/employees").status_code == 403
        # Somebody who does not work in a location cannot be made its manager this way.
        refused = api.login(shop["manager"]).post(
            f"/api/locations/{rynek.pk}/managers", {"employee_id": str(shop["employee"].pk)}
        )
        assert refused.status_code == 404

    def test_locations_left_from_an_earlier_role_do_not_come_back(self, api, shop):  # noqa: F811
        rynek = Location.objects.create(company=shop["company"], name="Rynek")
        shop["employee"].membership.locations.add(rynek)
        assert make(api, shop).json()["also_manages"] == []

    def test_refusals(self, api, shop):  # noqa: F811
        assert make(api, shop).status_code == 201
        assert make(api, shop).status_code == 409
        invited = api.post(f"/api/locations/{shop['location'].pk}/invitations", {"phone": "+48602300410"})
        assert invited.status_code == 201
        waiting = EmployeeProfile.objects.get(membership__user__invited_phone="+48602300410")
        refused = make(api, shop, waiting)
        assert refused.status_code == 409 and "nie przyjęła" in refused.json()["detail"]
        own = api.post(f"/api/locations/{shop['location'].pk}/employees/me").json()["id"]
        assert api.post(url(shop), {"employee_id": own}).status_code == 409

    def test_a_waiting_invitation_to_run_the_location_ends(self, api, shop):  # noqa: F811
        api.login(shop["manager"])
        phone = shop["worker"].phone_e164
        invited = api.post(f"/api/locations/{shop['location'].pk}/invitations", {"phone": phone, "role": "manager"})
        assert invited.status_code == 201
        make(api, shop)
        assert Invitation.objects.get(pk=invited.json()["id"]).status == InvitationStatus.CANCELLED


class TestWho:
    """Only the owner; the role is never given or taken by another manager, an employee or another company."""

    def test_others(self, api, shop, make_company):  # noqa: F811
        boss = add_manager(shop)
        body = {"employee_id": str(shop["employee"].pk)}
        for user, status in ((boss.user, 403), (shop["worker"], 403), (make_company("Obca")["manager"], 404)):
            api.login(user)
            assert api.get(url(shop)).status_code == status
            assert api.post(url(shop), body).status_code == status
            assert api.client.delete(url(shop, boss.pk)).status_code == status
        shop["employee"].membership.refresh_from_db()
        assert shop["employee"].membership.role == Role.EMPLOYEE
        assert Membership.objects.filter(pk=boss.pk, locations=shop["location"]).exists()

    def test_people_of_another_company(self, api, shop, make_company):  # noqa: F811
        other = make_company("Obca")
        theirs = add_manager({"company": other["company"], "location": other["location"]})
        assert make(api, shop, other["employee"]).status_code == 404
        assert api.client.delete(url(shop, theirs.pk)).status_code == 404

    def test_read_only_company(self, api, shop, subscribe):  # noqa: F811
        boss = add_manager(shop)
        subscribe(shop["company"], days=-1)
        assert make(api, shop).status_code == 402
        assert api.client.delete(url(shop, boss.pk)).status_code == 402

    def test_the_team_does_it_unseen_and_the_owner_stays(self, api, shop):  # noqa: F811
        team = User.objects.create_user(next_phone(), is_support=True)
        body = {"employee_id": str(shop["employee"].pk)}
        assert api.login(team).post(url(shop), body).status_code == 201
        assert len(api.get(url(shop)).json()) == 1  # neither the owner nor the team is listed
        hidden = Membership.objects.get(user=team, company=shop["company"])
        owner = Membership.objects.get(user=shop["manager"])
        api.login(shop["manager"])
        assert api.client.delete(url(shop, hidden.pk)).status_code == 404
        assert api.client.delete(url(shop, owner.pk)).status_code == 409


class TestTakeRole:
    def test_somebody_who_works_shifts_becomes_an_employee(self, api, shop):  # noqa: F811
        manager = make(api, shop).json()["id"]
        assert api.client.delete(url(shop, manager)).status_code == 200
        assert api.get(url(shop)).json() == []
        assert len(api.get(f"/api/locations/{shop['location'].pk}/employees").json()) == 1
        assert Notification.objects.filter(user=shop["worker"], kind="manager_role_taken").exists()
        assert api.client.delete(url(shop, manager)).status_code == 404
        assert api.login(shop["worker"]).get(f"/api/locations/{shop['location'].pk}/employees").status_code == 403
        assert me_companies(api, shop["worker"]) == [str(shop["company"].pk)]

    @pytest.mark.parametrize("leave", [False, True])
    def test_the_last_one_who_works_no_shifts_loses_access(self, api, shop, leave):  # noqa: F811
        boss = add_manager(shop)
        assert api.login(shop["manager"]).client.delete(url(shop, boss.pk, leave)).status_code == 200
        assert me_companies(api, boss.user) == []
        assert User.objects.filter(pk=boss.user_id, is_active=True).exists()

    def test_only_old_shifts_give_no_access(self, api, shop):  # noqa: F811
        """A manager taken off the people list earlier keeps a hidden profile, which must not let them in."""
        manager = make(api, shop).json()["id"]
        now = timezone.now()
        EmployeeProfile.objects.filter(pk=shop["employee"].pk).update(removed_at=now, is_active=False)
        [row] = api.get(url(shop)).json()
        assert row["employee_id"] is None
        assert api.client.delete(url(shop, manager)).status_code == 200
        assert me_companies(api, shop["worker"]) == []

    def test_other_locations_stay(self, api, shop):  # noqa: F811
        rynek = Location.objects.create(company=shop["company"], name="Rynek")
        boss = add_manager(shop, shop["location"], rynek)
        [row] = api.login(shop["manager"]).get(url(shop)).json()
        assert row["also_manages"] == ["Rynek"] and row["also_works_in"] == []
        assert api.client.delete(url(shop, boss.pk, leave=True)).status_code == 200
        assert api.login(boss.user).get(f"/api/locations/{rynek.pk}/employees").status_code == 200
        assert api.get(f"/api/locations/{shop['location'].pk}/employees").status_code == 403

    def test_leaving_takes_the_role_and_the_work(self, api, shop):  # noqa: F811
        assignment = schedule(shop, published=True)
        manager = make(api, shop).json()["id"]
        assert api.client.delete(url(shop, manager, leave=True)).status_code == 200
        assert api.get(url(shop)).json() == []
        assert api.get(f"/api/locations/{shop['location'].pk}/employees").json() == []
        assert me_companies(api, shop["worker"]) == []
        assignment.refresh_from_db()
        assert assignment.employee_id is None


class TestShiftsOfWhoeverLeaves:
    def remove(self, api, shop):  # noqa: F811
        return api.login(shop["manager"]).client.delete(
            f"/api/employees/{shop['employee'].pk}?location_id={shop['location'].pk}"
        )

    def test_published_shifts_ahead_are_empty_and_past_ones_stay(self, api, shop):  # noqa: F811
        today = timezone.localdate()
        SchedulePeriod.objects.filter(pk=shop["period"].pk).update(
            start=today + timedelta(days=1), end=today + timedelta(days=20)
        )
        shop["period"].refresh_from_db()
        ahead = schedule(shop, published=True)
        SchedulePeriod.objects.filter(pk=shop["period"].pk).update(start=today - timedelta(days=3))
        shift = ahead.shift
        begun = Shift.objects.create(
            version=shift.version,
            location=shift.location,
            date=timezone.localdate() - timedelta(days=1),
            shift_type=shift.shift_type,
            position=shift.position,
            start_at=timezone.now() - timedelta(days=1),
            end_at=timezone.now() - timedelta(hours=16),
            slot_key="begun",
        )
        worked = Assignment.objects.create(shift=begun, employee=shop["employee"])
        offer, *_ = marketplace.offer_shift(ahead, shop["employee"])
        boss = add_manager(shop)

        assert self.remove(api, shop).status_code == 200

        ahead.refresh_from_db()
        worked.refresh_from_db()
        offer.refresh_from_db()
        assert ahead.employee_id is None and worked.employee_id == shop["employee"].pk
        assert offer.status == ShiftOffer.Status.EXPIRED
        event = AssignmentEvent.objects.get()
        assert (event.from_employee_id, event.to_employee_id, event.by) == (
            shop["employee"].pk,
            None,
            shop["manager"],
        )
        assert ScheduleVersion.objects.get().scores["holes"] >= 1
        # The other manager hears about the empty place, the one who did it does not.
        told = Notification.objects.get(kind="shifts_freed")
        assert told.user == boss.user
        assert "jest wolna zmiana" in notification_text(told.kind, told.payload)
        assert "okres=" in push_path(told.kind, told.payload)

    def test_every_draft_is_freed_and_the_person_stays_in_the_history(self, api, shop):  # noqa: F811
        first = schedule(shop, published=False)
        old = ScheduleVersion.objects.get()
        old.status = ScheduleVersion.Status.SUPERSEDED
        old.save()
        second = ScheduleVersion.objects.create(period=shop["period"], number=2)
        copy = Shift.objects.get(pk=first.shift_id)
        copy.pk, copy.version = None, second
        copy._state.adding = True
        copy.save()
        newest = Assignment.objects.create(shift=copy, employee=shop["employee"], pinned=True)

        assert self.remove(api, shop).status_code == 200

        for row in (first, newest):  # the older one may still be brought back
            row.refresh_from_db()
            assert row.employee_id is None and not row.pinned
        assert EmployeeProfile.objects.get(pk=shop["employee"].pk).removed_at is not None
        assert not AssignmentEvent.objects.exists()

    def test_leaving_one_of_two_locations_frees_only_the_shifts_there(self, api, shop):  # noqa: F811
        here = schedule(shop, published=True)
        rynek = Location.objects.create(company=shop["company"], name="Rynek")
        shop["employee"].extra_locations.add(rynek)
        there = Shift.objects.create(
            version=here.shift.version,
            location=rynek,
            date=here.shift.date,
            shift_type=None,
            position=here.shift.position,
            start_at=here.shift.start_at + timedelta(days=1),
            end_at=here.shift.end_at + timedelta(days=1),
            slot_key="there",
        )
        there = Assignment.objects.create(shift=there, employee=shop["employee"])

        assert self.remove(api, shop).status_code == 200

        here.refresh_from_db()
        there.refresh_from_db()
        assert here.employee_id is None and there.employee_id == shop["employee"].pk
        told = Notification.objects.get(user=shop["worker"], kind="shifts_taken_off")
        assert shop["location"].name in notification_text(told.kind, told.payload)

    def test_a_schedule_arranged_meanwhile_does_not_bring_the_person_back(self, api, shop):  # noqa: F811
        from types import SimpleNamespace as Fake

        slot = Fake(id="x", location=str(shop["location"].pk), start_utc=timezone.now() + timedelta(days=2))
        person = str(shop["employee"].pk)
        problem = Fake(slots=[slot], employee_by_id={person: Fake(works_in=lambda _: True)})
        assert not generation._somebody_left(Fake(problem=problem), {"x": person})
        assert self.remove(api, shop).status_code == 200
        assert generation._somebody_left(Fake(problem=problem), {"x": person})
        assert not generation._somebody_left(Fake(problem=problem), {"x": None})


@pytest.mark.django_db(transaction=True)
def test_promoted_and_removed_at_once(shop):  # noqa: F811
    from apps.staffing import removal
    from apps.tenancy import managers

    person = shop["employee"]
    results = at_once(
        lambda: managers.promote(person, shop["location"]) and "made",
        lambda: removal.remove_from_location(person, shop["location"], shop["manager"]) and "removed",
    )
    assert "removed" in results and set(results) <= {"made", "removed", 404}
    # Promoted first: removing from the people list leaves the role; removed first: nobody to promote.
    kept = Membership.objects.filter(pk=person.membership_id).first()
    assert (kept is not None and kept.role == Role.MANAGER) == ("made" in results)


@pytest.mark.django_db(transaction=True)
def test_somebody_just_made_a_manager_is_not_switched_off(shop):  # noqa: F811
    from apps.tenancy import managers

    person, boss = shop["employee"], add_manager(shop)

    def switch_off():
        client = Client()
        client.force_login(boss.user)
        body = {"is_active": False}
        return client.patch(f"/api/employees/{person.pk}", body, content_type="application/json").status_code

    assert behind(lambda: managers.promote(person, shop["location"]).role, switch_off) == (Role.MANAGER, 403)
    person.refresh_from_db()
    assert person.is_active


class TestWhoRemovesAManager:
    """Only the owner takes a manager off a location's people list, and nobody but the owner takes the owner off."""

    def remove(self, api, shop, by, person):  # noqa: F811
        return api.login(by).client.delete(f"/api/employees/{person.pk}?location_id={shop['location'].pk}")

    def shown(self, api, shop, by) -> dict:  # noqa: F811
        rows = api.login(by).get(f"/api/locations/{shop['location'].pk}/employees").json()
        return {row["id"]: row["can_remove"] for row in rows}

    def test_another_manager_cannot_and_the_shifts_stay(self, api, shop):  # noqa: F811
        assignment = schedule(shop, published=True)
        make(api, shop)
        boss = add_manager(shop)
        person = str(shop["employee"].pk)

        assert self.shown(api, shop, boss.user) == {person: False}
        refused = self.remove(api, shop, boss.user, shop["employee"])

        assert refused.status_code == 403 and "tylko właściciel" in refused.json()["detail"]
        assignment.refresh_from_db()
        assert assignment.employee_id == shop["employee"].pk
        assert EmployeeProfile.objects.get(pk=person).removed_at is None
        assert not AssignmentEvent.objects.exists()
        assert not Notification.objects.filter(kind="shifts_freed").exists()
        # The owner still can.
        assert self.shown(api, shop, shop["manager"]) == {person: True}
        assert self.remove(api, shop, shop["manager"], shop["employee"]).status_code == 200

    def test_nobody_removes_the_owner_but_the_owner(self, api, shop):  # noqa: F811
        owner = works_here(shop, Membership.objects.get(user=shop["manager"]))
        boss = add_manager(shop)
        assert self.shown(api, shop, boss.user) == {str(shop["employee"].pk): True, str(owner.pk): False}
        assert self.remove(api, shop, boss.user, owner).status_code == 403
        assert self.shown(api, shop, shop["manager"])[str(owner.pk)]
        assert self.remove(api, shop, shop["manager"], owner).status_code == 200
        assert Membership.objects.get(user=shop["manager"]).role == Role.OWNER

    def test_a_manager_of_another_location_who_works_here(self, api, shop):  # noqa: F811
        rynek = Location.objects.create(company=shop["company"], name="Rynek")
        person = works_here(shop, add_manager(shop, rynek, first_name="Jan"))
        boss = add_manager(shop)
        assert not self.shown(api, shop, boss.user)[str(person.pk)]
        assert self.remove(api, shop, boss.user, person).status_code == 403

    def test_a_manager_takes_themselves_off_the_shifts(self, api, shop):  # noqa: F811
        boss = add_manager(shop)
        own = works_here(shop, boss)
        assert self.shown(api, shop, boss.user)[str(own.pk)]
        assert self.remove(api, shop, boss.user, own).status_code == 200
        assert Membership.objects.filter(pk=boss.pk, role=Role.MANAGER, locations=shop["location"]).exists()

    def test_an_invitation_is_no_way_round(self, api, shop):  # noqa: F811
        """A manager of another location invited to work here: whoever invited them may think again, until the owner
        makes them a manager here."""
        rynek = Location.objects.create(company=shop["company"], name="Rynek")
        person = add_manager(shop, rynek, first_name="Jan")
        boss = add_manager(shop)
        invite = f"/api/locations/{shop['location'].pk}/invitations"

        def invited():
            answer = api.login(boss.user).post(invite, {"phone": person.user.phone_e164})
            assert answer.status_code == 201
            return f"/api/invitations/{answer.json()['id']}/cancel"

        cancel = invited()
        profile = EmployeeProfile.objects.get(membership=person)
        assert self.shown(api, shop, boss.user)[str(profile.pk)]
        assert api.post(cancel).status_code == 200
        cancel = invited()
        profile = EmployeeProfile.objects.get(membership=person)
        assert make(api, shop, profile).status_code == 201
        assert api.login(boss.user).post(cancel).status_code == 403
        assert Invitation.objects.filter(location=shop["location"], status=InvitationStatus.PENDING).exists()
        assert not self.shown(api, shop, boss.user)[str(profile.pk)]
        assert self.remove(api, shop, boss.user, profile).status_code == 403
        assert EmployeeProfile.objects.get(pk=profile.pk).removed_at is None


class TestWhoSwitchesAManagerOff:
    """Switching off the schedule and back on ("W grafiku") follows the same rule as removing."""

    def switch(self, api, by, person, active=False):
        return api.login(by).client.patch(
            f"/api/employees/{person.pk}", {"is_active": active}, content_type="application/json"
        )

    def test_a_manager_or_the_owner_only_by_the_owner(self, api, shop):  # noqa: F811
        rynek = Location.objects.create(company=shop["company"], name="Rynek")
        boss = add_manager(shop)
        make(api, shop)
        people = [
            shop["employee"],  # runs this location too
            works_here(shop, add_manager(shop, rynek, first_name="Jan")),
            works_here(shop, Membership.objects.get(user=shop["manager"])),
        ]
        for person in people:
            refused = self.switch(api, boss.user, person)
            assert refused.status_code == 403 and "tylko właściciel" in refused.json()["detail"]
            person.refresh_from_db()
            assert person.is_active
            assert self.switch(api, shop["manager"], person).json()["is_active"] is False
            assert self.switch(api, boss.user, person, active=True).status_code == 403
            person.refresh_from_db()
            assert not person.is_active
            # Everything else about the person still saves, also with the switch sent as it is.
            same = api.login(boss.user).client.patch(
                f"/api/employees/{person.pk}",
                {"is_active": False, "max_hours_month": 100},
                content_type="application/json",
            )
            assert same.status_code == 200 and same.json()["max_hours_month"] == 100

    def test_the_team_themselves_and_a_plain_employee(self, api, shop):  # noqa: F811
        boss = add_manager(shop)
        own = works_here(shop, boss)
        owner = works_here(shop, Membership.objects.get(user=shop["manager"]))
        team = User.objects.create_user(next_phone(), first_name="Zespół", is_support=True)
        for by, person in [(team, own), (team, owner), (boss.user, own), (boss.user, shop["employee"])]:
            for active in (False, True):
                assert self.switch(api, by, person, active).json()["is_active"] is active


def test_declining_tells_the_managers_of_every_location_with_an_empty_place(api, shop):  # noqa: F811
    """Invited to one location and lent to another one: each location's managers hear about their own places."""
    boss = add_manager(shop)
    rynek = Location.objects.create(company=shop["company"], name="Rynek")
    neighbour = add_manager(shop, rynek, first_name="Jan")
    answer = api.login(shop["manager"]).post(
        f"/api/locations/{shop['location'].pk}/invitations", {"phone": "+48602300410", "first_name": "Ewa"}
    )
    person = EmployeeProfile.objects.get(membership__user__invited_phone="+48602300410")
    here = schedule(shop, published=True)
    period = SchedulePeriod.objects.create(
        location=rynek, start=shop["period"].start, end=shop["period"].end, status="published"
    )
    version = ScheduleVersion.objects.create(
        period=period, number=1, status=ScheduleVersion.Status.PUBLISHED, published_at=timezone.now()
    )
    there = Shift.objects.create(
        version=version,
        location=rynek,
        date=here.shift.date + timedelta(days=1),
        shift_type=None,
        position=Position.objects.create(location=rynek, name="Sprzedawca"),
        start_at=here.shift.start_at + timedelta(days=1),
        end_at=here.shift.end_at + timedelta(days=1),
        slot_key="there",
    )
    lent = Assignment.objects.create(shift=there, employee=person, borrowed=True)
    Assignment.objects.filter(pk=here.pk).update(employee=person)

    invited = User.objects.create_user("+48602300410")
    assert api.login(invited).post(f"/api/invitations/{answer.json()['id']}/decline").status_code == 200

    for row in (here, lent):
        row.refresh_from_db()
        assert row.employee_id is None
    kinds = {
        user: set(Notification.objects.filter(user=user).values_list("kind", flat=True))
        for user in (boss.user, neighbour.user, shop["manager"])
    }
    assert kinds[boss.user] == {"invitation_declined"}  # it says how many places are empty there
    assert kinds[neighbour.user] == {"shifts_freed"}
    assert kinds[shop["manager"]] == {"invitation_declined", "shifts_freed"}
    told = Notification.objects.get(user=neighbour.user)
    assert told.payload["location_name"] == "Rynek" and told.payload["name"] == "Ewa"
    assert f"okres={period.pk}" in push_path(told.kind, told.payload)
