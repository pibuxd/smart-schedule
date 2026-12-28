""" "Jedna zmiana dziennie": the generator gives one person two shifts in a day only when the alternative is a hole
(Piotr, 28.12.2026). The validator counts the breaches, the solver pays for each of them."""

from datetime import date, time, timedelta

import pytest

from engine.explain import explain_slot
from engine.problem import ExternalShift, Request, RuleConfig, shift_bounds
from engine.scoring import penalty, points_for_breaches, score
from engine.solver import _Builder, solve
from engine.validator import validate
from tests.engine.factory import BAKER, LOC, SALES, employee, problem, slot

MON = date(2026, 11, 2)
TUE = MON + timedelta(days=1)
RULE = RuleConfig("one_shift_a_day", LOC, 1)
HARD = RuleConfig("one_shift_a_day", LOC, 1, hard=True)
FAST = {"time_limit_s": 5, "workers": 4}


def measure(p, schedule):
    return next(m for m in validate(p, schedule).rules if m.code == "one_shift_a_day")


def both_on_monday():
    return [slot("m", MON), slot("a", MON, "14:00", "22:00")]


def elsewhere(who: str, day: date, start: int, end: int) -> ExternalShift:
    return ExternalShift(who, day, *shift_bounds(day, time(start), time(end)), label="Skawina")


def doubles(p, schedule) -> int:
    return len(measure(p, schedule).violations)


# ----------------------------------------------------------------- what counts


@pytest.mark.parametrize(
    ("second", "broken"),
    [
        (slot("b", MON, "14:00", "22:00"), 1),
        (slot("b", MON, "22:00", "06:00"), 1),  # a night starting the same day, whatever the break
        (slot("b", TUE), 0),
    ],
)
def test_a_second_shift_that_starts_the_same_day_is_a_breach(second, broken):
    p = problem([employee("anna")], [slot("m", MON), second], rules=[RULE])
    found = measure(p, {"m": "anna", "b": "anna"})
    assert len(found.violations) == broken
    assert found.degree == pytest.approx(broken / found.instances)
    if broken:
        assert found.violations[0].slots == ("m", "b")
        assert found.violations[0].message.startswith("Anna ma dwie zmiany jednego dnia: 02.11 Zmiana 06:00–14:00 i ")


@pytest.mark.parametrize(
    ("start", "end", "broken"), [("06:00", "14:00", 1), ("09:59", "18:00", 1), ("10:00", "18:00", 0)]
)
def test_a_shift_straight_after_a_night_is_a_breach(start, end, broken):
    p = problem([employee("anna")], [slot("n", MON, "22:00", "06:00"), slot("d", TUE, start, end)], rules=[RULE])
    found = measure(p, {"n": "anna", "d": "anna"})
    assert [("zaraz po poprzedniej" in v.message) for v in found.violations] == [True] * broken


def test_a_shift_in_another_location_counts_too():
    p = problem([employee("anna")], [slot("a", MON, "14:00", "22:00")], rules=[RULE])
    assert doubles(p, {"a": "anna"}) == 0
    p = problem(
        [employee("anna")],
        [slot("a", MON, "14:00", "22:00")],
        rules=[RULE],
        external_shifts=[elsewhere("anna", MON, 6, 14)],
    )
    assert doubles(p, {"a": "anna"}) == 1


def test_two_shifts_somebody_asked_for_are_no_breach():
    both = {"m": "anna", "a": "anna"}
    wish = {"dates": frozenset({MON}), "shifts_per_day": 2}
    own = Request("r", "anna", "want_work", **wish)
    order = Request("r", "anna", "want_work", by_manager=True, **wish)
    people = [employee("anna")]
    assert doubles(problem(people, both_on_monday(), rules=[RULE], requests=[own]), both) == 0
    assert doubles(problem(people, both_on_monday(), rules=[RULE], requests=[order]), both) == 0
    # "Bez wyjątków" is the manager's word: only their own instruction makes an exception to it.
    assert not validate(problem(people, both_on_monday(), rules=[HARD], requests=[own]), both).ok
    assert validate(problem(people, both_on_monday(), rules=[HARD], requests=[order]), both).ok
    three = [*both_on_monday(), slot("n", MON, "22:00", "06:00")]
    p = problem(people, three, rules=[RULE], requests=[own])
    assert doubles(p, {**both, "n": "anna"}) == 1  # two were wanted, not three


# ----------------------------------------------------------------- what the generator does


def test_a_hole_is_still_worse_than_two_shifts():
    p = problem([employee("anna")], both_on_monday(), rules=[RULE])
    result = solve(p, **FAST)
    assert result.schedule == {"m": "anna", "a": "anna"}


def test_no_exceptions_leaves_a_hole_instead():
    p = problem([employee("anna")], both_on_monday(), rules=[HARD])
    result = solve(p, **FAST)
    assert result.holes == 1 and validate(p, result.schedule).ok


def test_no_exceptions_after_a_night_and_a_shift_elsewhere():
    slots = [slot("n", MON, "22:00", "06:00"), slot("d", TUE), slot("e", TUE + timedelta(days=1), "14:00", "22:00")]
    wednesday = TUE + timedelta(days=1)
    p = problem([employee("anna")], slots, rules=[HARD], external_shifts=[elsewhere("anna", wednesday, 6, 14)])
    result = solve(p, **FAST)
    assert result.holes == 2 and result.schedule["e"] is None
    assert validate(p, result.schedule).ok


def four_weeks_of_mornings_and_closings():
    slots = []
    for n in range(28):
        day = MON + timedelta(days=n)
        slots += [slot(f"m{n}", day), slot(f"a{n}", day, "14:00", "22:00", shift_type="a", closing=True)]
    people = [employee("anna"), employee("ola"), employee("ewa")]
    return people, slots


def test_one_breach_costs_more_than_an_uneven_split_or_a_wish():
    """The reason for the change: a share of the score is one shift out of a month, less than a step of any split."""
    people, slots = four_weeks_of_mornings_and_closings()
    others = [RuleConfig("fair_closings", LOC, 2), RuleConfig("fair_weekends", LOC, 3)]
    wishes = [Request("off", "ewa", "days_off", dates=frozenset({MON}), level="bardzo_wazne")]
    p = problem(people, slots, rules=[RULE, *others], requests=wishes)
    even = {}
    for n in range(28):
        morning, closing = [("anna", "ola"), ("ola", "ewa"), ("ewa", "anna")][n % 3]
        even |= {f"m{n}": morning, f"a{n}": closing}
    doubled = {**even, "a0": "anna"}  # Ola's closing: Anna works all Monday
    assert doubles(p, even) == 0 and doubles(p, doubled) == 1
    assert score(p, validate(p, even)).manager_rules - score(p, validate(p, doubled)).manager_rules < 5
    assert penalty(p, validate(p, doubled)) - penalty(p, validate(p, even)) > 25

    result = solve(p, **FAST)
    assert result.holes == 0 and doubles(p, result.schedule) == 0


def test_the_generator_leaves_a_double_shift_only_where_nobody_else_can():
    """Anna is the only baker on Monday; the shop has Ewa for the afternoon, though Ewa asked for that day off."""
    slots = [
        slot("bake", MON, position=BAKER),
        slot("shop", MON, "14:00", "22:00"),
        slot("sell", TUE),
    ]
    people = [employee("anna", positions=(BAKER, SALES)), employee("ewa")]
    off = Request("off", "ewa", "days_off", dates=frozenset({MON}), level="bardzo_wazne")
    p = problem(people, slots, rules=[RULE], requests=[off])
    assert solve(p, **FAST).schedule["shop"] == "ewa"


def test_a_lower_place_on_the_list_weakens_it():
    """The place on the list still says how important a rule is, this one too."""
    people, slots = [employee("anna")], both_on_monday()
    others = ["target_hours", "fair_weekends", "fair_closings", "max_consecutive_days"]
    costs = []
    for place in (1, 5):
        codes = others.copy()
        codes.insert(place - 1, "one_shift_a_day")
        p = problem(people, slots, rules=[RuleConfig(code, LOC, n) for n, code in enumerate(codes, 1)])
        costs.append(points_for_breaches(p, validate(p, {"m": "anna", "a": "anna"})))
    assert costs == pytest.approx([25, 25 * 0.75**4])


def test_a_wish_for_two_shifts_is_kept():
    wish = Request("r", "anna", "want_work", dates=frozenset({MON}), shifts_per_day=2)
    p = problem([employee("anna"), employee("ewa")], both_on_monday(), rules=[RULE], requests=[wish])
    assert solve(p, **FAST).schedule == {"m": "anna", "a": "anna"}


# ----------------------------------------------------------------- around it


def test_the_manager_sees_people_without_another_shift_that_day_first():
    p = problem(
        [employee("anna"), employee("zofia")],
        both_on_monday(),
        rules=[RULE, RuleConfig("target_hours", LOC, 2)],
    )
    first, second = explain_slot(p, {"m": "anna", "a": None}, "a").candidates
    assert (first.name, second.name) == ("Zofia", "Anna")
    assert "dwie zmiany jednego dnia" in second.notes[0]


def test_rules_with_nothing_to_measure_take_no_share():
    """No closings, no weekend and nobody with a maximum: scoring leaves those rules out, so the generator does too.
    Until 28.12.2026 they took a part of the weight of the rules that do count."""
    idle = ["fair_closings", "fair_weekends", "personal_max_hours", "min_position_on_closing", "target_hours"]
    rules = [RuleConfig(code, LOC, n) for n, code in enumerate([*idle, "min_rest_between_shifts"], 1)]
    builder = _Builder(problem([employee("anna")], both_on_monday(), rules=rules))
    assert builder.rule_points[(LOC, "min_rest_between_shifts")] == pytest.approx(80.0)
