# ruff: noqa: F811  (the `shop` fixture is imported from test_generation)
"""How many hours of work a location needs, also in a month without a schedule (docs/plan.md 89)."""

from datetime import time, timedelta

import pytest

from apps.accounts.models import User
from apps.assistant import tools
from apps.scheduling.generation import request_generation, run_generation
from apps.scheduling.models import Assignment, SchedulePeriod
from apps.scheduling.problem_builder import build_problem
from apps.staffing.models import (
    DaySetChoice,
    LocationClosure,
    Position,
    ShiftType,
    SpareStaffingRule,
    StaffingException,
    StaffingRule,
)
from apps.tenancy.models import Location, Membership, Role
from tests.conftest import next_phone
from tests.test_generation import FAST, MON, TODAY, _ctx, shop  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db
SUN = MON + timedelta(days=6)


def ask(api, location, first=MON, last=SUN):
    return api.get(f"/api/locations/{location.pk}/needed-hours?date_from={first}&date_to={last}")


def sums(rows) -> dict:
    return {row["name"]: (row["shifts"], row["hours"]) for row in rows}


@pytest.fixture
def busy(shop):
    """Also a night of flexible hours, a second position, a closed day and dates with other staffing."""
    location, seller, morning = shop["location"], shop["position"], shop["shift_type"]
    night = ShiftType.objects.create(location=location, name="Nocna", kind=ShiftType.Kind.FLEXIBLE)
    baker = Position.objects.create(location=location, name="Piekarz")
    for weekday in range(7):
        StaffingRule.objects.create(
            location=location, weekday=weekday, shift_type=night, position=baker, count=1,
            start_time=time(22), end_time=time(6),
        )  # fmt: skip
    LocationClosure.objects.create(location=location, date=MON + timedelta(days=5))
    more = {"location": location, "shift_type": morning, "position": seller}
    StaffingException.objects.create(**more, date=MON, count=4)
    StaffingException.objects.create(
        **more, date=MON + timedelta(days=1), count=1, start_time=time(7), end_time=time(12)
    )
    # Other number of people on a shift that keeps the weekday's own hours.
    StaffingException.objects.create(
        location=location, date=MON + timedelta(days=2), shift_type=night, position=baker, count=2
    )
    return {**shop, "night": night, "baker": baker}


def test_the_sum_is_the_one_the_generator_would_arrange(api, busy):
    api.login(busy["manager"])

    body = ask(api, busy["location"]).json()

    slots = build_problem([busy["period"]], today=TODAY).problem.slots
    assert body["shifts"] == len(slots)
    assert body["hours"] == sum((s.end - s.start).total_seconds() for s in slots) / 3600
    # Sellers: Monday 4 × 8, Tuesday 1 × 5, three days 2 × 8, Sunday 8. Bakers: six nights and one more, 8 each.
    assert sums(body["by_position"]) == {"Sprzedawca": (12, 93), "Piekarz": (7, 56)}
    assert sums(body["by_shift"])["Nocna"] == (7, 56)
    assert body["closed_days"] == [str(MON + timedelta(days=5))]
    assert body["other_staffing_days"] == [str(MON + timedelta(days=n)) for n in range(3)]
    assert body["schedules"] == [] and body["shifts_without_hours"] == []


def test_a_weekday_with_a_spare_set_counts_the_main_one_and_says_so(api, shop):
    """Arranging prefers the main set and may take the spare one (docs/plan.md 83). A set chosen for the date and a
    date with numbers of its own are settled, so nothing more can change there."""
    location, seller, morning = shop["location"], shop["position"], shop["shift_type"]
    long_day = ShiftType.objects.create(location=location, name="Długa", start_time=time(6), end_time=time(18))
    SpareStaffingRule.objects.create(
        location=location, weekday=0, staffing_set=2, shift_type=long_day, position=seller, count=1
    )
    SpareStaffingRule.objects.create(
        location=location, weekday=0, staffing_set=2, shift_type=morning, position=seller, count=0
    )
    api.login(shop["manager"])
    usual = ask(api, location).json()
    assert usual["days_with_spare_sets"] == 1 and "Długa" not in sums(usual["by_shift"])
    assert "Liczę główny zestaw zmian. Część dni ma też zestaw zapasowy" in tools.needed_summary(usual)

    DaySetChoice.objects.create(location=location, date=MON, staffing_set=2)
    chosen = ask(api, location).json()
    assert chosen["days_with_spare_sets"] == 0 and sums(chosen["by_shift"])["Długa"] == (1, 12)
    assert "zestaw" not in tools.needed_summary(chosen)
    # Monday: one long shift of 12 hours in place of two mornings of 8.
    assert (usual["hours"], chosen["hours"]) == (96, 92) and sums(chosen["by_shift"])["Ranna"] == (10, 80)

    DaySetChoice.objects.all().delete()
    StaffingException.objects.create(location=location, date=MON, shift_type=morning, position=seller, count=3)
    own = ask(api, location).json()
    assert own["days_with_spare_sets"] == 0 and "Długa" not in sums(own["by_shift"])
    assert own["other_staffing_days"] == [str(MON)]


def test_a_month_without_a_period_and_the_change_of_the_clocks(api, busy):
    """The last Sunday of March has 23 hours: the night into it is an hour shorter."""
    api.login(busy["manager"])
    year = MON.year + 1
    saturday = max(d for d in (MON.replace(year=year, month=3, day=n) for n in range(24, 31)) if d.weekday() == 5)

    body = ask(api, busy["location"], saturday, saturday).json()

    assert sums(body["by_shift"])["Nocna"] == (1, 7)
    assert not SchedulePeriod.objects.filter(start__lte=saturday, end__gte=saturday).exists()


def test_shifts_without_hours_are_named_instead_of_counted(api, busy):
    StaffingRule.objects.filter(shift_type=busy["night"]).update(start_time=None, end_time=None)
    api.login(busy["manager"])

    body = ask(api, busy["location"]).json()

    assert body["shifts_without_hours"] == ["Nocna"] and sums(body["by_shift"]).keys() == {busy["shift_type"].name}


def test_a_schedule_of_these_days_says_what_has_people(api, shop):
    version = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST).versions.get()
    Assignment.objects.filter(pk=Assignment.objects.filter(shift__version=version, shift__date=MON).first().pk).update(
        employee=None
    )
    api.login(shop["manager"])

    (schedule,) = ask(api, shop["location"], MON - timedelta(days=3), MON).json()["schedules"]

    # Only the days asked about.
    assert (schedule["start"], schedule["end"], schedule["published"]) == (str(MON), str(MON), False)
    assert (schedule["staffed_hours"], schedule["unstaffed_hours"], schedule["unstaffed_shifts"]) == (8, 8, 1)


def test_who_may_ask_and_about_which_days(api, shop, make_company):
    assert ask(api, shop["location"]).status_code == 401
    api.login(shop["worker"])
    assert ask(api, shop["location"]).status_code == 403
    elsewhere = User.objects.create_user(next_phone(), first_name="Teresa")
    member = Membership.objects.create(company=shop["company"], user=elsewhere, role=Role.MANAGER)
    member.locations.add(Location.objects.create(company=shop["company"], name="Drugi lokal"))
    api.login(elsewhere)
    assert ask(api, shop["location"]).status_code == 403
    api.login(make_company("Inna")["manager"])
    assert ask(api, shop["location"]).status_code == 404

    api.login(shop["manager"])
    assert ask(api, shop["location"], SUN, MON).status_code == 400
    assert ask(api, shop["location"], MON, MON + timedelta(days=366)).status_code == 400
    assert ask(api, shop["location"], MON, MON + timedelta(days=365)).status_code == 200


# ------------------------------------------------------------------------------------------------- the assistant


@pytest.fixture
def box(shop):
    return tools.manager_toolbox(shop["manager"], shop["company"].pk, shop["location"].pk)


QUESTION = "Ile w sumie godzin pracy będzie potrzebne w tym tygodniu?"


def read(box, first=MON, last=SUN):
    text, failed = box.run("needed_hours", {"date_from": str(first), "date_to": str(last)})
    assert not failed, text
    return text


def test_the_assistant_gives_the_sum_the_app_counted(box, shop):
    assert '"hours":96' in read(box).replace(" ", "")
    name = shop["position"].name

    def problem(text, question=QUESTION):
        return tools.check_answer(box, "needed_hours", text, question).problem

    assert problem(f"Potrzeba 96 godzin pracy, wszystkie na stanowisku {name}, zmiany po 8 godzin.") == ""
    assert "nie zgadza się" in problem("Potrzeba 108 godzin pracy.")
    assert problem("Potrzeba 96 godzin, przy 100 godzinach dyspozycji.", "Mam 100 godzin dyspozycji, starczy?") == ""


def test_a_sum_the_app_does_not_have_is_replaced_by_the_apps_own(box):
    read(box)

    shown = tools.verified_answer(box, "needed_hours", "Potrzeba 108 godzin pracy.", QUESTION)

    assert "96 godz., zmian: 12" in shown and "108" not in shown


def test_two_weeks_add_up(box):
    read(box)
    read(box, SUN + timedelta(days=1), SUN + timedelta(days=1))

    text = "W tym tygodniu 96 godzin, w następny poniedziałek 16 godzin, razem 112 godzin."

    assert tools.check_answer(box, "needed_hours", text, QUESTION).problem == ""


def test_hours_added_up_from_the_staffing_go_back_to_the_model(box):
    """31.12.2026: 1408 hours instead of 1760, added up from the week's staffing."""
    box.run("location_setup", {})

    check = tools.check_answer(box, "location_setup", "W lutym potrzeba 1408 godzin.", "Ile godzin potrzeba w lutym?")

    assert "needed_hours" in check.problem and check.final
