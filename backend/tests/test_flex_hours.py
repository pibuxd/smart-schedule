# ruff: noqa: F811  (the `shop` fixture is imported)
""" "Ułóż z widełkami" (docs/plan.md section 97): asking for it, what is saved and what arranging again does with it."""

from datetime import time
from zoneinfo import ZoneInfo

import pytest

from apps.availability.models import AvailabilityDay
from apps.rules.models import RuleSetting
from apps.scheduling import editing
from apps.scheduling.generation import request_generation, run_generation
from apps.scheduling.models import Assignment
from apps.staffing.models import ShiftType, StaffingRule
from tests.test_generation import FAST, MON, _ctx, shop  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

HOURS = {"Rano": (time(5, 30), time(12, 30)), "Środek": (time(8), time(16)), "Popołudnie": (time(12, 30), time(20))}
LIMITS = {"minutes": 150, "shortest": 240, "longest": 600, "together": False}


@pytest.fixture
def bakery(shop):
    """Mondays: 5:30-12:30 + 8-16 + 12:30-20, one seller each. One of the three people comes only at 15:00."""
    location, seller = shop["location"], shop["position"]
    StaffingRule.objects.all().delete()
    for name, (start, end) in HOURS.items():
        kind = ShiftType.objects.create(location=location, name=name, start_time=start, end_time=end)
        StaffingRule.objects.create(location=location, weekday=0, shift_type=kind, position=seller, count=1)
    ola, ewa, jan = shop["people"]
    for person, start, end in ((ola, 15, 21), (ewa, 5, 16), (jan, 5, 16)):
        AvailabilityDay.objects.create(
            employee=person, date=MON, state="neutral", from_time=time(start), to_time=time(end)
        )
    return shop


def arrange(shop, flex=None):
    run = request_generation(_ctx(shop), [shop["period"]], flex=flex)[0]
    run = run_generation(run.pk, **FAST)
    assert run.status == "succeeded", run.error
    return run.versions.get()


def hours(version):
    zone = ZoneInfo(version.period.location.timezone)
    rows = version.shifts.select_related("shift_type").order_by("start_at", "end_at")
    return {
        s.shift_type.name: (f"{s.start_at.astimezone(zone):%H:%M}", f"{s.end_at.astimezone(zone):%H:%M}", s.own_hours)
        for s in rows
    }


MOVED = {"Rano": ("05:30", "15:00", True), "Środek": ("08:00", "16:00", False), "Popołudnie": ("15:00", "20:00", True)}
USUAL = {
    "Rano": ("05:30", "12:30", False),
    "Środek": ("08:00", "16:00", False),
    "Popołudnie": ("12:30", "20:00", False),
}


def test_the_usual_arranging_never_moves_hours(api, bakery):
    version = arrange(bakery)

    assert (version.scores["holes"], hours(version)) == (1, USUAL)
    assert "moved" not in version.scores
    api.login(bakery["manager"])
    assert api.get(f"/api/versions/{version.id}").json()["with_flex"] is False


def test_hours_move_where_a_place_would_stay_empty(api, bakery):
    version = arrange(bakery, LIMITS)

    assert (version.scores["holes"], hours(version)) == (0, MOVED)
    assert len(version.scores["moved"]) == 2
    assert version.scores["notes"] == [
        "Ułożony z widełkami: zmian bez obsady jest 0, a przy zwykłych godzinach 1.",
        f"Inne godziny {MON:%d.%m}: Rano (Sprzedawca) 5:30–15:00 zamiast 5:30–12:30; Popołudnie (Sprzedawca) "
        "15:00–20:00 zamiast 12:30–20:00, bo osoba z tej zmiany może tego dnia tylko 15:00–21:00.",
    ]
    assert version.from_run.flex == LIMITS
    # The screen tells them from hours written by hand.
    api.login(bakery["manager"])
    shown = api.get(f"/api/versions/{version.id}").json()
    assert shown["with_flex"] is True
    assert api.get(f"/api/generation-runs/{version.from_run_id}").json()["versions"][0]["scores"]["holes"] == 0
    rows = shown["shifts"]
    assert {r["shift_type_name"]: (r["own_hours"], r["moved_hours"]) for r in rows} == {
        "Rano": (True, True),
        "Środek": (False, False),
        "Popołudnie": (True, True),
    }


def test_arranging_again_brings_the_usual_hours_back(bakery):
    arrange(bakery, LIMITS)

    version = arrange(bakery)

    assert (version.scores["holes"], hours(version)) == (1, USUAL)


def test_a_pinned_place_keeps_its_moved_hours(bakery):
    first = arrange(bakery, LIMITS)
    Assignment.objects.filter(shift__version=first, shift__shift_type__name="Popołudnie").update(pinned=True)

    version = arrange(bakery)

    assert hours(version)["Popołudnie"] == ("15:00", "20:00", True)
    assert hours(version)["Rano"] == ("05:30", "12:30", False)


def test_hours_changed_by_hand_are_the_managers_own(bakery):
    version = arrange(bakery, LIMITS)
    evening = version.shifts.get(shift_type__name="Popołudnie")

    editing.change_hours(version, evening.pk, time(16), time(20), bakery["manager"], force=True)

    version.refresh_from_db()
    assert version.scores["moved"] == [version.shifts.get(shift_type__name="Rano").slot_key]
    assert "notes" in version.scores  # rewriting the scores keeps both


def test_hours_changed_in_the_published_schedule_are_the_managers_own_too(api, bakery):
    """Also in the draft opened before: unpinning the place later must not bring the usual hours back."""
    version = arrange(bakery, LIMITS)
    editing.publish(version, bakery["manager"], notify=False)
    draft = editing.start_draft(version, bakery["manager"])
    evening = version.shifts.get(shift_type__name="Popołudnie")
    api.login(bakery["manager"])

    saved = api.post(
        f"/api/assignments/{evening.assignment.pk}/hours",
        {"employee_id": str(evening.assignment.employee_id), "start_time": "16:00", "end_time": "20:00"},
    )

    assert saved.status_code == 200, saved.json()
    for one in (version, draft):
        one.refresh_from_db()
        assert one.scores["moved"] == [one.shifts.get(shift_type__name="Rano").slot_key]
    rows = {r["shift_type_name"]: r for r in api.get(f"/api/versions/{version.id}").json()["shifts"]}
    assert (rows["Popołudnie"]["own_hours"], rows["Popołudnie"]["moved_hours"]) == (True, False)
    Assignment.objects.filter(shift__version=draft).update(pinned=False)
    assert hours(arrange(bakery))["Popołudnie"] == ("16:00", "20:00", True)


def test_nothing_moves_when_the_usual_hours_are_enough(bakery):
    AvailabilityDay.objects.all().delete()

    version = arrange(bakery, LIMITS)

    assert (version.scores["holes"], hours(version)) == (0, USUAL)
    assert version.scores["notes"] == ["Widełki nie były potrzebne: zwykłe godziny obsadzają wszystkie zmiany."]


def test_limits_that_do_not_help_say_so(bakery):
    version = arrange(bakery, {**LIMITS, "minutes": 60})

    assert (version.scores["holes"], hours(version)) == (1, USUAL)
    assert version.scores["notes"] == [
        "Widełki nie pomogły: w tych granicach nie znalazło się przesunięcie godzin, które obsadzi brakujące zmiany."
    ]


def eight_hours_a_day(bakery, **more):
    RuleSetting.objects.create(
        location=bakery["location"], rule_code="max_hours_per_day", position=1, params={"max_hours": 8}, **more
    )


def test_a_no_exceptions_rule_about_hours_in_a_day_wins_over_the_longest_shift(bakery):
    """5:30-15:00 is 9.5 hours: with the rule at 8 the hours do not move, and the note says why."""
    eight_hours_a_day(bakery, is_hard=True)

    version = arrange(bakery, LIMITS)

    assert (version.scores["holes"], hours(version)) == (1, USUAL)
    assert version.scores["notes"][-1] == (
        "Widełki: zmiana po przesunięciu może mieć najwyżej 8 godz., bo tyle pozwala zasada "
        "„Godziny pracy w ciągu dnia”, a jest „bez wyjątków”."
    )


def test_what_the_moved_hours_break_is_listed_under_the_schedule(api, bakery):
    """An ordinary rule gives way to an empty place, and the manager reads who and when it is about (1.01.2027)."""
    eight_hours_a_day(bakery)

    version = arrange(bakery, LIMITS)

    assert (version.scores["holes"], hours(version)) == (0, MOVED)
    assert not any("h w ciągu dnia" in note for note in version.scores["notes"])  # a note carries no names
    morning = version.shifts.get(shift_type__name="Rano").assignment.employee.membership.user.shown_name
    api.login(bakery["manager"])
    address = f"/api/versions/{version.id}"
    assert api.get(address).json()["flex_broken"] == [
        f"{morning} pracuje {MON:%d.%m} 9 h 30 min; najwyżej 8 h w ciągu dnia."
    ]
    # Worked out from the schedule as it is: without the person there is nothing broken.
    Assignment.objects.filter(shift__version=version, shift__shift_type__name="Rano").update(employee=None)
    assert api.get(address).json()["flex_broken"] == []


def test_what_the_other_shifts_break_is_listed_apart(api, bakery):
    """Filling a place may cost somebody else a rule, so a schedule with moved hours names those too."""
    eight_hours_a_day(bakery)
    ShiftType.objects.filter(name="Środek").update(end_time=time(17))
    AvailabilityDay.objects.filter(to_time=time(16)).update(to_time=time(17))

    version = arrange(bakery, LIMITS)

    api.login(bakery["manager"])
    shown = api.get(f"/api/versions/{version.id}").json()
    [moved], [other] = shown["flex_broken"], shown["flex_broken_elsewhere"]
    assert "9 h 30 min" in moved and " 9 h;" in other


def test_a_schedule_without_moved_hours_has_no_such_list(api, bakery):
    eight_hours_a_day(bakery)
    ShiftType.objects.filter(name="Środek").update(end_time=time(17))
    AvailabilityDay.objects.all().delete()

    version = arrange(bakery, LIMITS)

    api.login(bakery["manager"])
    shown = api.get(f"/api/versions/{version.id}").json()
    assert shown["with_flex"] is True and "moved" not in version.scores
    assert (shown["flex_broken"], shown["flex_broken_elsewhere"]) == ([], [])


def test_asking_for_it(api, bakery):
    api.login(bakery["manager"])
    body = {"period_ids": [str(bakery["period"].id)], "flex": LIMITS}

    assert api.post("/api/periods/generate", {**body, "different": True}).status_code == 400
    assert api.post("/api/periods/generate", {**body, "flex": {**LIMITS, "shortest": 660}}).status_code == 400
    assert api.post("/api/periods/generate", {**body, "flex": {**LIMITS, "minutes": 45}}).status_code == 422
    response = api.post("/api/periods/generate", body)

    assert response.status_code == 202
    assert response.json()[0]["flex"] is True
