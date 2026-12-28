"""The generator (CP-SAT) checked against the independent validator. No database needed."""

import itertools
import math
import random
import time as clock
from dataclasses import replace
from datetime import date, time, timedelta

import pytest
from ortools.sat.python import cp_model

from engine.problem import (
    Availability,
    AvailabilityState,
    ExternalShift,
    Request,
    RequestType,
    RuleConfig,
    WeightProfile,
    shift_bounds,
    with_exceptions,
)
from engine.scoring import penalty, score
from engine.solver import SolveStatus, _solver, changed_shifts, solve
from engine.validator import validate
from tests.engine.factory import BAKER, LOC, SALES, employee, problem, slot

MON = date(2026, 11, 2)  # a Monday
SAT = date(2026, 11, 7)
FAST = {"time_limit_s": 5, "workers": 4}


def day(n: int) -> date:
    return MON + timedelta(days=n)


def week(days: int = 7, *, places: int = 1, closing: bool = True, position: str = SALES, prefix: str = ""):
    """Morning 06–14 and afternoon 14–22 every day, `places` people each."""
    slots = []
    for d in range(days):
        for p in range(places):
            slots.append(slot(f"{prefix}m{d}.{p}", day(d), "06:00", "14:00", position=position, shift_type="morning"))
            slots.append(
                slot(
                    f"{prefix}a{d}.{p}",
                    day(d),
                    "14:00",
                    "22:00",
                    position=position,
                    shift_type="afternoon",
                    closing=closing,
                )
            )
    return slots


def solved(p, **kwargs):
    result = solve(p, **{**FAST, **kwargs})
    assert result.status in (SolveStatus.OPTIMAL, SolveStatus.FEASIBLE), result.messages
    report = validate(p, result.schedule)
    assert report.ok, [v.message for v in report.hard]
    assert result.holes == len(report.holes)
    return result, report


# ----------------------------------------------------------------- basics


def test_fills_every_slot_when_there_are_enough_people():
    p = problem([employee(f"e{i}") for i in range(4)], week())
    result, report = solved(p)
    assert report.holes == ()
    assert result.status == SolveStatus.OPTIMAL


def test_leaves_holes_when_people_are_missing_and_still_returns_a_schedule():
    # One person, two people needed at the same time every day: one hole per morning, nothing breaks.
    slots = [slot(f"m{d}.{k}", day(d)) for d in range(3) for k in range(2)]
    p = problem([employee("anna")], slots)
    result, _report = solved(p)
    assert result.holes == 3
    assert sorted(v for v in result.schedule.values() if v) == ["anna"] * 3


def test_minimises_holes_before_anything_else():
    # Anna asked for that day off, but she is the only one who can cover it: the slot is filled anyway.
    p = problem(
        [employee("anna")],
        [slot("m0", day(0))],
        requests=[Request("off", "anna", "days_off", dates=frozenset({day(0)}), level="bardzo_wazne")],
    )
    result, _ = solved(p)
    assert result.schedule == {"m0": "anna"}


def test_respects_cannot_position_and_home_location():
    p = problem(
        [
            employee("anna", positions=(SALES,)),
            employee("piotr", positions=(BAKER,)),
            employee("ewa", home="loc-2"),
        ],
        [slot("m0", day(0)), slot("m1", day(1))],
        availability=[Availability("anna", day(1), "cannot")],
    )
    result, _ = solved(p)
    assert result.schedule == {"m0": "anna", "m1": None}


def test_can_outside_some_hours_blocks_only_shifts_that_overlap_them():
    # "Nie mogę od 5 do 13" is marked as "mogę do 5:00 lub od 13:00".
    entry = Availability(
        "anna", day(0), "neutral", from_time=time(0), to_time=time(5), from_time_2=time(13), to_time_2=time(0)
    )
    p = problem(
        [employee("anna")],
        [slot("m0", day(0), "06:00", "14:00", shift_type="m"), slot("a0", day(0), "15:00", "22:00", shift_type="a")],
        availability=[entry],
    )
    result, _ = solved(p)
    assert result.schedule == {"m0": None, "a0": "anna"}


def test_never_gives_one_person_two_overlapping_shifts():
    slots = [
        slot("a", day(0), "06:00", "14:00"),
        slot("b", day(0), "10:00", "18:00"),
        slot("c", day(0), "14:00", "22:00"),
    ]
    result, _ = solved(problem([employee("anna")], slots))
    # Touching shifts (06–14, 14–22) are fine; the 10–18 overlaps both.
    assert result.schedule == {"a": "anna", "b": None, "c": "anna"}


def test_external_shifts_count_for_overlaps():
    start, end = shift_bounds(day(0), time(8), time(12))
    p = problem(
        [employee("anna")],
        [slot("m0", day(0))],
        external_shifts=[ExternalShift("anna", day(0), start, end, label="inny lokal")],
    )
    result, _ = solved(p)
    assert result.schedule == {"m0": None}


# ----------------------------------------------------------------- work-time rules (no built-in labour law)


def test_no_work_time_limits_without_rules():
    slots = [slot(f"m{d}", day(d), "08:00", "16:00") for d in range(7)]
    slots += [slot("a0", day(0), "16:00", "22:00", shift_type="a")]
    result, _ = solved(problem([employee("anna")], slots))
    assert result.holes == 0


def test_hard_rest_and_daily_hours_rules():
    # Touching 06–14 and 14–22 are fine without rules; with them only one of them can be worked.
    slots = [slot("m0", day(0), "06:00", "14:00"), slot("a0", day(0), "14:00", "22:00"), slot("m1", day(1))]
    rules = [
        RuleConfig("min_rest_between_shifts", LOC, rank=1, hard=True),
        RuleConfig("max_hours_per_day", LOC, rank=2, hard=True),
    ]
    result, report = solved(problem([employee("kasia")], slots, rules=rules))
    assert report.ok
    assert result.holes == 1
    assert result.schedule["m0"] == "kasia"
    assert result.schedule["m1"] == "kasia"


def test_hard_daily_hours_rule_alone():
    slots = [slot("m0", day(0), "06:00", "12:00"), slot("a0", day(0), "13:00", "19:00", shift_type="a")]
    rules = [RuleConfig("max_hours_per_day", LOC, rank=1, hard=True, params={"max_hours": 10})]
    result, report = solved(problem([employee("kasia")], slots, rules=rules))
    assert report.ok and result.holes == 1


def test_hard_rest_rule_counts_external_shifts():
    start, end = shift_bounds(day(0) - timedelta(days=1), time(14), time(22))
    p = problem(
        [employee("kasia")],
        [slot("m0", day(0), "06:00", "14:00"), slot("a0", day(0), "14:00", "22:00", shift_type="a")],
        external_shifts=[ExternalShift("kasia", day(0) - timedelta(days=1), start, end)],
        rules=[RuleConfig("min_rest_between_shifts", LOC, rank=1, hard=True)],
    )
    result, _ = solved(p)
    # 22:00 → 06:00 is only 8 h of rest; 22:00 → 14:00 is 16 h.
    assert result.schedule == {"m0": None, "a0": "kasia"}


def test_hard_weekly_rest_rule():
    # One person, a shift every day: with 35 h weekly rest one day must stay empty.
    slots = [slot(f"m{d}", day(d), "08:00", "16:00") for d in range(7)]
    rules = [RuleConfig("min_weekly_rest", LOC, rank=1, hard=True)]
    result, report = solved(problem([employee("kasia")], slots, rules=rules))
    assert report.ok
    assert result.holes == 1  # six days work: the free day plus nights give 35 h+


def test_soft_weekly_rest_rule_prefers_the_rested_person():
    # Anna already works Mon–Sat; Sunday goes to Ewa, so both keep 35 h free in the week.
    slots = [slot(f"m{d}", day(d), "08:00", "16:00") for d in range(7)]
    pins = {f"m{d}": "anna" for d in range(6)}
    p = problem(
        [employee("anna"), employee("ewa")],
        slots,
        pinned=pins,
        rules=[RuleConfig("min_weekly_rest", LOC, rank=1)],
    )
    result, _ = solved(p)
    assert result.schedule["m6"] == "ewa"


def test_soft_daily_hours_rule_spreads_long_days():
    slots = [slot("m0", day(0), "06:00", "12:00"), slot("a0", day(0), "13:00", "19:00", shift_type="a")]
    p = problem([employee("anna"), employee("ewa")], slots, rules=[RuleConfig("max_hours_per_day", LOC, rank=1)])
    result, _ = solved(p)
    assert result.holes == 0
    assert result.schedule["m0"] != result.schedule["a0"]


@pytest.mark.parametrize("hard", [True, False])
def test_a_day_too_long_elsewhere_only_gives_that_person_nothing_more(hard):
    """Anna works 10 h that day in another location, without this rule: that must not stop the whole schedule here."""
    p = problem(
        [employee("anna"), employee("ewa")],
        [slot("a0", day(0), "18:00", "22:00", shift_type="a"), slot("m1", day(1))],
        rules=[RuleConfig("max_hours_per_day", LOC, rank=1, hard=hard)],
        external_shifts=[ExternalShift("anna", day(0), *shift_bounds(day(0), time(6), time(16)))],
        availability=[Availability("anna", day(0), "prefer")],
    )
    result, _ = solved(p)
    assert result.schedule["a0"] == "ewa"
    assert result.holes == 0


@pytest.mark.parametrize("hard", [True, False])
@pytest.mark.parametrize("elsewhere", [range(1, 7), range(-6, 0), range(-7, 7)])
def test_days_in_a_row_count_shifts_elsewhere_before_and_after(hard, elsewhere):
    """Anna works in another location on the days after (or before) this one: here it would be her seventh in a row."""
    p = problem(
        [employee("anna"), employee("ewa")],
        [slot("a0", day(0), "15:00", "20:00", shift_type="a")],
        rules=[RuleConfig("max_consecutive_days", LOC, rank=1, hard=hard)],
        external_shifts=[ExternalShift("anna", day(n), *shift_bounds(day(n), time(6), time(14))) for n in elsewhere],
        availability=[Availability("anna", day(0), "prefer")],
    )
    result, _ = solved(p)
    assert result.schedule == {"a0": "ewa"}


@pytest.mark.parametrize("hard", [True, False])
@pytest.mark.parametrize("limit", [3, 4])
def test_shifts_in_a_week_count_shifts_elsewhere(hard, limit):
    """The month starts on a Thursday and Anna worked Monday to Wednesday, or she had even more in another location."""
    p = problem(
        [employee("anna"), employee("ewa")],
        [slot("thu", day(3)), slot("fri", day(4))],
        rules=[RuleConfig("max_shifts_per_week", LOC, rank=1, hard=hard, params={"shifts": limit})],
        external_shifts=[ExternalShift("anna", day(n), *shift_bounds(day(n), time(6), time(10))) for n in range(-1, 3)]
        + [ExternalShift("anna", day(5), *shift_bounds(day(5), time(6), time(10)))],
        availability=[Availability("anna", day(n), "prefer") for n in (3, 4)],
    )
    result, _ = solved(p)
    assert result.schedule == {"thu": "ewa", "fri": "ewa"}


# ----------------------------------------------------------------- pins, past days, impossible settings


def test_keeps_pinned_and_frozen_assignments():
    p = problem(
        [employee("anna"), employee("ewa")],
        [slot("m0", day(0)), slot("m1", day(1)), slot("m2", day(2))],
        pinned={"m2": "ewa"},
        published={"m0": None, "m1": "anna", "m2": "anna"},
        frozen_before=day(1),
        availability=[Availability("ewa", day(1), "prefer")],
    )
    result, _ = solved(p)
    assert result.schedule["m0"] is None  # a past hole stays a hole
    assert result.schedule["m2"] == "ewa"


def test_shifts_that_have_passed_never_stop_arranging_the_days_to_come():
    """Since then Ewa has left, and a rule about the hours of one day became "no exceptions"."""
    p = problem(
        [employee("anna"), employee("ola"), employee("ewa", positions=(), available=False)],
        [slot("m0", day(0)), slot("a0", day(0), "14:00", "22:00"), slot("m1", day(1)), slot("m2", day(2))],
        rules=[RuleConfig("max_hours_per_day", LOC, rank=1, hard=True, params={"max_hours": 10})],
        published={"m0": "anna", "a0": "anna", "m1": "ewa", "m2": "ewa"},
        frozen_before=day(2),
    )
    result, _ = solved(p)
    assert result.schedule == {"m0": "anna", "a0": "anna", "m1": "ewa", "m2": result.schedule["m2"]}
    assert result.schedule["m2"] in ("anna", "ola")


def test_pinned_person_who_cannot_work_is_reported_not_solved():
    p = problem(
        [employee("anna"), employee("ewa")],
        [slot("m0", day(0))],
        pinned={"m0": "anna"},
        availability=[Availability("anna", day(0), "cannot")],
    )
    result = solve(p, **FAST)
    assert result.status == SolveStatus.INFEASIBLE
    assert result.schedule is None
    assert any("Anna ma zaznaczone „nie mogę”" in m for m in result.messages)


def test_forced_pinned_person_who_cannot_work_stays_and_the_rest_is_arranged():
    p = problem(
        [employee("anna"), employee("ewa")],
        [slot("m0", day(0)), slot("x0", day(0), "10:00", "18:00", shift_type="x"), slot("m1", day(1))],
        pinned={"m0": "anna"},
        forced={"m0": "anna"},
        availability=[Availability("anna", day(0), "cannot")],
    )
    result = solve(p, **FAST)
    assert result.schedule["m0"] == "anna"
    assert result.schedule["x0"] == "ewa"  # anna already works then
    assert result.holes == 0
    report = validate(p, result.schedule)
    assert report.ok and [v.code for v in report.waived] == ["cannot"]


def test_one_override_never_stops_arranging_the_rest():
    """Ewa, the only baker that day, closes in spite of her "nie mogę": the closing has its baker, whoever joins her."""
    closing = [
        slot("c0", day(0), "14:00", "22:00", position=BAKER, shift_type="c", closing=True),
        slot("c1", day(0), "14:00", "22:00", shift_type="c", closing=True),
    ]
    p = problem(
        [employee("anna"), employee("ewa", positions=(BAKER,))],
        [*closing, slot("m1", day(1))],
        rules=[RuleConfig("min_position_on_closing", LOC, rank=1, hard=True, params={"position": BAKER})],
        pinned={"c0": "ewa"},
        forced={"c0": "ewa"},
        availability=[Availability("ewa", day(0), "cannot")],
    )
    result, _ = solved(p)
    assert result.schedule == {"c0": "ewa", "c1": "anna", "m1": "anna"}


def test_an_override_over_the_maximum_keeps_the_other_shifts_of_that_person():
    """Anna worked her whole maximum and the manager added one shift more. She gets nothing else, the others do."""
    month = {"start": date(2026, 11, 1), "end": date(2026, 11, 30)}
    p = problem(
        [employee("anna", max_hours_month=16), employee("ewa")],
        [slot(f"m{n}", day(n)) for n in range(5)],
        rules=[RuleConfig("personal_max_hours", LOC, rank=1, hard=True)],
        published={"m0": "anna", "m1": "anna", "m2": "ewa", "m3": "ewa", "m4": "anna"},
        frozen_before=day(2),
        pinned={"m2": "anna"},
        forced={"m2": "anna"},
        **month,
    )
    result, _ = solved(p)
    assert result.schedule == {"m0": "anna", "m1": "anna", "m2": "anna", "m3": "ewa", "m4": "ewa"}


@pytest.mark.parametrize(
    ("code", "params"), [("max_shifts_per_week", {"shifts": 1}), ("same_shift_type_in_week", {}), ("fair_weekends", {})]
)
def test_the_generator_counts_forced_shifts_in_its_own_rules(code, params):
    """The override is about that one shift: the rules still hold for what the generator adds to it."""
    slots = [slot("sat", SAT, shift_type="m"), slot("sun", SAT + timedelta(days=1), "14:00", "22:00", shift_type="a")]
    p = problem(
        [employee("anna"), employee("ewa")],
        [*slots, slot("mon", SAT + timedelta(days=2), shift_type="m")],
        rules=[RuleConfig(code, LOC, rank=1, hard=True, params=params)],
        pinned={"sat": "anna", "mon": "ewa"},
        forced={"sat": "anna"},
        availability=[
            Availability("anna", SAT, "cannot"),
            Availability("anna", SAT + timedelta(days=1), "prefer"),
        ],
    )
    result, _ = solved(p)
    assert result.schedule["sun"] == "ewa"


@pytest.mark.parametrize("closed_by", [None, "anna"])
def test_a_closing_that_has_passed_never_stops_the_days_to_come(closed_by):
    slots = [
        slot(f"{name}{n}", day(n), "14:00", "22:00", position=position, shift_type="c", closing=True)
        for n in range(2)
        for name, position in (("b", BAKER), ("s", SALES))
    ]
    p = problem(
        [employee("anna"), employee("ewa", positions=(BAKER,))],
        slots,
        rules=[RuleConfig("min_position_on_closing", LOC, rank=1, hard=True, params={"position": BAKER})],
        published={"b0": None, "s0": closed_by, "b1": None, "s1": None},  # nobody was found for the first closing
        frozen_before=day(1),
    )
    result, _ = solved(p)
    assert result.schedule == {"b0": None, "s0": closed_by, "b1": "ewa", "s1": "anna"}


def test_a_past_shift_that_breaks_one_rule_still_counts_in_the_others():
    """On Monday Anna took the place of an experienced person (her level is another one now). Her week is a morning
    week all the same."""
    slots = [
        replace(slot("m0", day(0), shift_type="m"), needs_experienced=True),
        slot("a1", day(1), "14:00", "22:00", shift_type="a"),
        slot("m2", day(2), shift_type="m"),
    ]
    p = problem(
        [employee("anna"), employee("ewa")],
        slots,
        rules=[RuleConfig("same_shift_type_in_week", LOC, rank=1, hard=True)],
        published={"m0": "anna", "a1": None, "m2": None},
        frozen_before=day(1),
        availability=[Availability("anna", day(1), "prefer")],
    )
    result, _ = solved(p)
    assert result.schedule == {"m0": "anna", "a1": "ewa", "m2": "anna"}


@pytest.mark.parametrize(
    ("code", "params"), [("personal_max_hours", {"tolerance_pct": 0}), ("max_consecutive_days", {"days": 3})]
)
def test_a_limit_lowered_after_it_was_used_up_leaves_the_rest_of_the_month(code, params):
    """Anna has worked four days in a row, 32 hours; on Friday the manager lowers the limit to three days, 24 hours.
    What she has worked is a fact: she gets nothing more that would count, and the schedule can still be arranged."""
    slots = [slot(f"m{n}", day(n)) for n in range(5)]
    p = problem(
        [employee("anna", max_hours_month=24), employee("ewa")],
        slots,
        rules=[RuleConfig(code, LOC, rank=1, hard=True, params=params)],
        published={**{f"m{n}": "anna" for n in range(4)}, "m4": None},
        frozen_before=day(4),
        availability=[Availability("anna", day(4), "prefer")],
        start=date(2026, 11, 1),
        end=date(2026, 11, 30),
    )
    result, report = solved(p)
    assert result.schedule["m4"] == "ewa"
    assert [v.rule_code for v in report.waived] == [code]
    more = validate(p, {**result.schedule, "m4": "anna"})
    assert [v.rule_code for v in more.hard] == [code]  # one shift more would be a decision


def test_impossible_hard_rule_is_named():
    # Target hours "no exceptions" for someone who can work only one 8 h shift: impossible.
    p = problem(
        [employee("anna", target_hours_month=120)],
        [slot("m0", day(0))],
        rules=[RuleConfig("target_hours", LOC, rank=1, hard=True), RuleConfig("fair_weekends", LOC, rank=2, hard=True)],
    )
    result = solve(p, **FAST)
    assert result.status == SolveStatus.INFEASIBLE
    assert "„Cel godzin”" in result.messages[0]
    assert "Równy podział weekendów" not in result.messages[0]


def _big_problem():
    rng = random.Random(7)
    people = [employee(f"e{i}", target_hours_month=rng.choice([None, 80, 120])) for i in range(40)]
    slots = []
    for d in range(30):
        for k in range(8):
            slots.append(slot(f"m{d}.{k}", MON + timedelta(days=d), "06:00", "14:00", shift_type="m"))
            slots.append(slot(f"a{d}.{k}", MON + timedelta(days=d), "13:00", "21:00", shift_type="a", closing=True))
    rules = [
        RuleConfig(code, LOC, rank=i)
        for i, code in enumerate(
            ["min_rest_between_shifts", "target_hours", "fair_weekends", "fair_closings", "same_shift_type_in_week"], 1
        )
    ]
    availability = [
        Availability(e.id, MON + timedelta(days=d), rng.choice(["cannot", "prefer", "neutral"]))
        for e in people
        for d in range(30)
        if rng.random() < 0.4
    ]
    return problem(people, slots, start=MON, end=MON + timedelta(days=29), rules=rules, availability=availability)


def test_time_limit_is_kept_on_a_big_problem():
    p = _big_problem()
    started = clock.monotonic()
    result = solve(p, time_limit_s=2, workers=4)
    elapsed = clock.monotonic() - started
    assert elapsed < 4, elapsed  # 2 s of solving plus building the model
    assert result.status in (SolveStatus.FEASIBLE, SolveStatus.OPTIMAL, SolveStatus.TIMEOUT_NO_SOLUTION)
    if result.schedule is not None:
        assert validate(p, result.schedule).ok


def test_looks_for_fewer_holes_to_the_end_when_the_first_phase_ran_out_of_time(monkeypatch):
    """A busy server may stop phase 1 at a schedule with holes that could be filled; phase 2 must still fill them."""
    p = problem([employee(f"e{i}") for i in range(2)], week(5), rules=(RuleConfig("one_shift_a_day", LOC, 1),))

    class OutOfTime:
        """Phase 1 that only came across the schedule with nobody in it."""

        objective_value = float(len(p.slots))

        def solve(self, model):
            return cp_model.FEASIBLE

        def boolean_value(self, var):
            return False

    solvers = itertools.chain([lambda *_: OutOfTime()], itertools.repeat(_solver))
    monkeypatch.setattr("engine.solver._solver", lambda *args: next(solvers)(*args))
    result, report = solved(p)
    assert report.holes == ()
    assert result.objective < 25  # the holes' own cost is not part of the penalty


def test_search_stops_soon_after_the_caller_asks(monkeypatch):
    monkeypatch.setattr("engine.solver.STOP_POLL_S", 0.2)
    asked = []

    def should_stop() -> bool:
        asked.append(clock.monotonic())
        return len(asked) > 2  # "no" before the search and at the first check, then "yes"

    started = clock.monotonic()
    result = solve(_big_problem(), time_limit_s=30, workers=4, should_stop=should_stop)
    assert result.status == SolveStatus.STOPPED and result.schedule is None
    assert clock.monotonic() - started < 10  # far below the 30 s limit (building the model takes a moment)


def test_stop_before_the_search_starts_returns_no_schedule():
    people = [employee("e1")]
    p = problem(people, [slot("s1", MON, "06:00", "14:00")], start=MON, end=MON)
    assert solve(p, should_stop=lambda: True).status == SolveStatus.STOPPED


# ----------------------------------------------------------------- stability


def test_regenerating_after_one_absence_changes_little():
    people = [employee(f"e{i}") for i in range(6)]
    base = problem(people, week(places=2), start=MON, end=day(6))
    first, _ = solved(base)

    # e0 now cannot work on Wednesday; everything else is the same.
    changed = problem(
        people,
        week(places=2),
        start=MON,
        end=day(6),
        published=dict(first.schedule),
        availability=[Availability("e0", day(2), "cannot")],
    )
    _second, report = solved(changed)
    lost = [s for s, e in first.schedule.items() if e == "e0" and s.startswith(("m2.", "a2."))]
    assert report.holes == ()
    assert len(report.stability_changes) <= 2 * len(lost)  # the lost shift and at most one swap for it


def test_stability_penalty_zero_allows_a_better_reshuffle():
    # Published: Anna on both mornings. Later Anna asked for day 1 off; Ewa is free.
    people = [employee("anna"), employee("ewa")]
    slots = [slot("m0", day(0)), slot("m1", day(1))]
    published = {"m0": "anna", "m1": "anna"}
    requests = [Request("off", "anna", "days_off", dates=frozenset({day(1)}))]
    sticky = problem(people, slots, published=published, requests=requests, weights=WeightProfile(stability_penalty=50))
    loose = problem(people, slots, published=published, requests=requests, weights=WeightProfile(stability_penalty=0))
    assert solved(sticky)[0].schedule == published
    assert solved(loose)[0].schedule["m1"] == "ewa"


# ----------------------------------------------------------------- soft rules and requests


def test_prefers_people_who_marked_prefer():
    people = [employee("anna"), employee("ewa"), employee("ola")]
    p = problem(people, [slot("m0", day(0))], availability=[Availability("ewa", day(0), "prefer")])
    result, _ = solved(p)
    assert result.schedule == {"m0": "ewa"}


def test_keeps_days_off_asked_for_in_text():
    people = [employee("anna"), employee("ewa")]
    p = problem(
        people,
        [slot("m0", day(0)), slot("m1", day(1))],
        requests=[
            Request("anna-off", "anna", "days_off", dates=frozenset({day(0)})),
            Request("ewa-off", "ewa", "days_off", dates=frozenset({day(1)})),
        ],
    )
    result, _ = solved(p)
    assert result.schedule == {"m0": "ewa", "m1": "anna"}


def test_days_off_without_dates_is_left_to_the_manager():
    p = problem([employee("anna")], [slot("m0", day(0))], requests=[Request("off", "anna", "days_off")])
    result, report = solved(p)
    assert result.schedule == {"m0": "anna"}
    assert report.unscored_requests == ("off",)


def test_manager_rules_outweigh_employee_requests():
    # Rest of 11 h (manager rule) against Anna's wish to work the evening and the next morning.
    people = [employee("anna"), employee("ewa")]
    slots = [slot("a0", day(0), "14:00", "22:00", shift_type="a"), slot("m1", day(1), "06:00", "14:00", shift_type="m")]
    p = problem(
        people,
        slots,
        rules=[RuleConfig("min_rest_between_shifts", LOC, rank=1)],
        availability=[
            Availability("anna", day(0), "prefer"),
            Availability("anna", day(1), "prefer"),
        ],
        requests=[Request("ewa-off", "ewa", "days_off", dates=frozenset({day(0), day(1)}))],
    )
    result, report = solved(p)
    # Ewa works one shift she would rather not, so that Anna gets her 11 h rest.
    assert result.schedule["a0"] != result.schedule["m1"]
    assert score(p, report).employee_requests < 100
    assert score(p, report).manager_rules == 100


def test_hours_target_is_met_when_possible():
    people = [
        employee("anna", target_hours_month=16 * 30 / 7),
        employee("ewa", target_hours_month=40 * 30 / 7),
        employee("ola"),  # no target: takes the rest
    ]
    p = problem(people, week(), start=MON, end=day(6), rules=[RuleConfig("target_hours", LOC, rank=1)])
    _result, report = solved(p)
    assert report.hours["anna"] == pytest.approx(16)
    assert report.hours["ewa"] == pytest.approx(40)


def test_hours_target_of_a_job_is_met_when_possible():
    people = [
        employee("anna", target_hours_by_month={(MON.year, MON.month): 40}),
        employee("ewa", target_hours_by_month={(MON.year, MON.month): 16}),
        employee("ola"),
    ]
    p = problem(people, week(), start=MON, end=day(6), rules=[RuleConfig("target_hours", LOC, rank=1)])
    _result, report = solved(p)
    assert (report.hours["anna"], report.hours["ewa"]) == (pytest.approx(40), pytest.approx(16))


def test_hours_target_nobody_has_takes_no_weight_from_the_other_rules():
    # The rule is on in every new location; until a person has a target, it must not change the schedule.
    slots = [slot("a0", day(0), "14:00", "22:00"), slot("m1", day(1), "06:00", "14:00")]
    rest = RuleConfig("min_rest_between_shifts", LOC, rank=1)  # broken either way: Anna is alone
    without, _ = solved(problem([employee("anna")], slots, rules=[rest]))
    beside, _ = solved(problem([employee("anna")], slots, rules=[rest, RuleConfig("target_hours", LOC, rank=2)]))
    assert without.objective > 0
    assert beside.objective == pytest.approx(without.objective)


def test_avoid_person_request_is_kept():
    people = [employee("anna"), employee("ewa"), employee("ola")]
    slots = [slot(f"m{d}.{k}", day(d)) for d in range(3) for k in range(2)]
    request = Request("r1", "anna", "avoid_person", subject_employee="ewa", level="bardzo_wazne")
    result, _report = solved(problem(people, slots, requests=[request]))
    for d in range(3):
        assert {result.schedule[f"m{d}.0"], result.schedule[f"m{d}.1"]} != {"anna", "ewa"}


def test_hours_limit_and_shift_type_requests_are_kept():
    people = [employee("anna"), employee("ewa"), employee("ola")]
    requests = [
        Request("r1", "anna", "shift_type", shift_type="morning", avoid=False, level="bardzo_wazne"),
        Request("r2", "ewa", "hours_limit", max_hours=16, level="bardzo_wazne"),
    ]
    result, report = solved(problem(people, week(3), requests=requests))
    assert all(result.schedule[s] != "anna" for s in result.schedule if s.startswith("a"))
    assert report.hours["ewa"] <= 16


@pytest.mark.parametrize("avoid", [True, False])
def test_position_request_keeps_a_person_with_two_positions_off_one(avoid):
    # Anna sells and bakes; she asks not to sell (or to bake only) on the first two days, so there she bakes.
    people = [employee("anna", positions=(SALES, BAKER)), employee("ewa"), employee("ola", positions=(BAKER,))]
    slots = []
    for d in range(4):
        slots += [slot(f"s{d}", day(d)), slot(f"b{d}", day(d), position=BAKER)]
    first_days = frozenset({day(0), day(1)})
    wanted = frozenset({SALES}) if avoid else frozenset({BAKER})
    request = Request("r1", "anna", "position", positions=wanted, avoid=avoid, dates=first_days, level="bardzo_wazne")
    result, report = solved(problem(people, slots, requests=[request]))
    assert all(result.schedule[f"s{d}"] != "anna" for d in range(2))
    assert next(m for m in report.requests if m.request_id == "r1").degree == 0.0


@pytest.mark.parametrize("code", ["fair_weekends", "fair_closings"])
def test_fair_split_rules_as_hard_constraints(code):
    people = [employee(f"e{i}") for i in range(3)]
    p = problem(people, week(14), rules=[RuleConfig(code, LOC, rank=1, hard=True)])
    _, report = solved(p)
    measure = next(m for m in report.rules if m.code == code)
    assert measure.violations == ()


def test_beginner_is_put_with_an_experienced_colleague():
    people = [
        employee("nowa", experience=1),
        employee("nowy", experience=1),
        employee("stara", experience=3),
        employee("ola"),
    ]
    # Two places on each of two shifts a day: without the rule the two beginners could work together.
    slots = week(3, places=2, closing=False)
    p = problem(people, slots, rules=[RuleConfig("experience_mix", LOC, rank=1)])
    result, report = solved(p)
    assert next(m for m in report.rules if m.code == "experience_mix").violations == ()
    for shift in {(s.date, s.shift_type) for s in p.slots}:
        team = {result.schedule[s.id] for s in p.slots if (s.date, s.shift_type) == shift}
        assert not {"nowa", "nowy"} <= team


def test_experience_mix_can_count_one_position_only():
    people = [employee("nowa", experience=1), employee("piekarz", positions=(BAKER,), experience=3)]
    slots = [slot("s", MON), slot("b", MON, position=BAKER)]
    whole_shift = problem(people, slots, rules=[RuleConfig("experience_mix", LOC, rank=1, hard=True)])
    sales_only = problem(
        people, slots, rules=[RuleConfig("experience_mix", LOC, rank=1, hard=True, params={"position": SALES})]
    )
    assert solved(whole_shift)[0].schedule == {"s": "nowa", "b": "piekarz"}
    # Counting sellers only, the experienced baker does not help: the beginner may not sell alone.
    assert solved(sales_only)[0].schedule == {"s": None, "b": "piekarz"}


def test_staffing_puts_an_experienced_person_on_every_shift_that_asks_for_one():
    people = [employee("stara", experience=3), employee("ola"), employee("nowa", experience=1), employee("ula")]
    slots = [replace(s, needs_experienced=s.id.endswith("1")) for s in week(5, places=2, closing=False)]
    assert any(s.needs_experienced for s in slots)
    p = problem(people, slots)
    result, report = solved(p)
    assert report.ok
    for group in p.experienced_groups:
        team = {result.schedule[s.id] for s in group}
        # The only experienced person works it, or her place stays empty; nobody else takes it.
        assert "stara" in team or None in team


def test_staffing_leaves_a_hole_rather_than_a_less_experienced_person():
    slots = [replace(slot("s", MON), needs_experienced=True)]
    p = problem([employee("ola"), employee("nowa", experience=1)], slots)
    result, report = solved(p)
    assert result.schedule == {"s": None} and report.ok
    oven = employee("jan", experience=1, experience_by_position={SALES: 3})
    assert solved(problem([employee("ola"), oven], slots))[0].schedule == {"s": "jan"}


@pytest.mark.parametrize(("one_shift", "filled"), [(False, 2), (True, 1)])
def test_two_windows_with_lub_or_albo(one_shift, filled):
    slots = [slot("rano", MON, "06:00", "10:00"), slot("wieczor", MON, "16:00", "22:00")]
    entry = Availability(
        "anna",
        MON,
        "prefer",
        from_time=time(6),
        to_time=time(10),
        from_time_2=time(16),
        to_time_2=time(22),
        one_shift=one_shift,
    )
    result, _report = solved(problem([employee("anna")], slots, availability=[entry]))
    assert sum(1 for e in result.schedule.values() if e) == filled


def test_a_pinned_hole_stays_empty():
    p = problem([employee("anna")], [slot("a", MON), slot("b", MON + timedelta(days=1))], pinned={"a": None})
    result, _report = solved(p)
    assert result.schedule == {"a": None, "b": "anna"}
    broken = validate(p, {"a": "anna", "b": "anna"})
    assert [v.code for v in broken.hard] == ["pinned"] and "przypięta jako pusta" in broken.hard[0].message


@pytest.mark.parametrize(("tolerance", "holes"), [(10, 1), (25, 0)])
def test_personal_maximum_keeps_the_tolerance(tolerance, holes):
    # Three 8 h shifts in November, maximum 20 h a month: 10 % to spare allows 22 h (two shifts), 25 % allows 25 h.
    slots = [slot(f"d{i}", date(2026, 11, 2) + timedelta(days=i)) for i in range(3)]
    p = problem(
        [employee("anna", max_hours_month=20)],
        slots,
        start=date(2026, 11, 1),
        end=date(2026, 11, 30),
        rules=[RuleConfig("personal_max_hours", LOC, rank=1, hard=True, params={"tolerance_pct": tolerance})],
    )
    result, _report = solved(p)
    assert result.holes == holes


# ----------------------------------------------------------------- hard rules never broken (random problems)

HARD_SAFE_RULES = [
    ("one_shift_a_day", {}),
    ("min_rest_between_shifts", {"hours": 11}),
    ("max_consecutive_days", {"days": 4}),
    ("fair_weekends", {}),
    ("fair_closings", {}),
    ("personal_max_hours", {"tolerance_pct": 0}),  # the tightest setting; the default 10 % is tested above
    ("same_shift_type_in_week", {}),
    ("max_shifts_per_week", {"shifts": 4}),
    ("max_hours_per_day", {"max_hours": 8}),
    ("min_weekly_rest", {"rest_hours": 35}),
    ("experience_mix", {}),
]


def random_problem(seed: int):
    rng = random.Random(seed)
    days = rng.choice([7, 14])
    people = []
    for i in range(rng.randint(4, 9)):
        people.append(
            employee(
                f"e{i}",
                positions=tuple(rng.sample([SALES, BAKER], rng.choice([1, 1, 2]))),
                max_hours_month=rng.choice([None, 60, 120]),
                target_hours_month=rng.choice([None, 40, 80]),
                home=rng.choice([LOC, LOC, "loc-2"]),
                experience=1 + i % 3,
            )
        )
    slots = []
    for d in range(days):
        current = MON + timedelta(days=d)
        for location in (LOC, "loc-2"):
            for shift, (start, end) in {
                "m": ("06:00", "14:00"),
                "a": ("13:00", "21:00"),
                "n": ("22:00", "06:00"),
            }.items():
                for k in range(rng.randint(0, 2)):
                    position = BAKER if shift == "n" else SALES
                    slots.append(
                        slot(
                            f"{location}/{d}/{shift}/{k}",
                            current,
                            start,
                            end,
                            position=position,
                            shift_type=shift,
                            location=location,
                            closing=shift == "a",
                        )
                    )
    availability = []
    for person in people:
        for d in range(-1, days + 1):
            if rng.random() < 0.35:
                state = rng.choice(["cannot", "prefer", "neutral"])
                hours = rng.choice([(None, None), (None, None), (time(12), None), (None, time(15))])
                if state == "cannot":
                    hours = (None, None)  # "nie mogę" is always the whole day
                availability.append(Availability(person.id, MON + timedelta(days=d), state, *hours))
    rules = []
    for location in (LOC, "loc-2"):
        chosen = rng.sample(HARD_SAFE_RULES, rng.randint(1, 4))
        for rank, (code, params) in enumerate(chosen, start=1):
            rules.append(RuleConfig(code, location, rank=rank, hard=rng.random() < 0.5, params=params))
    externals = []
    for person in rng.sample(people, 2):
        start, end = shift_bounds(MON - timedelta(days=1), time(14), time(22))
        externals.append(ExternalShift(person.id, MON - timedelta(days=1), start, end))
    requests = [
        Request("r1", people[0].id, "avoid_person", subject_employee=people[1].id),
        Request("r2", people[1].id, "prefer_person", subject_employee=people[2].id, level="mile_widziane"),
        Request("r3", people[2].id, "hours_limit", max_hours=24),
        Request("r4", people[3].id, "shift_type", shift_type="m", avoid=True),
        Request("r5", people[0].id, "other"),
        Request("r6", people[-1].id, "position", positions=frozenset({BAKER}), avoid=True),
        # Types added on 27.11.2026 (docs/plan.md section 50).
        Request("r7", people[1].id, "time_of_day", from_time=time(10), to_time=time(22)),
        Request("r8", people[2].id, "days_in_row", max_in_row=2, shift_type="n"),
        Request("r9", people[3].id, "days_off_in_row", free_in_row=2, weekly_hours=True),
        Request("r10", people[0].id, "rest_after", shift_type="n", days_after=2),
        Request("r11", people[1].id, "location", locations=frozenset({"loc-2"}), avoid=True),
        Request("r12", people[2].id, "free_weekends", free_weekends=1, of_weekends=2),
        Request("r13", people[3].id, "same_shift_type", level="mile_widziane"),
        Request("r15", people[1].id, "shift_length", min_shift_hours=8.5),
        Request("r16", people[2].id, "not_alone", closing=True),
        Request("r17", people[3].id, "avoid_person", subject_employee=people[0].id, same_day=True),
        Request("r18", people[0].id, "prefer_person", subject_employee=people[2].id, same_day=True),
        Request(
            "r19",
            people[1].id,
            "days_off",
            dates=frozenset(MON + timedelta(days=d) for d in range(days)),
            min_days=2,
            weekly_hours=True,
        ),
        Request("r20", people[2].id, "days_in_row", max_in_row=3),
    ]
    published = {s.id: rng.choice([None, *[p.id for p in people]]) for s in slots if rng.random() < 0.3}
    return problem(
        people,
        slots,
        start=MON,
        end=MON + timedelta(days=days - 1),
        availability=availability,
        rules=rules,
        requests=requests,
        external_shifts=externals,
        published=published,
    )


@pytest.mark.parametrize("seed", range(25))
def test_random_problems_never_break_hard_rules(seed):
    p = random_problem(seed)
    result = solve(p, time_limit_s=3, workers=4, seed=seed)
    if result.status == SolveStatus.INFEASIBLE:
        assert result.messages  # explained, never a silent failure
        return
    assert result.schedule is not None, result.status
    report = validate(p, result.schedule)
    assert report.ok, [v.message for v in report.hard]
    # Generator never assigns outside the home location (borrowing is manual) or an inactive role.
    for slot_id, employee_id in result.schedule.items():
        if employee_id is not None:
            assert p.employee_by_id[employee_id].home_location == p.slot_by_id[slot_id].location


# ----------------------------------------------------------------- the objective matches the score


def all_schedules(p):
    options = [[None, *[e.id for e in p.employees]] for _ in p.slots]
    for combo in itertools.product(*options):
        yield dict(zip([s.id for s in p.slots], combo, strict=True))


@pytest.mark.parametrize("seed", range(6))
def test_finds_the_lowest_penalty_on_tiny_problems(seed):
    """For rules modelled exactly, the solver's choice must be as good as the best of all schedules."""
    rng = random.Random(seed)
    people = [
        employee("anna", target_hours_month=rng.choice([16, 24]) * 30 / 7, max_hours_month=24 * 30 / 7, experience=1),
        employee("ewa", target_hours_month=rng.choice([8, 16]) * 30 / 7, positions=(SALES, BAKER), experience=3),
        employee("ola", positions=(BAKER,)),
    ]
    slots = [
        slot("m0", day(0)),
        slot("a0", day(0), "14:00", "22:00", shift_type="a", closing=True),
        slot("m1", day(1)),
        slot("b1", day(1), "06:00", "14:00", position=BAKER, shift_type="b"),
        slot("a1", day(1), "14:00", "22:00", shift_type="a", closing=True),
    ]
    # "chętnie" is left out: its share of possible days is only approximated in the model.
    days_off = [
        Request(f"off-{e.id}-{d}", e.id, "days_off", dates=frozenset({day(d)}))
        for e in people
        for d in range(2)
        if rng.random() < 0.5
    ]
    p = problem(
        people,
        slots,
        start=MON,
        end=day(6),
        rules=[
            RuleConfig("target_hours", LOC, rank=1),
            RuleConfig("personal_max_hours", LOC, rank=2),
            RuleConfig("min_position_on_closing", LOC, rank=3, params={"position": BAKER}),
            RuleConfig("experience_mix", LOC, rank=4),
        ],
        requests=[
            Request("r1", "anna", "hours_limit", max_hours=8, level=rng.choice(["wazne", "mile_widziane"])),
            *days_off,
        ],
    )
    _result, report = solved(p)
    best = min((len(r.holes), penalty(p, r)) for r in (validate(p, s) for s in all_schedules(p)) if r.ok)
    mine = (len(report.holes), penalty(p, report))
    assert mine[0] == best[0]
    assert mine[1] <= best[1] + 0.01


# ----------------------------------------------------------------- variants (prepared for later)


def test_second_variant_differs_by_at_least_15_percent():
    people = [employee(f"e{i}") for i in range(5)]
    p = problem(people, week(places=2))
    first, _ = solved(p)
    second, _ = solved(p, diversity_from=[first.schedule])
    same = sum(1 for s, e in first.schedule.items() if e is not None and second.schedule[s] == e)
    filled = sum(1 for e in first.schedule.values() if e is not None)
    assert same <= 0.85 * filled


# ----------------------------------------------------------------- "Ułóż inaczej"


def test_arranging_differently_changes_the_asked_share_with_the_same_holes():
    people = [employee(f"e{i}") for i in range(5)]
    p = problem(people, week(places=2), rules=[RuleConfig("min_rest_between_shifts", LOC, rank=1)])
    first, _ = solved(p)
    second, report = solved(p, diversity_from=[first.schedule], min_difference=0.3)
    changed, total = changed_shifts(p, first.schedule, second.schedule)
    assert total == 28
    assert changed >= math.ceil(0.3 * total)
    assert second.holes == first.holes == 0
    assert score(p, report).manager_rules == 100  # the difference did not cost a rule that could be kept


def test_people_swapped_between_seats_of_one_shift_are_no_difference():
    p = problem([employee("anna"), employee("ewa")], [slot("m.0", MON), slot("m.1", MON)])
    assert changed_shifts(p, {"m.0": "anna", "m.1": "ewa"}, {"m.0": "ewa", "m.1": "anna"}) == (0, 2)
    assert changed_shifts(p, {"m.0": "anna", "m.1": "ewa"}, {"m.0": "ewa", "m.1": None}) == (1, 2)


def test_a_different_schedule_never_has_more_holes():
    # Only Anna sells and only Jan bakes: the one full schedule is the one there was, so it stays.
    people = [employee("anna"), employee("jan", positions=(BAKER,))]
    slots = [slot(f"s{d}", day(d)) for d in range(3)] + [slot(f"b{d}", day(d), position=BAKER) for d in range(3)]
    p = problem(people, slots)
    first, _ = solved(p)
    second, _ = solved(p, diversity_from=[first.schedule], min_difference=0.3)
    assert second.holes == 0
    assert changed_shifts(p, first.schedule, second.schedule) == (0, 6)


def test_pinned_shifts_and_days_that_have_passed_stay_and_are_not_compared():
    people = [employee(f"e{i}") for i in range(4)]
    slots = week(days=3)
    before = {s.id: f"e{n % 4}" for n, s in enumerate(slots)}
    p = problem(people, slots, pinned={"a2.0": "e1"}, published=before, frozen_before=day(1), start=day(0), end=day(2))
    second, _ = solved(p, diversity_from=[before], min_difference=0.5)
    assert second.schedule["a2.0"] == "e1"
    assert [second.schedule[k] for k in ("m0.0", "a0.0")] == [before["m0.0"], before["a0.0"]]
    changed, total = changed_shifts(p, before, second.schedule)
    assert total == 3  # day 1 and the morning of day 2
    assert changed >= 2


def test_shifts_of_today_that_have_started_stay_with_their_people():
    # Anna works this morning although she marked the day "nie mogę" since; the afternoon can still go to Ewa.
    slots = [slot("m0.0", day(0)), slot("a0.0", day(0), "14:00", "22:00")]
    before = {"m0.0": "anna", "a0.0": "anna"}
    p = problem(
        [employee("anna"), employee("ewa")],
        slots,
        availability=[Availability("anna", day(0), AvailabilityState.CANNOT)],
        published=before,
        frozen_before=day(0),
        started={"m0.0"},
    )
    result, _ = solved(p)
    assert result.schedule == {"m0.0": "anna", "a0.0": "ewa"}


def test_arranging_differently_again_does_not_bring_back_the_one_before():
    people = [employee(f"e{i}") for i in range(5)]
    p = problem(people, week(places=2))
    first, _ = solved(p)
    second, _ = solved(p, diversity_from=[first.schedule], min_difference=0.3)
    third, _ = solved(p, diversity_from=[second.schedule, first.schedule], min_difference=0.3)
    for earlier in (first, second):
        changed, total = changed_shifts(p, earlier.schedule, third.schedule)
        assert changed >= math.ceil(0.3 * total)


def test_weights_can_be_replaced_for_a_variant():
    # Manager share 1.0: employee requests do not count at all, so a wish may be ignored for a rule.
    people = [employee("anna"), employee("ewa")]
    slots = [slot("a0", day(0), "14:00", "22:00", shift_type="a"), slot("m1", day(1), "06:00", "14:00", shift_type="m")]
    p = problem(people, slots, rules=[RuleConfig("min_rest_between_shifts", LOC, rank=1)])
    _result, report = solved(p, weights=WeightProfile(manager_share=1.0))
    assert score(p, report).manager_rules == 100


def test_manager_instruction_beats_an_employee_request():
    # Anna asks to work with Ewa; the manager says they are to be kept apart. The manager's word wins.
    people = [employee("anna"), employee("ewa"), employee("ola")]
    slots = [slot(f"m{d}.{k}", day(d)) for d in range(3) for k in range(2)]
    requests = [
        Request("wish", "anna", "prefer_person", subject_employee="ewa", level="bardzo_wazne"),
        Request("order", "anna", "avoid_person", subject_employee="ewa", by_manager=True, rank=1),
    ]
    p = problem(people, slots, requests=requests)
    result, report = solved(p)
    for d in range(3):
        assert {result.schedule[f"m{d}.0"], result.schedule[f"m{d}.1"]} != {"anna", "ewa"}
    assert score(p, report).manager_rules == 100


def test_want_work_one_of_two_days():
    # "albo 12, albo 13": Anna wants one of days 1 and 2; nothing else pulls her there.
    people = [employee("anna"), employee("ola")]
    slots = [slot(f"d{d}", day(d)) for d in range(3)]
    requests = [Request("wish", "anna", "want_work", dates=frozenset({day(1), day(2)}), min_days=1)]
    p = problem(people, slots, requests=requests)
    result, report = solved(p)
    assert "anna" in {result.schedule["d1"], result.schedule["d2"]}
    assert score(p, report).employee_requests == 100


def test_want_work_two_shifts_on_one_day():
    # "21 stycznia dwie zmiany pod rząd": both shifts of that day go to Anna (no rest rule switched on).
    people = [employee("anna"), employee("ola")]
    slots = [slot("am", day(0)), slot("pm", day(0), "14:00", "22:00")]
    requests = [Request("wish", "anna", "want_work", dates=frozenset({day(0)}), shifts_per_day=2)]
    p = problem(people, slots, requests=requests)
    result, report = solved(p)
    assert (result.schedule["am"], result.schedule["pm"]) == ("anna", "anna")
    assert score(p, report).employee_requests == 100


@pytest.mark.parametrize("by_manager", [False, True])
def test_want_work_on_specific_shift_counts_only_that_shift(by_manager):
    slots = week(days=1)
    request = Request(
        "wish",
        "anna",
        "want_work",
        dates=frozenset({day(0)}),
        shift_type="afternoon",
        by_manager=by_manager,
    )
    p = problem([employee("anna"), employee("ola")], slots, requests=[request])
    wrong = validate(p, {"m0.0": "anna", "a0.0": "ola"})
    right = validate(p, {"m0.0": "ola", "a0.0": "anna"})
    assert next(r.degree for r in wrong.requests if r.request_id == "wish") == 1
    assert next(r.degree for r in right.requests if r.request_id == "wish") == 0
    result, _ = solved(p)
    assert result.schedule["a0.0"] == "anna"


def test_weekly_personal_hours_reset_on_monday_and_include_published_week_hours():
    # At the start of this period Anna already has eight published hours from Monday.
    start, end = shift_bounds(MON, time(6), time(14))
    external = ExternalShift("anna", MON, start, end)
    slots = [slot("tue", day(1)), slot("next_mon", day(7))]
    cap = Request("cap", "anna", "hours_limit", max_hours=8, weekly_hours=True, by_manager=True)
    p = problem(
        [employee("anna"), employee("ewa")],
        slots,
        requests=[cap],
        external_shifts=[external],
        pinned={"next_mon": "anna"},
    )
    result, report = solved(p)
    assert result.schedule == {"tue": "ewa", "next_mon": "anna"}
    assert report.requests[0].degree == 0
    assert validate(p, {"tue": "anna", "next_mon": "anna"}).requests[0].degree == 0.5
    # An ordinary period cap keeps the original meaning.
    monthly = replace(p, requests=(replace(cap, weekly_hours=False),))
    assert validate(monthly, {"tue": "anna", "next_mon": "anna"}).requests[0].degree == 1


def test_daily_personal_hours_count_each_day_on_its_own():
    slots = [
        slot("mon_a", MON, "06:00", "12:00"),
        slot("mon_b", MON, "12:00", "18:00"),
        slot("tue", day(1), "06:00", "12:00"),
    ]
    cap = Request("cap", "anna", "hours_limit", max_hours=6, daily_hours=True, by_manager=True)
    p = problem([employee("anna"), employee("ewa")], slots, requests=[cap])
    windows = cap.hour_windows(p)
    assert [(start, end) for start, end, _ in windows] == [(MON, MON), (day(1), day(1))]
    # Twelve hours on Monday break the daily limit, although the period total (twelve) would be allowed per day.
    assert validate(p, {"mon_a": "anna", "mon_b": "anna", "tue": "ewa"}).requests[0].degree > 0
    assert validate(p, {"mon_a": "anna", "mon_b": "ewa", "tue": "anna"}).requests[0].degree == 0
    result, report = solved(p)
    assert report.requests[0].degree == 0
    assert [result.schedule["mon_a"], result.schedule["mon_b"]].count("anna") <= 1


def test_together_requires_identical_shift_even_when_opening_and_closing_overlap():
    slots = [
        slot("opening", MON, "07:00", "15:00", position=BAKER),
        slot("closing", MON, "14:00", "22:00", position=BAKER),
        slot("counter", MON, "14:00", "22:00"),
    ]
    pair = Request("pair", "roza", "prefer_person", subject_employee="jan", by_manager=True)
    p = problem(
        [employee("roza", positions=(BAKER,)), employee("ewa", positions=(BAKER,)), employee("jan")],
        slots,
        requests=[pair],
        pinned={"counter": "jan"},
    )
    result, report = solved(p)
    assert result.schedule["closing"] == "roza" and report.requests[0].degree == 0
    overlap = {"opening": "roza", "closing": "ewa", "counter": "jan"}
    assert validate(p, overlap).requests[0].degree == 1
    assert validate(replace(p, requests=(replace(pair, type="avoid_person"),)), overlap).requests[0].degree == 1


def test_avoiding_a_person_on_one_shift_type_counts_only_that_shift():
    """ "Nie stawiajcie mnie z Zuzanną na zamknięciu": together in the morning is fine, together at closing is not."""
    slots = [
        slot("mon_open_a", MON, "06:00", "14:00", shift_type="open"),
        slot("mon_open_b", MON, "06:00", "14:00", shift_type="open"),
        slot("tue_close_a", day(1), "14:00", "22:00", shift_type="close", closing=True),
        slot("tue_close_b", day(1), "14:00", "22:00", shift_type="close", closing=True),
    ]
    apart = Request("apart", "natalia", "avoid_person", subject_employee="zuzanna", shift_type="close")
    people = [employee("natalia"), employee("zuzanna"), employee("ewa")]
    p = problem(people, slots, requests=[apart])
    morning_together = {
        "mon_open_a": "natalia",
        "mon_open_b": "zuzanna",
        "tue_close_a": "natalia",
        "tue_close_b": "ewa",
    }
    assert validate(p, morning_together).requests[0].degree == 0
    closing_together = {**morning_together, "tue_close_b": "zuzanna", "mon_open_b": "ewa"}
    assert validate(p, closing_together).requests[0].degree == 1
    result, report = solved(p)
    assert report.requests[0].degree == 0
    assert {result.schedule["tue_close_a"], result.schedule["tue_close_b"]} != {"natalia", "zuzanna"}


def test_shifts_limit_counts_shifts_of_one_type_in_each_week():
    """ "Mogę brać nocki, ale nie więcej niż trzy w tygodniu": a fourth night in a week breaks it, mornings do not."""
    nights = [slot(f"night{n}", day(n), "22:00", "06:00", shift_type="night") for n in range(5)]
    mornings = [slot(f"morning{n}", day(n), "06:00", "14:00", shift_type="morning") for n in range(5)]
    cap = Request("cap", "roman", "shifts_limit", max_shifts=3, shift_type="night", weekly_hours=True)
    p = problem([employee("roman"), employee("ewa")], nights + mornings, requests=[cap])
    assert [(start, end) for start, end, _ in cap.shift_windows(p)] == [(MON, day(6))]
    four = {f"night{n}": "roman" for n in range(4)} | {"night4": "ewa"}
    four |= {f"morning{n}": "ewa" if n < 4 else "roman" for n in range(5)}
    assert validate(p, four).requests[0].degree == pytest.approx(1 / 3)
    three = {**four, "night3": "ewa", "morning3": "roman"}
    assert validate(p, three).requests[0].degree == 0
    # Roman likes nights and Ewa does not: without the limit he takes every night, with it three of them.
    likes = Request("likes", "roman", "shift_type", level="mile_widziane", shift_type="night")
    dislikes = Request("dislikes", "ewa", "shift_type", level="mile_widziane", shift_type="night", avoid=True)
    eager = replace(p, requests=(replace(cap, level="bardzo_wazne"), likes, dislikes))
    for q, nights_of_roman in ((eager, 3), (replace(eager, requests=(likes, dislikes)), 5)):
        result, _ = solved(q, workers=1)  # one worker: the same search every run
        schedule = [result.schedule[f"night{n}"] for n in range(5)]
        assert result.status == SolveStatus.OPTIMAL and schedule.count("roman") == nights_of_roman, (result, schedule)


def test_a_week_with_its_own_limit_is_left_out_of_the_general_one():
    """ "Najwyżej 2 zmiany w tygodniu, ale w drugim nawet 4": until 25.12.2026 both counted, so 2 won everywhere."""
    slots = [slot(f"s{n}", day(n)) for n in range(14) if n % 7 < 5]
    second = frozenset(day(n) for n in range(7, 14))
    general = Request("general", "roman", "shifts_limit", level="bardzo_wazne", max_shifts=2, weekly_hours=True)
    own = replace(general, id="own", max_shifts=4, dates=second)
    works = Request("works", "roman", "want_work", level="mile_widziane", dates=frozenset(day(n) for n in range(14)))
    people = [employee("roman"), employee("ewa")]
    p = problem(people, slots, start=MON, end=day(13), requests=with_exceptions([general, own, works]))
    assert [start for start, _, _ in p.requests[0].shift_windows(p)] == [MON]
    assert [start for start, _, _ in p.requests[1].shift_windows(p)] == [day(7)]
    result, report = solved(p, workers=1)
    of_roman = [sum(result.schedule[s.id] == "roman" for s in slots if (s.date in second) == late) for late in (0, 1)]
    assert of_roman == [2, 4] and [r.degree for r in report.requests[:2]] == [0, 0]


def test_what_makes_an_exception_to_a_limit():
    week = frozenset(day(n) for n in range(7))
    general = Request("general", "roman", "shifts_limit", max_shifts=3, weekly_hours=True)
    own = Request("own", "roman", "shifts_limit", max_shifts=5, weekly_hours=True, dates=week)

    def excepted(*others, base=general):
        return with_exceptions([base, *others])[0].excepted

    assert excepted(own) == week
    assert excepted(replace(own, weekly_hours=False)) == week  # one number for the days of that week together
    assert excepted(own, base=replace(general, dates=week | {day(n) for n in range(7, 28)})) == week
    for other in (
        replace(own, employee="ewa"),
        replace(own, type=RequestType.HOURS_LIMIT, max_hours=40.0),
        replace(own, shift_type="night"),
        replace(own, by_manager=True),
        replace(own, weekly_hours=False, daily_hours=True),
        replace(own, dates=frozenset()),
    ):
        assert not excepted(other), other
    assert not excepted(own, base=replace(general, weekly_hours=False))  # a number for the whole period stays
    # Only a week whose every day has its own number is left out.
    p = problem([employee("roman")], [slot("s", MON)], start=MON, end=day(6))
    assert not with_exceptions([general, own])[0].windows(p)
    assert with_exceptions([general, replace(own, dates=week - {MON})])[0].windows(p) == [(MON, day(6))]


def test_shifts_limit_without_a_shift_type_counts_every_shift_and_shifts_elsewhere():
    slots = [slot(f"s{n}", day(n)) for n in range(3)]
    cap = Request("cap", "roman", "shifts_limit", max_shifts=1)
    p = problem([employee("roman"), employee("ewa")], slots, requests=[cap])
    assert validate(p, {"s0": "roman", "s1": "roman", "s2": "ewa"}).requests[0].degree == 1
    assert validate(p, {"s0": "roman", "s1": "ewa", "s2": "ewa"}).requests[0].degree == 0


# ----------------------------------------------------------------- hours target ("chcę wyrobić 30 godzin")


def test_hours_target_counts_too_few_and_too_many_hours_in_each_week():
    """Piotr, 26.11: "w pierwszym tygodniu chcę wyrobić 30 godzin, a w drugim 10". Here with 8-hour shifts: 24 h
    in the first week and 8 h in the second; fewer or more hours both break the wish."""
    slots = [slot(f"s{n}", day(n)) for n in range(14)]
    week_one, week_two = {day(n) for n in range(7)}, {day(n) for n in range(7, 14)}
    first = Request("first", "ola", "hours_target", target_hours=24, weekly_hours=True, dates=week_one)
    second = Request("second", "ola", "hours_target", target_hours=8, weekly_hours=True, dates=week_two)
    p = problem([employee("ola"), employee("ewa")], slots, requests=[first, second])
    assert first.target_windows(p) == [(MON, day(6), 24 * 60, 0)]
    assert second.target_windows(p) == [(day(7), day(13), 8 * 60, 0)]
    everything_to_ewa = {f"s{n}": "ewa" for n in range(14)}
    three_and_one = everything_to_ewa | {"s0": "ola", "s1": "ola", "s2": "ola", "s9": "ola"}
    assert [r.degree for r in validate(p, three_and_one).requests] == [0, 0]
    four_and_three = three_and_one | {"s3": "ola", "s10": "ola", "s11": "ola"}
    assert [r.degree for r in validate(p, four_and_three).requests] == [pytest.approx(1 / 3), 1]
    assert [r.degree for r in validate(p, everything_to_ewa).requests] == [1, 1]
    result, report = solved(p, workers=1)
    assert result.status == SolveStatus.OPTIMAL
    ola = [n for n in range(14) if result.schedule[f"s{n}"] == "ola"]
    assert (sum(n < 7 for n in ola), sum(n >= 7 for n in ola)) == (3, 1), ola
    assert [r.degree for r in report.requests] == [0, 0]


def test_hours_target_puts_the_hours_on_the_preferred_days_when_it_can():
    """ "…najlepiej pod koniec tygodnia": the hours come first, the days second."""
    slots = [slot(f"s{n}", day(n)) for n in range(7)]
    late = frozenset(day(n) for n in (3, 4, 5, 6))  # Thursday to Sunday
    wish = Request("wish", "ola", "hours_target", target_hours=24, weekly_hours=True, preferred_dates=late)
    p = problem([employee("ola"), employee("ewa")], slots, requests=[wish])
    early = {f"s{n}": "ola" if n < 3 else "ewa" for n in range(7)}
    assert validate(p, early).requests[0].degree == pytest.approx(0.2)  # the hours are right, the days are not
    result, report = solved(p, workers=1)
    ola = [n for n in range(7) if result.schedule[f"s{n}"] == "ola"]
    assert len(ola) == 3 and set(ola) <= {3, 4, 5, 6}, ola
    assert report.requests[0].degree == 0
    # Ola cannot work Thursday to Saturday: the hours still come, on the days left.
    cannot = [Availability("ola", day(n), AvailabilityState.CANNOT) for n in (3, 4, 5)]
    result, report = solved(replace(p, availability=tuple(cannot)), workers=1)
    assert sum(result.schedule[f"s{n}"] == "ola" for n in range(7)) == 3
    assert report.requests[0].degree == pytest.approx(0.2 * 2 / 3)


def test_hours_target_in_a_week_cut_by_the_period_counts_its_days_there_and_shifts_elsewhere():
    """A week of which only Wednesday to Sunday are in the period carries 5/7 of the target; a shift in another
    location that week counts, one before the period does not (that period kept its own part of the week)."""
    slots = [slot(f"s{n}", day(n)) for n in range(2, 7)]
    wish = Request("wish", "ola", "hours_target", target_hours=35, weekly_hours=True)
    elsewhere = [
        ExternalShift("ola", day(n), *shift_bounds(day(n), time(6), time(14)), label="Dworcowa") for n in (0, 3)
    ]
    p = problem([employee("ola"), employee("ewa")], slots, requests=[wish], external_shifts=elsewhere)
    assert wish.target_windows(p) == [(day(2), day(6), 25 * 60, 8 * 60)]
    result, report = solved(p, workers=1)
    assert sum(result.schedule[f"s{n}"] == "ola" for n in (2, 4, 5, 6)) == 2 and result.schedule["s3"] == "ewa"
    assert report.requests[0].degree == pytest.approx(1 / 25)  # 24 h of 25: as near as 8-hour shifts get


def test_hours_target_at_least_counts_only_the_missing_hours():
    """ "Co najmniej 16 godzin w tygodniu": more hours are fine, fewer are not."""
    slots = [slot(f"s{n}", day(n)) for n in range(7)]
    wish = Request("wish", "ola", "hours_target", target_hours=16, weekly_hours=True, at_least=True)
    about = replace(wish, at_least=False)
    p = problem([employee("ola"), employee("ewa")], slots, requests=[wish, about])
    five = {f"s{n}": "ola" if n < 5 else "ewa" for n in range(7)}
    assert [r.degree for r in validate(p, five).requests] == [0, 1]
    one = {f"s{n}": "ola" if n == 0 else "ewa" for n in range(7)}
    assert [r.degree for r in validate(p, one).requests] == [0.5, 0.5]
    # Ewa cannot work five of the days: Ola takes them, and only the "about" wish is broken.
    cannot = [Availability("ewa", day(n), AvailabilityState.CANNOT) for n in range(5)]
    _result, report = solved(replace(p, availability=tuple(cannot), requests=(wish,)), workers=1)
    assert report.hours["ola"] >= 40 and report.requests[0].degree == 0
