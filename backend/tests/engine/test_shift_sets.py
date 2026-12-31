"""Several equivalent sets of shifts for one day (docs/plan.md section 83): one whole set is chosen, the preferred
one unless another leaves fewer places empty."""

from dataclasses import replace
from datetime import date, time, timedelta

import pytest

from engine import solver
from engine.problem import (
    BEGINNER,
    EXPERIENCED,
    Availability,
    AvailabilityState,
    ProblemError,
    Request,
    RequestType,
    RuleConfig,
    WeightProfile,
)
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
    assert changed_shifts(prob, before, after.schedule, after.sets) == (3, 3)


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


# ------------------------------------------------------------------------------------------------ rest

TUESDAY = MONDAY + timedelta(days=1)


def test_another_set_rather_than_too_short_rest():
    # Ala closes at 22:00; the main set wants her at 6:00 (8 hours later), the spare one at 9:00 (11 hours later).
    slots = [slot("late", MONDAY, "14:00", "22:00"), *places(TUESDAY, [("6:00", "14:00")], [("9:00", "17:00")])]
    rest = RuleConfig("min_rest_between_shifts", LOC, 1, params={"hours": 11})
    ala, ola = employee("ala"), employee("ola")

    result = run(problem([ala], slots, rules=[rest]))
    assert (result.sets, result.holes) == ({(LOC, TUESDAY): 2}, 0)
    assert run(problem([ala], slots)).sets == {(LOC, TUESDAY): 1}  # the manager switched the rule off
    # Somebody else can open, so the main set keeps the rule too.
    result = run(problem([ala, ola], slots, rules=[rest]))
    assert result.sets == {(LOC, TUESDAY): 1}
    assert result.schedule["late"] != result.schedule[f"{TUESDAY}/6:00-14:00"]


def test_rest_is_kept_with_the_main_set_whatever_other_rules_and_wishes_say():
    # Ala wants both shifts and Ola none, and here wishes weigh more than one breach of the rule about rest.
    slots = [slot("late", MONDAY, "14:00", "22:00"), *places(TUESDAY, [("6:00", "14:00")], [("9:00", "17:00")])]
    rest = RuleConfig("min_rest_between_shifts", LOC, 1, params={"hours": 11})
    wishes = [
        Request("a", "ala", RequestType.WANT_WORK, dates=frozenset({MONDAY, TUESDAY})),
        Request("o", "ola", RequestType.DAYS_OFF, dates=frozenset({MONDAY, TUESDAY})),
    ]
    weights = WeightProfile(manager_share=0.1)
    prob = problem([employee("ala"), employee("ola")], slots, rules=[rest], requests=wishes, weights=weights)
    assert set(run(prob.with_sets({})).schedule.values()) == {"ala"}  # without spare sets the rule works as before
    result = run(prob)
    assert result.sets == {(LOC, TUESDAY): 1}
    assert result.schedule["late"] != result.schedule[f"{TUESDAY}/6:00-14:00"]


def test_another_set_for_the_weekly_rest():
    # Free from Saturday 20:00 to the end of Sunday is 28 hours; from 12:00 it is 36.
    saturday = MONDAY + timedelta(days=5)
    week = [slot(f"d{n}", MONDAY + timedelta(days=n), "12:00", "20:00") for n in range(5)]
    slots = [*week, *places(saturday, [("12:00", "20:00")], [("8:00", "12:00")])]
    rest = RuleConfig("min_weekly_rest", LOC, 1, params={"rest_hours": 35})
    result = run(problem([employee("ala")], slots, rules=[rest], end=saturday + timedelta(days=1)))
    assert (result.sets, result.holes) == ({(LOC, saturday): 2}, 0)


# ------------------------------------------------------------------- never worse than the main set alone


def venue(people, days, seats, sets):
    """A made-up venue with `sets` equivalent sets of three shifts a day, `seats` places on each."""
    hours = [
        MAIN,
        SPARE,
        [("6:00", "14:00"), ("9:00", "17:00"), ("14:00", "20:00")],
        [("5:30", "13:30"), ("10:00", "18:00"), ("13:30", "20:00")],
        [("5:00", "11:00"), ("11:00", "17:00"), ("14:00", "20:00")],
    ][:sets]
    slots = []
    for n in range(days):
        for s in places(MONDAY + timedelta(days=n), *hours):
            for seat in range(seats):
                key = f"{s.key}/{seat}"
                other = s.staffing_set > 1
                slots.append(
                    replace(
                        s,
                        id=f"{key}#{s.staffing_set}" if other else key,
                        place_key=key if other else "",
                        staffing_set=s.staffing_set if sets > 1 else 0,
                    )
                )
    staff = [employee(f"p{n:02}", experience=EXPERIENCED if n % 3 else BEGINNER) for n in range(people)]
    away = [
        Availability(person.id, MONDAY + timedelta(days=day), AvailabilityState.CANNOT)
        for n, person in enumerate(staff)
        for day in range(days)
        if (n * 7 + day * 3) % 10 < 3
    ]
    rules = [
        RuleConfig("experience_mix", LOC, 1),
        RuleConfig("one_shift_a_day", LOC, 2),
        RuleConfig("min_rest_between_shifts", LOC, 3, params={"hours": 11}),
        RuleConfig("max_consecutive_days", LOC, 4, params={"days": 5}),
        RuleConfig("fair_closings", LOC, 5),
    ]
    return problem(staff, slots, availability=away, rules=rules)


def test_sets_not_in_use_do_not_change_what_the_rules_weigh():
    """A beginner alone on a shift costs as much as without the spare sets (they used to make it cheaper)."""
    people = [employee("ala", experience=BEGINNER), employee("ola"), employee("ela")]
    rules = [RuleConfig("experience_mix", LOC, 2), RuleConfig("preferred_shift_type_for_position", LOC, 1)]
    rules[1] = replace(rules[1], params={"position": SALES, "shift_type": "8:00-16:00"})
    alone = run(problem(people, [replace(s, staffing_set=0) for s in places(MONDAY, MAIN)], rules=rules))
    others = [[(f"{h}:15", f"{h + 7}:15") for h in hours] for hours in ((5, 7, 12), (6, 8, 11), (4, 9, 13))]
    with_spare = run(problem(people, places(MONDAY, MAIN, *others), rules=rules))
    assert with_spare.sets == {(LOC, MONDAY): 1}
    assert with_spare.objective == pytest.approx(alone.objective)


def test_the_weight_of_a_rule_when_a_spare_set_is_used_is_that_of_its_shifts():
    prob = venue(8, 2, 2, 3)
    chosen = {day: 2 for day in prob.day_sets}
    whole, single = solver._Builder(prob, usual_sets=chosen), solver._Builder(prob.with_sets(chosen))
    assert whole.rule_points == pytest.approx(single.rule_points)
    costs = [{c for c, e in b.penalty if "green" in str(e)} for b in (whole, single)]
    assert costs[0] == costs[1] != set()


def test_spare_sets_in_a_large_venue_leave_no_more_holes_than_the_main_set():
    prob = venue(45, 28, 4, 5)
    result = solve(prob, time_limit_s=10, workers=4)
    assert (result.holes, set(result.sets.values())) == (0, {1})
    assert validate(prob.with_sets(result.sets), result.schedule).ok


def test_without_time_for_the_other_sets_the_main_one_stays(monkeypatch):
    marks = [works("ala", "05:00", "16:00"), works("ela", "05:00", "16:00"), works("ola", "15:00", "21:00")]
    prob = problem(PEOPLE, places(MONDAY, MAIN, SPARE), availability=marks)
    monkeypatch.setattr(solver, "_choose_sets", lambda *args: (None, False))
    result = solve(prob, time_limit_s=5, workers=4)
    assert (result.status, result.sets, result.holes) == (SolveStatus.FEASIBLE, {(LOC, MONDAY): 1}, 1)


def test_looks_further_in_all_sets_when_the_fewest_holes_are_not_proved(monkeypatch):
    marks = [works("ala", "05:00", "16:00"), works("ela", "05:00", "16:00"), works("ola", "15:00", "21:00")]
    prob = problem(
        PEOPLE,
        [*places(MONDAY, MAIN, SPARE), *places(TUESDAY, MAIN, SPARE)],
        availability=[*marks, *(replace(m, date=TUESDAY) for m in marks)],
    )
    choose = solver._choose_sets

    def half(*args):  # as if the time ended with only Monday changed
        found, _ = choose(*args)
        before = args[1]
        schedule = {s: e for s, e in found.schedule.items() if s.startswith(str(MONDAY))}
        schedule |= {s: e for s, e in before.items() if s.startswith(str(TUESDAY))}
        sets = {(LOC, MONDAY): 2, (LOC, TUESDAY): 1}
        return replace(found, schedule=schedule, sets=sets, holes=1, proven=False), False

    monkeypatch.setattr(solver, "_choose_sets", half)
    result = solve(prob, time_limit_s=5, workers=4)
    assert (result.sets, result.holes) == ({(LOC, MONDAY): 2, (LOC, TUESDAY): 2}, 0)


def test_a_change_of_the_whole_set_is_a_change():
    prob = problem(PEOPLE, places(MONDAY, [("5:30", "12:30")], [("8:00", "16:00")]))
    main, spare = f"{MONDAY}/5:30-12:30", f"{MONDAY}/8:00-16:00"
    assert changed_shifts(prob, {spare: "ala"}, {main: "ala"}, {(LOC, MONDAY): 1}) == (1, 1)
    assert changed_shifts(prob, {main: "ala"}, {main: "ala"}, {(LOC, MONDAY): 1}) == (0, 1)
