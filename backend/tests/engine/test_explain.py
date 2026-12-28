"""Quick explanations of one slot and the list of people who could take it."""

from dataclasses import replace
from datetime import date, time, timedelta

import pytest

from engine.explain import added_violations, explain_slot, new_waived_violations
from engine.problem import Availability, AvailabilityState, Request, RuleConfig
from engine.validator import validate
from tests.engine.factory import BAKER, LOC, employee, problem, slot

MON = date(2026, 11, 2)
TUE = date(2026, 11, 3)


def by_id(explanation):
    return {c.employee: c for c in explanation.candidates}


def test_empty_slot_names_why_nobody_could_take_it():
    p = problem(
        [employee("anna"), employee("ewa"), employee("jan", positions=(BAKER,))],
        [slot("a", MON), slot("b", MON, "08:00", "16:00")],
        availability=(Availability("anna", MON, AvailabilityState.CANNOT),),
    )

    explanation = explain_slot(p, {"a": "ewa", "b": None}, "b")

    people = by_id(explanation)
    assert set(people) == {"anna", "ewa"}  # Jan bakes, he is not a candidate for the shop
    assert people["anna"].blocked and "nie mogę" in people["anna"].blocked[0]
    assert people["ewa"].blocked and "dwie zmiany" in people["ewa"].blocked[0]
    assert explanation.summary.startswith("Nikt nie mógł wziąć tej zmiany")
    assert "zaznaczone „nie mogę” (1 osoba)" in explanation.summary
    assert "inna zmiana w tym czasie (1 osoba)" in explanation.summary


def test_empty_slot_says_the_staffing_asks_for_an_experienced_person():
    p = problem([employee("anna"), employee("ewa", experience=1)], [replace(slot("a", MON), needs_experienced=True)])
    explanation = explain_slot(p, {"a": None}, "a")
    assert "obsada wymaga tu doświadczonej osoby (2 osoby)" in explanation.summary
    assert all("ma być doświadczona osoba" in c.blocked[0] for c in explanation.candidates)


def test_assigned_slot_lists_the_person_first_and_who_else_could_work():
    p = problem(
        [employee("anna", target_hours_month=40), employee("ewa"), employee("ola")],
        [slot("a", MON)],
        availability=(Availability("anna", MON, AvailabilityState.PREFER),),
        requests=(Request("off", "ola", "days_off", dates=frozenset({MON})),),
    )

    explanation = explain_slot(p, {"a": "anna"}, "a")

    first, *rest = explanation.candidates
    assert first.employee == "anna" and first.current and first.possible
    assert [c.employee for c in rest] == ["ewa", "ola"]
    assert rest[1].wish == AvailabilityState.NEUTRAL  # Ola asked in words for this day off
    assert rest[1].scores.employee_requests < first.scores.employee_requests
    assert "Anna chętnie pracuje tego dnia" in explanation.summary
    # One day of November: a thirtieth of the month's 40 hours, next to the hours of the same day.
    assert "W tym grafiku ma 8 h (cel: 1,3 h)" in explanation.summary and first.target_hours == 1.3
    assert "jeszcze 2 osoby" in explanation.summary


@pytest.mark.parametrize(
    ("n", "words"), [(1, "może wziąć 1 osoba"), (2, "mogą wziąć 2 osoby"), (5, "może wziąć 5 osób")]
)
def test_the_verb_agrees_with_the_number_of_people(n, words):
    p = problem([employee(f"e{i}") for i in range(n)], [slot("a", MON)])
    assert f"Tę zmianę {words} z listy niżej" in explain_slot(p, {"a": None}, "a").summary


def test_a_pinned_slot_does_not_block_other_people():
    p = problem([employee("anna"), employee("ewa")], [slot("a", MON)], pinned={"a": "anna"})

    explanation = explain_slot(p, {"a": "anna"}, "a")

    assert by_id(explanation)["ewa"].possible


def test_soft_rule_costs_are_shown_as_notes():
    p = problem(
        [employee("anna"), employee("ewa")],
        [slot("late", MON, "14:00", "22:00"), slot("early", TUE, "06:00", "14:00")],
        rules=(RuleConfig("min_rest_between_shifts", LOC, rank=1, params={"hours": 11}),),
    )

    explanation = explain_slot(p, {"late": "anna", "early": "ewa"}, "early")

    anna = by_id(explanation)["anna"]
    assert anna.possible
    assert anna.notes and "przerwy" in anna.notes[0]
    assert anna.scores.manager_rules < by_id(explanation)["ewa"].scores.manager_rules


def test_a_candidates_own_limit_is_shown_as_a_note():
    """27.12.2026: the assistant called a person over their own 8 hours a week "bez żadnych przeszkód"."""
    limit = Request("few", "ewa", "hours_limit", max_hours=8, summary="Najwyżej 8 h w tygodniu.")
    slots = [slot("a", MON), slot("b", MON + timedelta(days=1))]
    p = problem([employee("anna"), employee("ewa")], slots, requests=[limit])
    ewa = by_id(explain_slot(p, {"a": "ewa", "b": "anna"}, "b"))["ewa"]
    assert ewa.possible and ewa.notes == ("Gorzej spełniona prośba: „Najwyżej 8 h w tygodniu.”",)
    anna = by_id(explain_slot(p, {"a": "ewa", "b": None}, "b"))["anna"]
    assert anna.notes == ()


def test_inactive_people_are_left_out_unless_they_work_the_slot():
    p = problem([employee("anna", available=False), employee("ewa", available=False)], [slot("a", MON)])

    explanation = explain_slot(p, {"a": "anna"}, "a")

    assert [c.employee for c in explanation.candidates] == ["anna"]


def test_nobody_with_the_position():
    p = problem([employee("jan", positions=(BAKER,))], [slot("a", MON)], position_names={"sales": "Sprzedawca"})

    explanation = explain_slot(p, {}, "a")

    assert explanation.candidates == ()
    assert "Nikt w tym lokalu nie pracuje na stanowisku Sprzedawca" in explanation.summary


def test_empty_slot_names_the_albo_choice():
    entry = Availability(
        "anna",
        MON,
        AvailabilityState.NEUTRAL,
        from_time=time(6),
        to_time=time(10),
        from_time_2=time(16),
        to_time_2=time(22),
        one_shift=True,
    )
    p = problem(
        [employee("anna")], [slot("a", MON, "06:00", "10:00"), slot("b", MON, "16:00", "22:00")], availability=(entry,)
    )
    explanation = explain_slot(p, {"a": "anna", "b": None}, "b")
    assert "dyspozycja „albo”: już ma zmianę tego dnia (1 osoba)" in explanation.summary


def test_assigned_shift_explains_the_specific_instruction_and_equivalent_alternative():
    want = Request(
        "r", "anna", "want_work", dates=frozenset([MON]), by_manager=True, summary="Anna chce pracować w poniedziałek"
    )
    p = problem([employee("anna"), employee("ewa")], [slot("a", MON)], requests=[want])
    explanation = explain_slot(p, {"a": "anna"}, "a")
    assert any("Ewa" in line and want.summary in line for line in explanation.reasons)
    tie = explain_slot(replace(p, requests=()), {"a": "anna"}, "a")
    assert any("Ewa" in line and "takie same" in line for line in tie.reasons)


def messages(violations) -> set[str]:
    return {v.message for v in violations}


@pytest.mark.parametrize(
    ("code", "params"),
    [
        ("max_hours_per_day", {"max_hours": 8}),
        ("min_rest_between_shifts", {"hours": 11}),
        ("max_shifts_per_week", {"shifts": 1}),
        ("personal_max_hours", {"tolerance_pct": 0}),
    ],
)
@pytest.mark.parametrize("overruled", [False, True])
def test_a_problem_that_gets_smaller_is_not_a_new_one(code, params, overruled):
    """Anna has three shifts on one day; without the middle one the sentence is another one, but the day is better."""
    p = problem(
        [employee("anna", max_hours_month=6), employee("ewa")],
        [slot("m", MON, "06:00", "11:00"), slot("d", MON, "12:00", "17:00"), slot("e", MON, "18:00", "23:00")],
        rules=(RuleConfig(code, LOC, rank=1, hard=True, params=params),),
        forced={"m": "anna", "d": "anna", "e": "anna"} if overruled else {},
    )
    before = validate(p, {"m": "anna", "d": "anna", "e": "anna"})
    after = validate(p, {"m": "anna", "d": "ewa", "e": "anna"})

    def new(base, report, gained):
        return [*added_violations(base, report, gained), *new_waived_violations(base, report, gained)]

    assert before.waived if overruled else before.hard
    assert after.waived if overruled else after.hard
    assert new(before, after, {"d": "ewa"}) == []
    assert new(after, before, {"d": "anna"})  # a third shift that day is more of the problem


def test_two_locations_that_object_with_the_same_sentence_are_not_a_new_problem():
    """Both locations ask for a rest, one for 11 hours and the other for 9: the same sentence, two sizes."""
    p = problem(
        [employee("anna", extra_locations=frozenset({"loc-2"}))],
        [
            slot("a", MON, "14:00", "22:00"),
            slot("b", TUE, "06:00", "14:00"),
            slot("c", TUE + timedelta(days=3), location="loc-2"),
        ],
        rules=[
            RuleConfig("min_rest_between_shifts", place, rank=1, hard=True, params={"hours": hours})
            for place, hours in ((LOC, 11), ("loc-2", 9))
        ],
    )
    before = validate(p, {"a": "anna", "b": "anna", "c": "anna"})
    after = validate(p, {"a": "anna", "b": "anna"})
    assert len(before.hard) == 2 and len(messages(before.hard)) == 1
    assert added_violations(before, after, {}) == []


def test_a_shorter_shift_instead_of_a_longer_one_is_less_over_the_maximum():
    p = problem(
        [employee("anna", max_hours_month=6)],
        [slot("a", MON, "06:00", "14:00"), slot("b", TUE, "06:00", "14:00"), slot("c", TUE, "06:00", "12:00")],
        rules=(RuleConfig("personal_max_hours", LOC, rank=1, hard=True, params={"tolerance_pct": 0}),),
    )
    longer, shorter = validate(p, {"a": "anna", "b": "anna"}), validate(p, {"a": "anna", "c": "anna"})
    assert messages(longer.hard) != messages(shorter.hard)
    assert added_violations(longer, shorter, {"c": "anna"}) == []
    assert messages(added_violations(shorter, longer, {"b": "anna"})) == messages(longer.hard)


def test_moving_a_person_asks_only_about_the_day_they_go_to():
    """Monday had three shifts of Anna and keeps two: still too long, but the change makes it shorter."""
    p = problem(
        [employee("anna")],
        [
            *(slot(f"{n}", MON, f"{6 + 6 * n:02}:00", f"{11 + 6 * n:02}:00") for n in range(3)),
            slot("t", TUE, "06:00", "15:00"),
        ],
        rules=(RuleConfig("max_hours_per_day", LOC, rank=1, hard=True, params={"max_hours": 8}),),
    )
    before = validate(p, {"0": "anna", "1": "anna", "2": "anna"})
    after = validate(p, {"0": "anna", "2": "anna", "t": "anna"})
    assert len(after.hard) == 2
    assert [v.slots for v in added_violations(before, after, {"t": "anna"})] == [("t",)]


def test_the_target_of_hours_gets_worse_when_a_shift_is_taken_away():
    p = problem(
        [employee("anna", target_hours_month=48)],
        [slot(f"{day}", MON + timedelta(days=day)) for day in range(5)],
        rules=(RuleConfig("target_hours", LOC, rank=1, hard=True, params={}),),
        start=date(2026, 11, 1),
        end=date(2026, 11, 30),
    )
    five, four = (validate(p, {f"{day}": "anna" for day in range(n)}) for n in (5, 4))
    assert five.hard and messages(added_violations(five, four, {})) == messages(four.hard)
    assert added_violations(four, five, {"4": "anna"}) == []


def test_the_same_sentence_about_a_worse_problem_is_new():
    """ "… więcej niż 2 zmiany" says nothing about how many more."""
    p = problem(
        [employee("anna")],
        [slot(f"{day}", MON + timedelta(days=day)) for day in range(4)],
        rules=(RuleConfig("max_shifts_per_week", LOC, rank=1, hard=True, params={"shifts": 2}),),
    )
    three, four = (validate(p, {f"{day}": "anna" for day in range(n)}) for n in (3, 4))
    assert messages(three.hard) == messages(four.hard)
    assert added_violations(three, four, {"3": "anna"}) and not added_violations(four, three, {})


def test_two_people_with_the_same_name_do_not_hide_each_others_problems():
    """Nobody has typed their names yet, so the sentences about both are the same."""
    p = problem(
        [employee("x", name="Pracownik bez imienia"), employee("y", name="Pracownik bez imienia")],
        [slot(f"{who}{day}", MON + timedelta(days=day)) for who in "xy" for day in range(3)],
        rules=(RuleConfig("max_shifts_per_week", LOC, rank=1, hard=True, params={"shifts": 2}),),
    )
    one = {"x0": "x", "x1": "x", "x2": "x", "y0": "y", "y1": "y"}
    before, after = validate(p, one), validate(p, {**one, "y2": "y"})
    assert len(after.hard) == 2 and len(messages(after.hard)) == 1
    assert [v.employee for v in added_violations(before, after, {"y2": "y"})] == ["y"]


def test_a_place_left_empty_on_purpose_is_overruled():
    p = problem(
        [employee("anna")],
        [slot("a", MON, "14:00", "22:00", closing=True)],
        rules=(RuleConfig("min_position_on_closing", LOC, rank=1, hard=True, params={"position": BAKER}),),
    )
    assert validate(p, {}).hard
    left = validate(replace(p, forced={"a": None}), {})
    assert not left.hard and left.waived
