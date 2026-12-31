"""Several equivalent sets of shifts for one day (docs/plan.md section 81): one whole set is chosen, the preferred
one unless another leaves fewer places empty."""

from dataclasses import replace
from datetime import date, time, timedelta

import pytest

from engine.problem import Availability, AvailabilityState, ProblemError, Request, RequestType, RuleConfig
from engine.solver import SolveStatus, changed_shifts, solve
from engine.validator import validate
from tests.engine.factory import LOC, SALES, employee, problem, slot

MONDAY = date(2026, 11, 2)
MAIN = [("5:30", "12:30"), ("8:00", "16:00"), ("12:30", "20:00")]
SPARE = [("5:30", "15:00"), ("8:00", "16:00"), ("15:00", "20:00")]


def places(day=MONDAY, *sets):
    """The slots of `sets` (lists of hours) for one day, set 1 first; the same hours in two sets have one key."""
    result = []
    for number, hours in enumerate(sets, start=1):
        for start, end in hours:
            made = slot(f"{day}/{start}-{end}", day, start, end, closing=end == "20:00")
            place = made if number == 1 else replace(made, id=f"{made.id}#{number}", place_key=made.id)
            result.append(replace(place, staffing_set=number))
    return result


def works(who, start, end, day=MONDAY):
    """Only these hours; "nie mogę" the rest of the day."""
    hours = {"from_time": time.fromisoformat(start), "to_time": time.fromisoformat(end)}
    return Availability(who, day, AvailabilityState.NEUTRAL, **hours)


def run(prob, **kwargs):
    result = solve(prob, time_limit_s=10, workers=4, **kwargs)
    assert result.status == SolveStatus.OPTIMAL
    chosen = prob.with_sets(result.sets)
    assert set(result.schedule) == {s.id for s in chosen.slots}  # one whole set, nothing of the other
    assert validate(chosen, result.schedule).ok
    return result


PEOPLE = [employee("ala"), employee("ola"), employee("ela")]


def test_the_preferred_set_when_it_can_be_filled():
    result = run(problem(PEOPLE, places(MONDAY, MAIN, SPARE)))
    assert result.sets == {(LOC, MONDAY): 1}
    assert result.holes == 0


def test_another_set_when_availability_leaves_a_hole_in_the_preferred_one():
    # Ola comes only at 15:00, so nobody could take 12:30-20:00.
    marks = [works("ala", "05:00", "16:00"), works("ela", "05:00", "16:00"), works("ola", "15:00", "21:00")]
    result = run(problem(PEOPLE, places(MONDAY, MAIN, SPARE), availability=marks))
    assert result.sets == {(LOC, MONDAY): 2}
    assert result.holes == 0
    assert result.schedule[f"{MONDAY}/15:00-20:00"] == "ola"


def test_the_preferred_set_when_the_other_has_as_many_holes():
    rule = RuleConfig("one_shift_a_day", LOC, 1, hard=True)
    marks = [Availability("ola", MONDAY, AvailabilityState.CANNOT)]
    result = run(problem(PEOPLE, places(MONDAY, MAIN, SPARE), availability=marks, rules=[rule]))
    assert (result.sets, result.holes) == ({(LOC, MONDAY): 1}, 1)


def test_another_set_rather_than_two_shifts_in_a_day():
    # Ala could take 5:30-12:30 and 12:30-20:00 one after another, so the main set would have no hole.
    slots = places(MONDAY, [("5:30", "12:30"), ("12:30", "20:00")], [("8:00", "16:00")])
    people = [employee("ala")]
    rule = RuleConfig("one_shift_a_day", LOC, 1)
    assert run(problem(people, slots, rules=[rule])).sets == {(LOC, MONDAY): 2}
    assert run(problem(people, slots)).sets == {(LOC, MONDAY): 1}  # the manager switched the rule off


def test_each_day_chooses_on_its_own():
    tuesday = MONDAY + timedelta(days=1)
    marks = [works("ala", "05:00", "16:00"), works("ela", "05:00", "16:00"), works("ola", "15:00", "21:00")]
    slots = [*places(MONDAY, MAIN, SPARE), *places(tuesday, MAIN, SPARE)]
    result = run(problem(PEOPLE, slots, availability=marks))
    assert result.sets == {(LOC, MONDAY): 2, (LOC, tuesday): 1}


def test_a_wish_does_not_change_the_set():
    wish = Request("r", "ala", RequestType.SHIFT_LENGTH, min_shift_hours=9)
    result = run(problem([employee("ala")], places(MONDAY, [("5:30", "12:30")], [("5:30", "15:00")]), requests=[wish]))
    assert result.sets == {(LOC, MONDAY): 1}


def test_a_rule_without_exceptions_can_change_the_set():
    # Nobody may work more than 8 hours a day, so the 9.5 h shift would stay empty.
    rule = RuleConfig("max_hours_per_day", LOC, 1, hard=True, params={"max_hours": 8})
    slots = places(MONDAY, [("5:30", "15:00")], [("5:30", "12:30")])
    assert run(problem(PEOPLE, slots, rules=[rule])).sets == {(LOC, MONDAY): 2}


def test_someone_responsible_at_closing_only_for_the_set_in_use():
    # Set 2 closes at 20:00 and nobody could close it as the hard rule asks; set 1 has no closing shift at all.
    rule = RuleConfig("min_position_on_closing", LOC, 1, hard=True, params={"position": "baker", "count": 1})
    slots = places(MONDAY, [("8:00", "16:00")], [("12:30", "20:00")])
    assert run(problem(PEOPLE, slots, rules=[rule])).sets == {(LOC, MONDAY): 1}


def test_the_published_set_stays_when_it_is_named_as_preferred():
    slots = places(MONDAY, MAIN, SPARE)
    published = {f"{MONDAY}/5:30-15:00": "ala", f"{MONDAY}/8:00-16:00": "ela", f"{MONDAY}/15:00-20:00": "ola"}
    prob = problem(PEOPLE, slots, published=published, preferred_sets={(LOC, MONDAY): 2})
    result = run(prob)
    assert result.sets == {(LOC, MONDAY): 2}
    assert dict(result.schedule) == published


def test_arranging_differently_compares_people_whatever_the_set():
    prob = problem(PEOPLE, places(MONDAY, MAIN, SPARE))
    before = run(prob).schedule
    after = run(prob, diversity_from=[before], min_difference=1.0)
    assert changed_shifts(prob.with_sets(after.sets), before, after.schedule) == (3, 3)


def test_experienced_people_are_counted_in_each_set():
    main, spare = places(MONDAY, [("8:00", "16:00")], [("8:00", "16:00")])
    prob = problem([employee("ala")], [replace(main, needs_experienced=True), spare])
    assert run(prob).sets == {(LOC, MONDAY): 2}  # nobody experienced: the main set would stay empty


def test_a_decided_shift_cannot_be_in_a_choice():
    slots = places(MONDAY, MAIN, SPARE)
    with pytest.raises(ProblemError):
        problem(PEOPLE, slots, pinned={slots[0].id: "ala"})
    with pytest.raises(ProblemError):
        problem(PEOPLE, slots, preferred_sets={(LOC, MONDAY): 5})
    assert slots[0].position == SALES
