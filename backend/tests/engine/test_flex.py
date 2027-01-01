"""Hours that may move ("Ułóż z widełkami", docs/plan.md section 97)."""

from datetime import date, time, timedelta

from engine.flex import Flex
from engine.problem import Availability, AvailabilityState, RuleConfig
from engine.solver import solve
from engine.validator import validate
from tests.engine.factory import BAKER, LOC, SALES, employee, problem, slot

DAY = date(2026, 11, 3)
LIMITS = Flex(minutes=150, shortest=240, longest=600)


def only(person: str, day: date = DAY, *, start: str | None = None, end: str | None = None) -> Availability:
    hours = [time(*map(int, value.split(":"))) if value else None for value in (start, end)]
    return Availability(person, day, AvailabilityState.NEUTRAL, from_time=hours[0], to_time=hours[1])


def bakery(day: date = DAY, position: str = SALES, mark: str = "") -> list:
    return [
        slot(f"rano{mark}", day, "05:30", "12:30", position=position),
        slot(f"srodek{mark}", day, "08:00", "16:00", position=position),
        slot(f"wieczor{mark}", day, "12:30", "20:00", position=position, closing=True),
    ]


def hours(result, key: str) -> tuple[str, str]:
    start, end = result.moved[key]
    return f"{start:%H:%M}", f"{end:%H:%M}"


def one_hole(**kwargs):
    """Ola can only from 15:00, so nobody takes the evening shift from 12:30."""
    people = [employee("ola"), employee("ewa"), employee("jan")]
    marks = [only("ola", start="15:00"), only("ewa", end="16:00"), only("jan", end="16:00")]
    rules = [RuleConfig("one_shift_a_day", LOC, 1, hard=True), *kwargs.pop("rules", [])]
    return problem(people, bakery(), availability=marks, rules=rules, **kwargs)


def test_the_usual_hours_stay_without_the_limits():
    result = solve(one_hole(), time_limit_s=5, workers=2)

    assert (result.holes, result.moved, result.usual_holes) == (1, {}, None)


def test_a_handover_moves_to_the_hour_somebody_can_come():
    whole = one_hole()

    result = solve(whole, time_limit_s=5, workers=2, flex=LIMITS)

    assert (result.usual_holes, result.holes) == (1, 0)
    assert hours(result, "rano") == ("05:30", "15:00")
    assert hours(result, "wieczor") == ("15:00", "20:00")
    assert set(result.moved) == {"rano", "wieczor"}  # the shift in the middle of the day stays
    assert result.schedule["wieczor"] == "ola"
    assert validate(whole.with_hours(result.moved), result.schedule).ok
    assert not validate(whole, result.schedule).ok  # with the usual hours Ola could not take it


def test_nothing_moves_when_no_place_is_empty():
    people = [employee("ola"), employee("ewa"), employee("jan")]
    whole = problem(people, bakery(), rules=[RuleConfig("one_shift_a_day", LOC, 1, hard=True)])

    result = solve(whole, time_limit_s=5, workers=2, flex=LIMITS)

    assert (result.usual_holes, result.holes, result.moved) == (0, 0, {})


def test_a_moved_shift_is_never_longer_than_the_limits_allow():
    short = Flex(minutes=150, shortest=240, longest=480)  # 5:30-15:00 would be nine and a half hours

    result = solve(one_hole(), time_limit_s=5, workers=2, flex=short)

    assert (result.holes, result.moved) == (1, {})


def test_a_moved_shift_keeps_the_rule_about_hours_in_a_day():
    whole = one_hole(rules=[RuleConfig("max_hours_per_day", LOC, 2, params={"max_hours": 8})])

    result = solve(whole, time_limit_s=5, workers=2, flex=LIMITS)

    assert (result.holes, result.moved) == (1, {})


def test_a_shift_in_the_middle_of_the_day_moves_whole():
    people = [employee("ola"), employee("ewa"), employee("jan")]
    marks = [only("ola", start="09:00", end="17:30"), only("ewa", end="13:00"), only("jan", start="12:00")]
    whole = problem(people, bakery(), availability=marks, rules=[RuleConfig("one_shift_a_day", LOC, 1, hard=True)])

    result = solve(whole, time_limit_s=5, workers=2, flex=LIMITS)

    assert (result.usual_holes, result.holes) == (1, 0)
    assert {key: hours(result, key) for key in result.moved} == {"srodek": ("09:00", "17:00")}


def closing_before(rules: list) -> tuple:
    """Ola closes on Monday at 22:00. On Tuesday she can until 12:00, so only a morning shift that ends an hour
    earlier has somebody; she would then rest eight hours."""
    monday = DAY - timedelta(days=1)
    slots = [
        slot("zamkniecie", monday, "14:00", "22:00", closing=True),
        slot("rano", DAY, "06:00", "13:00"),
        slot("popoludnie", DAY, "13:00", "20:00", closing=True),
    ]
    marks = [
        Availability("ewa", monday, AvailabilityState.CANNOT),
        only("ola", end="12:00"),
        only("ewa", start="11:00"),
    ]
    rules = [RuleConfig("one_shift_a_day", LOC, 1, hard=True), *rules]
    return problem([employee("ola"), employee("ewa")], slots, availability=marks, rules=rules)


def test_moved_hours_fill_a_place_when_no_rule_is_broken_by_it():
    result = solve(closing_before([]), time_limit_s=5, workers=2, flex=LIMITS)

    assert (result.usual_holes, result.holes) == (1, 0)
    assert hours(result, "rano") == ("06:00", "12:00")


def test_moved_hours_never_break_a_rule_about_rest_more_than_the_usual_ones():
    rest = RuleConfig("min_rest_between_shifts", LOC, 2, params={"hours": 11})  # an ordinary rule, not "no exceptions"

    result = solve(closing_before([rest]), time_limit_s=5, workers=2, flex=LIMITS)

    assert (result.usual_holes, result.holes, result.moved) == (1, 1, {})


def test_a_pinned_shift_keeps_its_hours():
    whole = one_hole(pinned={"rano": "ewa"})

    result = solve(whole, time_limit_s=5, workers=2, flex=LIMITS)

    assert (result.holes, result.moved) == (1, {})


def two_positions(together: bool):
    people = [employee("ola"), employee("ewa"), employee("jan")]
    people += [employee(name, positions=(BAKER,)) for name in ("iga", "adam", "piotr")]
    marks = [only("ola", start="15:00"), only("ewa", end="16:00"), only("jan", end="16:00")]
    slots = [*bakery(), *bakery(position=BAKER, mark="-piekarz")]
    whole = problem(people, slots, availability=marks, rules=[RuleConfig("one_shift_a_day", LOC, 1, hard=True)])
    return solve(whole, time_limit_s=5, workers=2, flex=Flex(150, 240, 600, together=together))


def test_each_position_moves_by_itself():
    result = two_positions(together=False)

    assert result.holes == 0
    assert set(result.moved) == {"rano", "wieczor"}


def test_positions_move_together_when_asked():
    result = two_positions(together=True)

    assert result.holes == 0
    assert set(result.moved) == {"rano", "wieczor", "rano-piekarz", "wieczor-piekarz"}
    assert hours(result, "wieczor-piekarz") == ("15:00", "20:00")
