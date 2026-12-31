# ruff: noqa: F811  (fixtures are imported from the other test modules)
""" "Usunięte" for a location's settings: positions, kinds of shift, closed days, spare sets, and for groups and
locations (docs/plan.md section 88)."""

from datetime import time, timedelta

import pytest

from apps.deletions.models import Deletion
from apps.rules.models import RuleSetting
from apps.staffing import deleting
from apps.staffing.models import (
    LocationClosure,
    Position,
    PositionExperience,
    ShiftType,
    SpareStaffingRule,
    StaffingException,
    StaffingRule,
)
from apps.staffing.removal import remove_from_location
from apps.tenancy.models import Membership, Role
from tests.test_generation import MON, add_employee, shop  # noqa: F401  (fixture)
from tests.test_restoring import changed, everything, listed, restore
from tests.test_schedule_editing import draft  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


def waiting(api, company):
    return [(row["kind"], row["title"]) for row in listed(api, company)["waiting"]]


@pytest.fixture
def cook(shop):
    """A second position with staffing in the main and a spare set, an exception, two people and a rule naming it."""
    company, location, morning = shop["company"], shop["location"], shop["shift_type"]
    position = Position.objects.create(location=location, name="Kucharz")
    ewa, jan = shop["people"][1], shop["people"][2]
    ewa.positions.add(position)
    jan.positions.add(position)
    PositionExperience.objects.create(employee=ewa, position=position, level=3)
    StaffingRule.objects.create(location=location, weekday=0, shift_type=morning, position=position, count=1)
    SpareStaffingRule.objects.create(
        location=location, staffing_set=2, weekday=0, shift_type=morning, position=position, count=2
    )
    StaffingException.objects.create(location=location, date=MON, shift_type=morning, position=position, count=3)
    rule = RuleSetting.objects.create(
        company=company,
        location=location,
        rule_code="min_rest",
        enabled=False,
        position=50,
        params={"position": str(position.pk), "hours": 11},
    )
    return {"position": position, "rule": rule}


# ---------------------------------------------------------------------------------------------------- positions


def test_a_deleted_position_comes_back_with_its_staffing_and_people(api, shop, cook):
    api.login(shop["manager"])
    before = everything()

    deleted = api.client.delete(f"/api/positions/{cook['position'].id}")

    assert deleted.status_code == 200 and not Position.objects.filter(name="Kucharz").exists()
    assert "position" not in RuleSetting.objects.get(pk=cook["rule"].pk).params
    assert waiting(api, shop["company"]) == [("position", "Stanowisko „Kucharz”")]
    answer = restore(api, deleted)
    assert answer.status_code == 200 and answer.json()["notes"] == []
    assert changed(before) == {}


def test_a_position_that_schedules_use_is_hidden_and_shown_again(api, shop, draft):
    api.login(shop["manager"])
    seller = shop["position"]
    before = everything()

    deleted = api.client.delete(f"/api/positions/{seller.id}")

    seller.refresh_from_db()
    assert deleted.status_code == 200 and seller.removed_at is not None and not seller.employees.exists()
    assert not StaffingRule.objects.exists()
    assert restore(api, deleted).status_code == 200
    assert changed(before) == {}


def test_a_position_does_not_come_back_next_to_one_with_its_name(api, shop, cook):
    api.login(shop["manager"])
    deleted = api.client.delete(f"/api/positions/{cook['position'].id}")
    Position.objects.create(location=shop["location"], name="Kucharz")

    answer = restore(api, deleted)

    assert answer.status_code == 409 and "stanowisko o tej nazwie" in answer.json()["detail"]
    assert Position.objects.filter(name="Kucharz").count() == 1 and not PositionExperience.objects.exists()


def test_a_position_comes_back_without_people_and_shifts_that_are_gone(api, shop, cook):
    api.login(shop["manager"])
    ewa, jan = shop["people"][1], shop["people"][2]
    deleted = api.client.delete(f"/api/positions/{cook['position'].id}")
    remove_from_location(ewa, shop["location"], shop["manager"])
    shop["shift_type"].delete()

    answer = restore(api, deleted)

    assert answer.status_code == 200 and len(answer.json()["notes"]) == 1
    position = Position.objects.get(name="Kucharz")
    assert list(position.employees.all()) == [jan]
    assert not StaffingRule.objects.filter(position=position).exists()
    assert not PositionExperience.objects.exists()


def test_a_rule_changed_since_keeps_its_new_settings(api, shop, cook):
    api.login(shop["manager"])
    deleted = api.client.delete(f"/api/positions/{cook['position'].id}")
    RuleSetting.objects.filter(pk=cook["rule"].pk).update(params={"hours": 12})

    assert restore(api, deleted).status_code == 200

    assert RuleSetting.objects.get(pk=cook["rule"].pk).params == {"hours": 12}


def test_a_rule_that_is_on_still_stops_the_deletion(api, shop, cook):
    api.login(shop["manager"])
    RuleSetting.objects.filter(pk=cook["rule"].pk).update(enabled=True)

    answer = api.client.delete(f"/api/positions/{cook['position'].id}")

    assert answer.status_code == 409 and not Deletion.objects.exists()
    assert Position.objects.filter(name="Kucharz").exists()


# ------------------------------------------------------------------------------------------------ kinds of shift


def test_a_deleted_kind_of_shift_comes_back_with_its_staffing_and_its_saved_shifts(api, shop, cook, draft):
    api.login(shop["manager"])
    morning = shop["shift_type"]
    RuleSetting.objects.filter(pk=cook["rule"].pk).update(params={"shift_type": str(morning.pk)})
    before = everything()

    deleted = api.client.delete(f"/api/shift-types/{morning.id}")

    assert deleted.status_code == 200 and not ShiftType.objects.exists() and not StaffingRule.objects.exists()
    assert not SpareStaffingRule.objects.exists() and not StaffingException.objects.exists()
    assert waiting(api, shop["company"]) == [("shift_type", "Zmiana „Ranna” z obsadą")]
    assert restore(api, deleted).status_code == 200
    assert changed(before) == {}


def test_a_kind_of_shift_does_not_come_back_next_to_one_with_its_name(api, shop):
    api.login(shop["manager"])
    deleted = api.client.delete(f"/api/shift-types/{shop['shift_type'].id}")
    ShiftType.objects.create(location=shop["location"], name="Ranna", start_time=time(7), end_time=time(15))

    answer = restore(api, deleted)

    assert answer.status_code == 409 and "zmiana o tej nazwie" in answer.json()["detail"]
    assert not StaffingRule.objects.exists()


def test_staffing_of_a_position_hidden_since_stays_out(api, shop, cook, draft):
    api.login(shop["manager"])
    deleted = api.client.delete(f"/api/shift-types/{shop['shift_type'].id}")
    assert api.client.delete(f"/api/positions/{shop['position'].id}").status_code == 200  # hidden: the draft uses it

    answer = restore(api, deleted)

    assert answer.status_code == 200 and len(answer.json()["notes"]) == 1
    assert set(StaffingRule.objects.values_list("position__name", flat=True)) == {"Kucharz"}


# -------------------------------------------------------------------------------------------------- closed days


def test_a_deleted_closed_day_comes_back(api, shop):
    api.login(shop["manager"])
    closure = LocationClosure.objects.create(location=shop["location"], date=MON, note="Remont")
    before = everything()

    deleted = api.client.delete(f"/api/closures/{closure.id}")

    assert deleted.status_code == 200 and not LocationClosure.objects.exists()
    assert waiting(api, shop["company"]) == [("closure", f"Dzień zamknięcia {MON.day}.{MON:%m.%Y}")]
    assert restore(api, deleted).status_code == 200
    assert changed(before) == {}


def test_a_closed_day_added_again_stays(api, shop):
    api.login(shop["manager"])
    closure = LocationClosure.objects.create(location=shop["location"], date=MON, note="Remont")
    deleted = api.client.delete(f"/api/closures/{closure.id}")
    LocationClosure.objects.create(location=shop["location"], date=MON, note="Święto")

    answer = restore(api, deleted)

    assert answer.status_code == 409 and LocationClosure.objects.get().note == "Święto"


# ---------------------------------------------------------------------------------------------------- spare sets


def staffing(api, shop, spare):
    morning, seller = shop["shift_type"], shop["position"]
    cell = {"shift_type_id": str(morning.id), "position_id": str(seller.id)}
    body = {
        "cells": [{**cell, "weekday": day, "count": 2} for day in range(7)],
        "spare": [{**cell, "weekday": day, "count": count, "staffing_set": number} for number, day, count in spare],
    }
    return api.client.put(f"/api/locations/{shop['location'].id}/staffing", body, content_type="application/json")


def test_a_spare_set_left_out_of_the_saved_staffing_comes_back(api, shop):
    api.login(shop["manager"])
    assert staffing(api, shop, [(2, 0, 1), (2, 1, 1), (3, 0, 3)]).status_code == 200
    kept = {(r.staffing_set, r.weekday, r.count) for r in SpareStaffingRule.objects.all()}

    assert staffing(api, shop, [(3, 0, 3)]).status_code == 200  # "Usuń ten zestaw" for the first spare one

    assert set(SpareStaffingRule.objects.values_list("staffing_set", flat=True)) == {3}
    (row,) = listed(api, shop["company"])["waiting"]
    assert (row["kind"], row["title"]) == ("shift_set", "Zestaw zapasowy 1")
    assert restore(api, row["id"]).status_code == 200
    assert {(r.staffing_set, r.weekday, r.count) for r in SpareStaffingRule.objects.all()} == kept


def test_saving_the_same_sets_writes_nothing_down(api, shop):
    api.login(shop["manager"])
    staffing(api, shop, [(2, 0, 1)])

    assert staffing(api, shop, [(2, 0, 4)]).status_code == 200

    assert not Deletion.objects.exists()


def test_a_spare_set_saved_again_stays(api, shop):
    api.login(shop["manager"])
    staffing(api, shop, [(2, 0, 1)])
    staffing(api, shop, [])
    (row,) = listed(api, shop["company"])["waiting"]
    staffing(api, shop, [(2, 0, 4)])

    answer = restore(api, row["id"])

    assert answer.status_code == 409 and "znowu zapisany" in answer.json()["detail"]
    assert SpareStaffingRule.objects.get().count == 4


def test_a_spare_set_comes_back_only_on_days_that_still_have_a_main_one(api, shop):
    api.login(shop["manager"])
    staffing(api, shop, [(2, 0, 1), (2, 1, 1)])
    staffing(api, shop, [])
    (row,) = listed(api, shop["company"])["waiting"]
    StaffingRule.objects.filter(weekday=1).delete()

    answer = restore(api, row["id"])

    assert answer.status_code == 200 and len(answer.json()["notes"]) == 1
    assert list(SpareStaffingRule.objects.values_list("weekday", flat=True)) == [0]


# ------------------------------------------------------------------------------------------------- who and where


def test_another_locations_manager_does_not_see_or_restore_a_locations_settings(api, shop, make_company):
    from apps.accounts.models import User
    from apps.tenancy.models import Location

    api.login(shop["manager"])
    deleted = api.client.delete(f"/api/shift-types/{shop['shift_type'].id}")
    other = Location.objects.create(company=shop["company"], name="Drugi lokal")
    manager = User.objects.create_user("+48600700801", first_name="Inny")
    Membership.objects.create(company=shop["company"], user=manager, role=Role.MANAGER).locations.add(other)
    stranger = make_company("Obca")["manager"]

    api.login(manager)
    assert listed(api, shop["company"])["waiting"] == []
    assert restore(api, deleted).status_code == 403
    api.login(stranger)
    assert restore(api, deleted).status_code == 404
    api.login(shop["worker"])
    assert restore(api, deleted).status_code == 403
    assert not ShiftType.objects.filter(location=shop["location"]).exists()


def test_the_assistant_deletes_with_the_same_functions(shop):
    closure = LocationClosure.objects.create(location=shop["location"], date=MON + timedelta(days=1))

    deletion = deleting.delete_closure(closure, shop["manager"], via="assistant")

    assert deletion.via == "assistant" and deletion.location == shop["location"]


# ---------------------------------------------------------------------------------------- groups and locations


@pytest.fixture
def chain(shop):
    """Two locations in a group with a rule and weights of its own; the second location has nothing else."""
    from apps.rules.models import WeightProfile
    from apps.tenancy.models import Location, LocationGroup

    company = shop["company"]
    group = LocationGroup.objects.create(company=company, name="Krakowskie")
    second = Location.objects.create(company=company, name="Drugi lokal", group=group)
    Location.objects.filter(pk=shop["location"].pk).update(group=group)
    RuleSetting.objects.create(company=company, group=group, rule_code="min_rest", position=1, params={"hours": 11})
    RuleSetting.objects.create(company=company, location=second, rule_code="max_days_in_row", position=2)
    WeightProfile.objects.create(company=company, group=group)
    return {"group": group, "second": second}


def test_a_deleted_group_comes_back_and_its_locations_follow_it_again(api, shop, chain):
    from apps.tenancy.models import Location, LocationGroup

    api.login(shop["manager"])
    before = everything()

    deleted = api.client.delete(f"/api/groups/{chain['group'].id}")

    assert deleted.status_code == 200 and not LocationGroup.objects.exists()
    assert RuleSetting.objects.filter(location=shop["location"], rule_code="min_rest").exists()
    assert waiting(api, shop["company"]) == [("group", "Grupa lokali „Krakowskie” (2 lokale)")]
    answer = restore(api, deleted)
    assert answer.status_code == 200 and answer.json()["notes"] == []
    assert changed(before) == {}
    assert Location.objects.filter(group=chain["group"]).count() == 2


def test_a_location_whose_rules_changed_since_stays_out_of_the_restored_group(api, shop, chain):
    from apps.tenancy.models import Location

    api.login(shop["manager"])
    deleted = api.client.delete(f"/api/groups/{chain['group'].id}")
    RuleSetting.objects.filter(location=chain["second"], rule_code="min_rest").update(params={"hours": 9})

    answer = restore(api, deleted)

    assert answer.status_code == 200
    assert answer.json()["notes"] == [
        "Poza grupą zostaje: Drugi lokal. Od usunięcia grupy ma inną grupę albo zmienione zasady."
    ]
    assert Location.objects.get(pk=chain["second"].pk).group is None
    assert RuleSetting.objects.get(location=chain["second"], rule_code="min_rest").params == {"hours": 9}
    assert Location.objects.get(pk=shop["location"].pk).group == chain["group"]
    assert not RuleSetting.objects.filter(location=shop["location"], rule_code="min_rest").exists()


def test_a_group_does_not_come_back_next_to_one_with_its_name(api, shop, chain):
    from apps.tenancy.models import LocationGroup

    api.login(shop["manager"])
    deleted = api.client.delete(f"/api/groups/{chain['group'].id}")
    LocationGroup.objects.create(company=shop["company"], name="Krakowskie")

    answer = restore(api, deleted)

    assert answer.status_code == 409 and "grupa o tej nazwie" in answer.json()["detail"]


def test_a_deleted_location_comes_back_with_its_settings_and_its_managers(api, shop, chain):
    from apps.accounts.models import User
    from apps.tenancy.models import Invitation, Location

    api.login(shop["manager"])
    second, company = chain["second"], shop["company"]
    position = Position.objects.create(location=second, name="Barista")
    evening = ShiftType.objects.create(location=second, name="Wieczorna", start_time=time(14), end_time=time(22))
    StaffingRule.objects.create(location=second, weekday=0, shift_type=evening, position=position, count=1)
    LocationClosure.objects.create(location=second, date=MON)
    manager = User.objects.create_user("+48600700802", first_name="Kierownik")
    Membership.objects.create(company=company, user=manager, role=Role.MANAGER).locations.add(second)
    Invitation.objects.create(company=company, location=second, phone_e164="+48600700803", role=Role.MANAGER)
    closure = LocationClosure.objects.get(location=second)
    earlier = api.client.delete(f"/api/closures/{closure.id}")  # an entry of "Usunięte" about this location
    LocationClosure.objects.create(location=second, date=MON)
    before = everything()

    deleted = api.client.delete(f"/api/locations/{second.id}")

    assert deleted.status_code == 200 and not Location.objects.filter(name="Drugi lokal").exists()
    assert not Position.objects.filter(name="Barista").exists()
    assert ("location", "Lokal „Drugi lokal” z ustawieniami") in waiting(api, company)
    api.login(manager)
    assert listed(api, company)["waiting"] == [] and restore(api, deleted).status_code == 403
    api.login(shop["manager"])
    assert restore(api, deleted).status_code == 200
    assert {key: diff for key, diff in changed(before).items() if set(diff) != {"last_login"}} == {}
    api.login(manager)  # the location's manager sees its entries again
    assert {row["id"] for row in listed(api, company)["waiting"]} == {earlier.json()["deletion_id"]}
    assert Deletion.objects.get(pk=deleted.json()["deletion_id"]).location == second


def test_a_location_does_not_come_back_next_to_one_with_its_name(api, shop, chain):
    from apps.tenancy.models import Location

    api.login(shop["manager"])
    deleted = api.client.delete(f"/api/locations/{chain['second'].id}")
    Location.objects.create(company=shop["company"], name="Drugi lokal")

    answer = restore(api, deleted)

    assert answer.status_code == 409 and "lokal o tej nazwie" in answer.json()["detail"]


def test_a_location_with_people_or_schedules_is_still_not_deleted(api, shop):
    api.login(shop["manager"])

    answer = api.client.delete(f"/api/locations/{shop['location'].id}")

    assert answer.status_code == 409 and not Deletion.objects.exists()
