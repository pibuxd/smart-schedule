"""Hours that may move ("Ułóż z widełkami", docs/plan.md section 97)."""

from dataclasses import replace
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


def day_of(hours: int, *, hard: bool) -> RuleConfig:
    return RuleConfig("max_hours_per_day", LOC, 2, hard=hard, params={"max_hours": hours})


def test_a_moved_shift_keeps_a_no_exceptions_rule_about_hours_in_a_day():
    result = solve(one_hole(rules=[day_of(8, hard=True)]), time_limit_s=5, workers=2, flex=LIMITS)

    assert (result.holes, result.moved) == (1, {})


def test_an_ordinary_rule_about_hours_in_a_day_gives_way_to_an_empty_place():
    whole = one_hole(rules=[day_of(8, hard=False)])

    result = solve(whole, time_limit_s=5, workers=2, flex=LIMITS)

    assert (result.usual_holes, result.holes) == (1, 0)
    assert hours(result, "rano") == ("05:30", "15:00")
    report = validate(whole.with_hours(result.moved), result.schedule)
    [rule] = [r for r in report.rules if r.code == "max_hours_per_day"]
    assert [v.slots for v in rule.violations] == [("rano",)]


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


def rest_of(hours: int, *, hard: bool = False) -> RuleConfig:
    return RuleConfig("min_rest_between_shifts", LOC, 2, hard=hard, params={"hours": hours})


def test_a_short_rest_gives_way_to_an_empty_place_only_when_the_rule_is_an_ordinary_one():
    kept = solve(closing_before([rest_of(11, hard=True)]), time_limit_s=5, workers=2, flex=LIMITS)
    assert (kept.usual_holes, kept.holes, kept.moved) == (1, 1, {})

    broken = solve(closing_before([rest_of(11)]), time_limit_s=5, workers=2, flex=LIMITS)
    assert (broken.usual_holes, broken.holes) == (1, 0)
    assert hours(broken, "rano") == ("06:00", "12:00")


def test_moved_hours_break_no_rule_when_somebody_else_fills_the_place_without_it():
    """Ola closed the evening before, so a morning with her would be a short rest. Iga can until 12:30."""
    whole = closing_before([rest_of(11)])
    iga = [
        Availability("iga", DAY - timedelta(days=1), AvailabilityState.CANNOT),
        only("iga", end="12:30"),
    ]
    whole = replace(whole, employees=(*whole.employees, employee("iga")), availability=(*whole.availability, *iga))

    result = solve(whole, time_limit_s=5, workers=2, flex=LIMITS)

    assert (result.usual_holes, result.holes, result.schedule["rano"]) == (1, 0, "iga")
    assert hours(result, "rano") == ("06:00", "12:30")  # no further than that takes


def overlapping(marks, *kinds: tuple[str, str, str], rules=(), **kwargs):
    """Shifts of one day that are on together for a while (`kinds`: name, start, end), and a person for each."""
    slots = [slot(name, DAY, start, end) for name, start, end in kinds]
    people = [employee(f"o{i}") for i in range(len(kinds))]
    one_a_day = RuleConfig("one_shift_a_day", LOC, 1, hard=True)
    return problem(people, slots, availability=marks, rules=[one_a_day, *rules], **kwargs)


def test_shifts_with_an_overlap_move_together_and_keep_it():
    whole = overlapping(
        [only("o0", end="17:00"), only("o1", start="15:45")], ("rano", "07:00", "15:00"), ("wieczor", "14:00", "22:00")
    )

    result = solve(whole, time_limit_s=5, workers=2, flex=LIMITS)

    assert (result.usual_holes, result.holes) == (1, 0)
    assert hours(result, "rano") == ("07:00", "17:00")  # an hour together, as before
    assert hours(result, "wieczor") == ("16:00", "22:00")


def test_an_overlap_moves_back_when_the_first_person_has_to_leave():
    whole = overlapping(
        [only("o0", end="13:10"), only("o1", start="10:00")], ("rano", "07:00", "15:00"), ("wieczor", "14:00", "22:00")
    )

    result = solve(whole, time_limit_s=5, workers=2, flex=LIMITS)

    assert hours(result, "rano") == ("07:00", "13:00")
    assert hours(result, "wieczor") == ("12:00", "22:00")


def test_a_shift_that_only_bridges_two_others_stays_when_their_overlap_moves():
    marks = [only("o0", end="16:00"), only("o1", end="16:00"), only("o2", start="14:00")]
    kinds = [("rano", "06:00", "14:00"), ("srodek", "08:00", "16:00"), ("wieczor", "13:00", "21:00")]

    result = solve(overlapping(marks, *kinds), time_limit_s=5, workers=2, flex=LIMITS)

    assert result.holes == 0
    assert set(result.moved) == {"rano", "wieczor"}
    assert (hours(result, "rano"), hours(result, "wieczor")) == (("06:00", "15:00"), ("14:00", "21:00"))


def test_shifts_that_are_mostly_on_together_hand_nothing_over():
    marks = [only("o0", end="18:30"), only("o1", start="13:00")]

    result = solve(
        overlapping(marks, ("pierwsza", "10:00", "18:00"), ("druga", "12:00", "20:00")),
        time_limit_s=5,
        workers=2,
        flex=LIMITS,
    )

    assert (result.holes, result.moved) == (1, {})


def test_positions_with_and_without_an_overlap_move_by_the_same_time_together():
    people = [
        employee("ola"),
        employee("ewa"),
        employee("iga", positions=(BAKER,)),
        employee("jan", positions=(BAKER,)),
    ]
    marks = [only("ola", start="15:00"), only("ewa", end="16:30")]
    slots = [
        slot("rano", DAY, "06:00", "14:00"),
        slot("wieczor", DAY, "14:00", "22:00"),
        slot("rano-piekarz", DAY, "06:00", "14:00", position=BAKER),
        slot("wieczor-piekarz", DAY, "13:30", "22:00", position=BAKER),
    ]
    whole = problem(people, slots, availability=marks, rules=[RuleConfig("one_shift_a_day", LOC, 1, hard=True)])

    result = solve(whole, time_limit_s=5, workers=2, flex=Flex(150, 240, 600, together=True))

    assert result.holes == 0
    assert hours(result, "wieczor") == ("15:00", "22:00")
    assert hours(result, "rano-piekarz") == ("06:00", "15:00")
    assert hours(result, "wieczor-piekarz") == ("14:30", "22:00")


def test_no_shift_starts_before_the_location_opens():
    """Four hours with an overlap of two: moving it back by two and a half would start the second one too early."""
    marks = [only("o0", end="08:30"), only("o1", start="05:00")]
    whole = overlapping(marks, ("pierwsza", "07:00", "11:00"), ("druga", "09:00", "15:00"))

    result = solve(whole, time_limit_s=5, workers=2, flex=Flex(minutes=150, shortest=60, longest=600))

    assert (result.holes, result.moved) == (1, {})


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
