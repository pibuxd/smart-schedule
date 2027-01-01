# ruff: noqa: F811  (the `shop` fixture is imported)
"""Several equivalent sets of shifts for a weekday (docs/plan.md section 83): saving them, and what arranging, pins,
publishing and changing places in the schedule do with them."""

from datetime import UTC, datetime, time, timedelta

import pytest
from django.db import connection
from django.utils import timezone

from apps.availability.models import AvailabilityDay
from apps.rules.models import RuleSetting
from apps.scheduling import editing
from apps.scheduling.generation import request_generation, run_generation
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion, Shift
from apps.scheduling.problem_builder import build_problem
from apps.staffing.models import (
    MAIN_SET,
    DaySetChoice,
    PositionExperience,
    ShiftType,
    SpareStaffingRule,
    StaffingException,
    StaffingRule,
)
from apps.staffing.shortage import experienced_shortage
from tests.test_generation import FAST, MON, TODAY, _ctx, shop  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

HOURS = {
    "Rano": (time(5, 30), time(12, 30)),
    "Środek": (time(8), time(16)),
    "Popołudnie": (time(12, 30), time(20)),
    "Długa": (time(5, 30), time(15)),
    "Wieczór": (time(15), time(20)),
}
MAIN, SPARE = ("Rano", "Środek", "Popołudnie"), ("Długa", "Środek", "Wieczór")


def save_sets(location, seller, kinds, main, spare):
    StaffingRule.objects.all().delete()
    SpareStaffingRule.objects.all().delete()
    for number, names in ((MAIN_SET, main), (2, spare)):
        for name in names:
            cell = {"location": location, "weekday": 0, "shift_type": kinds[name], "position": seller, "count": 1}
            if number == MAIN_SET:
                StaffingRule.objects.create(**cell)
            else:
                SpareStaffingRule.objects.create(staffing_set=number, **cell)


@pytest.fixture
def sets(shop):
    """Mondays: 5:30-12:30 + 8-16 + 12:30-20, or 5:30-15 + 8-16 + 15-20 (one seller each). No other days."""
    location, seller = shop["location"], shop["position"]
    kinds = {
        name: ShiftType.objects.create(location=location, name=name, start_time=start, end_time=end)
        for name, (start, end) in HOURS.items()
    }
    save_sets(location, seller, kinds, MAIN, SPARE)
    return {**shop, "kinds": kinds}


def evening_only(shop):
    """One of the three people comes on Monday only at 15:00, so nobody could take 12:30-20:00."""
    ola, ewa, jan = shop["people"]
    for person, start, end in ((ola, 15, 21), (ewa, 5, 16), (jan, 5, 16)):
        AvailabilityDay.objects.create(
            employee=person, date=MON, state="neutral", from_time=time(start), to_time=time(end)
        )
    return ola


def arrange(shop, **options):
    run = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **options, **FAST)
    assert run.status == "succeeded", run.error
    return run.versions.get()


def shifts(version):
    return set(version.shifts.values_list("shift_type__name", flat=True))


def put(api, path, data):
    return api.client.put(path, data, content_type="application/json")


# ------------------------------------------------------------------------------------------------- arranging


def test_the_main_set_is_used_when_it_can_be_filled(sets):
    version = arrange(sets)
    assert shifts(version) == set(MAIN)
    assert version.is_complete and version.scores["slots"] == 3
    assert version.scores["notes"] == []


def test_the_spare_set_when_the_main_one_would_leave_a_hole(sets):
    ola = evening_only(sets)
    version = arrange(sets)
    assert shifts(version) == set(SPARE)
    assert version.is_complete and version.scores["slots"] == 3
    assert version.scores["notes"] == [f"Zestaw zapasowy 1 zamiast głównego: {MON:%d.%m}."]
    assert Assignment.objects.get(shift__version=version, shift__shift_type__name="Wieczór").employee == ola
    keys = version.shifts.values_list("slot_key", flat=True)
    assert all("#" not in key for key in keys)  # saved under the ordinary keys of places


def test_sets_on_every_weekday_are_chosen_day_by_day(sets):
    """Both sets on all seven days, as when the manager ticks the whole week: only the day that needs the spare set
    gets it."""
    location, seller, kinds = sets["location"], sets["position"], sets["kinds"]
    for weekday in range(1, 7):
        for name in MAIN:
            StaffingRule.objects.create(
                location=location, weekday=weekday, shift_type=kinds[name], position=seller, count=1
            )
        for name in SPARE:
            SpareStaffingRule.objects.create(
                staffing_set=2, location=location, weekday=weekday, shift_type=kinds[name], position=seller, count=1
            )
    ola, ewa, jan = sets["people"]
    tuesday = MON + timedelta(days=1)
    for person, start, end in ((ola, 15, 21), (ewa, 5, 16), (jan, 5, 16)):
        AvailabilityDay.objects.create(
            employee=person, date=tuesday, state="neutral", from_time=time(start), to_time=time(end)
        )

    version = arrange(sets)

    used: dict = {}
    for day, name in version.shifts.values_list("date", "shift_type__name"):
        used.setdefault(day, set()).add(name)
    assert used == {MON + timedelta(days=n): set(SPARE if n == 1 else MAIN) for n in range(7)}
    assert version.is_complete
    assert version.scores["notes"] == [f"Zestaw zapasowy 1 zamiast głównego: {tuesday:%d.%m}."]


def test_a_pinned_shift_keeps_the_set_of_its_day(sets):
    evening_only(sets)
    first = arrange(sets)
    seat = Assignment.objects.get(shift__version=first, shift__shift_type__name="Długa")
    Assignment.objects.filter(pk=seat.pk).update(pinned=True)
    AvailabilityDay.objects.all().delete()  # now the main set would do

    again = arrange(sets)
    assert shifts(again) == set(SPARE)
    assert Assignment.objects.get(shift__version=again, shift__shift_type__name="Długa").employee == seat.employee
    assert again.scores["notes"] == [f"Zestaw zapasowy 1 zamiast głównego: {MON:%d.%m}."]

    Assignment.objects.filter(shift__version=again).update(pinned=False)
    assert shifts(arrange(sets)) == set(MAIN)


def test_the_pin_finds_its_set_also_after_the_manager_swapped_them(sets):
    evening_only(sets)
    version = arrange(sets)
    Assignment.objects.filter(shift__version=version).update(pinned=True)
    save_sets(sets["location"], sets["position"], sets["kinds"], SPARE, MAIN)
    assert shifts(arrange(sets)) == set(SPARE)


def test_a_published_day_stays_on_the_set_people_know(sets):
    evening_only(sets)
    version = arrange(sets)
    editing.publish(version, sets["manager"])
    AvailabilityDay.objects.all().delete()
    again = arrange(sets)
    assert shifts(again) == set(SPARE)
    assert again.scores["stability_changes"] == 0


def test_a_date_with_its_own_staffing_uses_only_the_main_set(sets):
    evening_only(sets)
    kind = sets["kinds"]["Środek"]
    StaffingException.objects.create(
        location=sets["location"], date=MON, shift_type=kind, position=sets["position"], count=2
    )
    built = build_problem([sets["period"]], today=TODAY)
    assert not built.problem.day_sets and len(built.problem.slots) == 4
    assert not any(s.staffing_set for s in built.problem.slots)


def test_a_spare_set_that_says_nothing_is_no_choice(sets):
    save_sets(sets["location"], sets["position"], sets["kinds"], MAIN, MAIN)
    assert not build_problem([sets["period"]], today=TODAY).problem.day_sets

    StaffingRule.objects.all().delete()  # closed that day: the spare one does not open it
    assert build_problem([sets["period"]], today=TODAY).problem.slots == ()


def test_sets_of_one_shift_with_other_hours(sets):
    """The same place in both sets: one key, the hours of the set that is used."""
    flexible = ShiftType.objects.create(location=sets["location"], name="Dostawy", kind="flexible")
    StaffingRule.objects.all().delete()
    SpareStaffingRule.objects.all().delete()
    base = {"location": sets["location"], "weekday": 0, "shift_type": flexible, "position": sets["position"]}
    StaffingRule.objects.create(**base, count=1, start_time=time(4), end_time=time(12))
    SpareStaffingRule.objects.create(**base, staffing_set=2, count=1, start_time=time(16), end_time=time(20))
    for person in sets["people"]:
        AvailabilityDay.objects.create(employee=person, date=MON, state="neutral", from_time=time(15), to_time=time(21))
    shift = arrange(sets).shifts.get()
    assert (shift.end_at - shift.start_at) == timedelta(hours=4)
    assert editing.used_set(shift.version, MON) == 2


# ---------------------------------------------------------------------------- places changed in the schedule


def test_a_place_added_to_a_day_with_the_spare_set_keeps_that_set(sets):
    evening_only(sets)
    version = arrange(sets)
    editing.add_seat(version, MON, sets["kinds"]["Środek"], sets["position"])

    day = dict(StaffingException.objects.values_list("shift_type__name", "count"))
    assert day == {"Rano": 0, "Popołudnie": 0, "Długa": 1, "Wieczór": 1, "Środek": 2}
    AvailabilityDay.objects.all().delete()
    again = arrange(sets)
    assert sorted(again.shifts.values_list("shift_type__name", flat=True)) == ["Długa", "Wieczór", "Środek", "Środek"]


def test_a_place_removed_from_a_day_with_the_spare_set(sets):
    evening_only(sets)
    version = arrange(sets)
    editing.remove_seat(version, str(version.shifts.get(shift_type__name="Środek").pk))
    assert shifts(arrange(sets)) == {"Długa", "Wieczór"}


def test_a_place_added_to_the_main_set_is_one_exception(sets):
    version = arrange(sets)
    editing.add_seat(version, MON, sets["kinds"]["Środek"], sets["position"])
    assert list(StaffingException.objects.values_list("shift_type__name", "count")) == [("Środek", 2)]


# ------------------------------------------------------------------------------------------------ settings


def cell(shop, name, weekday=0, **more):
    ids = {"shift_type_id": str(shop["kinds"][name].pk), "position_id": str(shop["position"].pk)}
    return {**ids, "weekday": weekday, "count": 1, **more}


def test_saving_and_reading_the_sets(api, sets):
    api.login(sets["manager"])
    url = f"/api/locations/{sets['location'].pk}/staffing"
    main = [cell(sets, name) for name in MAIN]
    spare = [cell(sets, name, staffing_set=3) for name in SPARE]

    body = put(api, url, {"cells": main, "spare": spare}).json()
    assert {c["shift_type_id"] for c in body["staffing"]} == {c["shift_type_id"] for c in main}
    assert [c["staffing_set"] for c in body["spare_staffing"]] == [3, 3, 3]

    # A tab opened before spare sets existed does not know about them, so it does not take them away.
    assert len(put(api, url, {"cells": main}).json()["spare_staffing"]) == 3
    assert put(api, url, {"cells": main, "spare": []}).json()["spare_staffing"] == []


def test_a_spare_set_needs_the_main_one_that_day(api, sets):
    api.login(sets["manager"])
    url = f"/api/locations/{sets['location'].pk}/staffing"
    main = [cell(sets, name) for name in MAIN]
    refused = put(api, url, {"cells": main, "spare": [cell(sets, "Długa", weekday=2, staffing_set=2)]})
    assert refused.status_code == 400
    assert refused.json()["detail"].startswith("Środa ma zestaw zapasowy 1, ale główny jest pusty.")
    assert (StaffingRule.objects.count(), SpareStaffingRule.objects.count()) == (3, 3)  # nothing changed
    for number in (1, 6):
        assert put(api, url, {"cells": main, "spare": [cell(sets, "Długa", staffing_set=number)]}).status_code == 422


def test_spare_sets_of_another_company(api, sets, make_company):
    other = make_company("Inna")
    api.login(sets["manager"])
    foreign = {**cell(sets, "Długa", staffing_set=2), "shift_type_id": str(other["shift_type"].pk)}
    body = {"cells": [cell(sets, "Rano")], "spare": [foreign]}
    assert put(api, f"/api/locations/{sets['location'].pk}/staffing", body).status_code == 400
    api.login(other["manager"])
    assert put(api, f"/api/locations/{sets['location'].pk}/staffing", body).status_code == 404


def test_experienced_people_are_short_only_when_every_set_needs_them(sets):
    def short():
        return [
            (s.needed, s.shift_name) for s in experienced_shortage(sets["company"].pk, sets["location"].pk, MON, MON)
        ]

    assert not PositionExperience.objects.exists()
    StaffingRule.objects.filter(shift_type__name="Rano").update(experienced=1)
    assert short() == []
    SpareStaffingRule.objects.filter(staffing_set=2, shift_type__name="Długa").update(experienced=1)
    assert short() == [(1, "Rano")]


def test_versions_of_one_period_can_use_different_sets(sets):
    evening_only(sets)
    first = arrange(sets)
    AvailabilityDay.objects.all().delete()
    second = arrange(sets)
    assert (shifts(first), shifts(second)) == (set(SPARE), set(MAIN))
    assert ScheduleVersion.objects.count() == 2 and Shift.objects.count() == 6
    sets["period"].refresh_from_db()
    assert sets["period"].status == SchedulePeriod.Status.DRAFT


def test_arranging_differently_counts_a_change_of_the_whole_set(sets):
    """The new schedule has none of the shifts of the last one, so everything changed, not nothing."""
    save_sets(sets["location"], sets["position"], sets["kinds"], ["Środek"], ["Wieczór"])
    for person in sets["people"]:
        AvailabilityDay.objects.create(employee=person, date=MON, state="neutral", from_time=time(15), to_time=time(21))
    assert shifts(arrange(sets)) == {"Wieczór"}
    AvailabilityDay.objects.all().delete()
    run = request_generation(_ctx(sets), [sets["period"]], different=True)[0]
    again = run_generation(run.pk, **FAST).versions.get()
    assert shifts(again) == {"Środek"}
    assert again.scores["notes"] == ["Ułożony inaczej niż wersja 1: inne osoby na 1 z 1 zmiany."]


def test_too_short_rest_with_the_main_set_brings_the_spare_one(sets):
    """Closing at 22:00 on Monday; on Tuesday the main set opens at 6:00 and the spare one at 9:00."""
    location, seller, (ola, ewa, jan) = sets["location"], sets["position"], sets["people"]
    hours = {"Zamknięcie": (14, 22), "Otwarcie": (6, 14), "Później": (9, 17)}
    kinds = {
        name: ShiftType.objects.create(location=location, name=name, start_time=time(start), end_time=time(end))
        for name, (start, end) in hours.items()
    }
    StaffingRule.objects.all().delete()
    SpareStaffingRule.objects.all().delete()
    cell = {"location": location, "position": seller, "count": 1}
    StaffingRule.objects.create(weekday=0, shift_type=kinds["Zamknięcie"], **cell)
    StaffingRule.objects.create(weekday=1, shift_type=kinds["Otwarcie"], **cell)
    SpareStaffingRule.objects.create(weekday=1, staffing_set=2, shift_type=kinds["Później"], **cell)
    tuesday = MON + timedelta(days=1)
    for person in (ewa, jan):  # only Ola can work these two days
        for day in (MON, tuesday):
            AvailabilityDay.objects.create(employee=person, date=day, state="cannot")

    RuleSetting.objects.all().delete()
    assert shifts(arrange(sets)) == {"Zamknięcie", "Otwarcie"}  # no rule about rest: the main set
    RuleSetting.objects.create(location=location, rule_code="min_rest_between_shifts", position=1, params={"hours": 11})
    version = arrange(sets)
    assert shifts(version) == {"Zamknięcie", "Później"}
    assert set(version.shifts.values_list("assignment__employee", flat=True)) == {ola.pk}
    assert version.scores["notes"] == [f"Zestaw zapasowy 1 zamiast głównego: {tuesday:%d.%m}."]

    AvailabilityDay.objects.filter(employee=ewa).delete()  # Ewa can open, so the main set keeps the rule too
    again = arrange(sets)
    assert shifts(again) == {"Zamknięcie", "Otwarcie"}
    assert again.shifts.values("assignment__employee").distinct().count() == 2


# ------------------------------------------------------------------- the manager's choice for one date


def day_url(shop, day=MON):
    return f"/api/locations/{shop['location'].pk}/staffing-days/{day}"


def test_the_main_set_chosen_for_a_date_stays_when_arranging_again(api, sets):
    evening_only(sets)
    assert shifts(arrange(sets)) == set(SPARE)

    api.login(sets["manager"])
    body = put(api, day_url(sets), {"cells": [], "day_set": 1}).json()
    assert body["day_sets"] == [{"date": str(MON), "staffing_set": 1}]
    version = arrange(sets)
    assert shifts(version) == set(MAIN)
    assert version.scores["holes"] == 1  # the hole of the main set is shown as usual
    assert version.scores["notes"] == [f"Zestaw zmian wybrany w ustawieniach lokalu: {MON:%d.%m}."]
    run = request_generation(_ctx(sets), [sets["period"]], different=True)[0]
    assert shifts(run_generation(run.pk, **FAST).versions.get()) == set(MAIN)  # "Ułóż inaczej" too

    # Saving other things of the day (a tab opened earlier sends no choice) keeps it; 0 takes it off.
    assert put(api, day_url(sets), {"cells": []}).json()["day_sets"] != []
    assert put(api, day_url(sets), {"cells": [], "day_set": 0}).json()["day_sets"] == []
    assert shifts(arrange(sets)) == set(SPARE)


def test_a_spare_set_chosen_for_a_date(api, sets):
    api.login(sets["manager"])
    middle = {**cell(sets, "Środek"), "count": 2}
    del middle["weekday"]
    # Other numbers for the date would be changes of the main set, so a spare set comes whole.
    assert put(api, day_url(sets), {"cells": [middle], "day_set": 2}).status_code == 200
    assert not StaffingException.objects.exists()
    version = arrange(sets)  # everybody can work, so arranging itself would take the main set
    assert shifts(version) == set(SPARE)
    assert version.scores["notes"] == [
        f"Zestaw zapasowy 1 zamiast głównego: {MON:%d.%m}.",
        f"Zestaw zmian wybrany w ustawieniach lokalu: {MON:%d.%m}.",
    ]

    assert put(api, day_url(sets), {"cells": [], "day_set": 3}).status_code == 400  # no such set on Mondays
    assert put(api, day_url(sets), {"cells": [], "day_set": 6}).status_code == 422
    assert DaySetChoice.objects.get().staffing_set == 2
    # The set is gone from the settings: the choice means nothing and arranging chooses again.
    SpareStaffingRule.objects.all().delete()
    assert shifts(arrange(sets)) == set(MAIN)


def test_the_choice_for_a_date_goes_before_a_pin_but_not_before_a_shift_that_started(sets, monkeypatch):
    evening_only(sets)
    version = arrange(sets)
    Assignment.objects.filter(shift__version=version).update(pinned=True)
    DaySetChoice.objects.create(location=sets["location"], date=MON, staffing_set=1)
    assert shifts(arrange(sets)) == set(MAIN)

    Assignment.objects.update(pinned=False)
    DaySetChoice.objects.all().delete()
    published = arrange(sets)
    editing.publish(published, sets["manager"])
    DaySetChoice.objects.create(location=sets["location"], date=MON, staffing_set=1)
    noon = datetime.combine(MON, time(11), tzinfo=UTC)  # 5:30-15:00 goes on
    queued = request_generation(_ctx(sets), [sets["period"]])[0]
    monkeypatch.setattr(timezone, "now", lambda: noon)
    run = run_generation(queued.pk, today=MON, **FAST)
    assert shifts(run.versions.get()) == set(SPARE)


def test_the_choice_for_a_date_of_another_company(api, sets, make_company):
    other = make_company("Inna")
    api.login(other["manager"])
    assert put(api, day_url(sets), {"cells": [], "day_set": 1}).status_code == 404
    assert not DaySetChoice.objects.exists()


# ------------------------------------------------------------------------------- going back to an older version


def test_the_database_removes_spare_sets_for_a_version_that_does_not_know_them(sets):
    """After the code alone is rolled back, deleting a shift, a position, a location or a company must not stop on
    these rows: Django of that version does not know them, so every key has to cascade in the database."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT confrelid::regclass::text, confdeltype::text FROM pg_constraint "
            "WHERE contype = 'f' AND conrelid = 'staffing_sparestaffingrule'::regclass"
        )
        keys = dict(cursor.fetchall())
        assert keys == dict.fromkeys(
            ["tenancy_company", "tenancy_location", "staffing_shifttype", "staffing_position"], "c"
        )
        cursor.execute(
            "SELECT confrelid::regclass::text, confdeltype::text FROM pg_constraint "
            "WHERE contype = 'f' AND conrelid = 'staffing_daysetchoice'::regclass"
        )
        assert dict(cursor.fetchall()) == dict.fromkeys(["tenancy_company", "tenancy_location"], "c")
        cursor.execute("DELETE FROM staffing_shifttype WHERE id = %s", [sets["kinds"]["Długa"].pk])
    assert SpareStaffingRule.objects.count() == 2


def test_a_position_hidden_by_an_older_version_leaves_no_spare_sets(api, sets):
    sets["position"].removed_at = f"{TODAY}T00:00Z"
    sets["position"].save()
    api.login(sets["manager"])
    assert api.get(f"/api/locations/{sets['location'].pk}/setup").json()["spare_staffing"] == []
    assert not build_problem([sets["period"]], today=TODAY).problem.day_sets
