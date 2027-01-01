"""Which shifts an unmet request is about (`shifts_against`, docs/plan.md section 106). No database needed."""

from dataclasses import replace
from datetime import date, time, timedelta
from random import Random

import pytest

from engine.problem import ExternalShift, Request, RequestType, shift_bounds
from engine.validator import ShiftsAgainst, shifts_against, validate
from tests.engine.factory import BAKER, LOC, SALES, employee, problem, slot

MON = date(2026, 11, 2)  # a Monday


def day(n: int) -> date:
    return MON + timedelta(days=n)


def against(p, schedule) -> list[ShiftsAgainst]:
    found = shifts_against(p, schedule, [r.id for r in p.requests])
    return [found[r.id] for r in p.requests]


def test_shifts_that_are_not_as_asked_are_named_one_by_one():
    slots = [slot(f"m{n}", day(n), shift_type="morning") for n in range(3)]
    slots.append(slot("a3", day(3), "14:00", "22:00", shift_type="afternoon"))
    not_mornings = Request("r1", "ewa", RequestType.SHIFT_TYPE, shift_type="morning", avoid=True)
    free = Request("r2", "ewa", RequestType.DAYS_OFF, dates=frozenset({day(1), day(3)}))
    p = problem([employee("ewa"), employee("jan")], slots, requests=[not_mornings, free])

    schedule = {"m0": "ewa", "m1": "ewa", "m2": "jan", "a3": "ewa"}

    assert against(p, schedule) == [ShiftsAgainst(("m0", "m1")), ShiftsAgainst(("m1", "a3"))]


def test_a_limit_names_the_shifts_that_add_up_and_says_so():
    slots = [slot(f"s{n}", day(n)) for n in range(14)]
    weekly = Request("r1", "ewa", RequestType.SHIFTS_LIMIT, max_shifts=2, weekly_hours=True)
    none = Request("r2", "ewa", RequestType.SHIFTS_LIMIT, max_shifts=0, dates=frozenset({day(7)}))
    p = problem([employee("ewa"), employee("jan")], slots, requests=[weekly, none])

    schedule = {s.id: "ewa" if s.id in ("s0", "s2", "s4", "s7", "s8") else "jan" for s in slots}

    # Only the week over the limit; a shift on a day that should have none is wrong by itself.
    assert against(p, schedule) == [ShiftsAgainst(("s0", "s2", "s4"), together=True), ShiftsAgainst(("s7",))]


def test_something_missing_has_no_shifts():
    slots = [slot(f"s{n}", day(n)) for n in range(5)]
    more = Request("r1", "ewa", RequestType.HOURS_TARGET, target_hours=40)
    work = Request("r2", "ewa", RequestType.WANT_WORK, dates=frozenset({day(4)}))
    p = problem([employee("ewa"), employee("jan")], slots, requests=[more, work])
    schedule = {s.id: "ewa" if s.id == "s0" else "jan" for s in slots}

    assert all(r.degree > 0 for r in validate(p, schedule).requests)
    assert against(p, schedule) == [ShiftsAgainst(), ShiftsAgainst()]


TYPES = [
    lambda r: {"type": RequestType.AVOID_PERSON, "subject_employee": "jan", "same_day": r.random() < 0.5},
    lambda r: {"type": RequestType.PREFER_PERSON, "subject_employee": "jan", "closing": r.random() < 0.3},
    lambda r: {"type": RequestType.SHIFT_TYPE, "shift_type": "morning", "avoid": r.random() < 0.5},
    lambda r: {"type": RequestType.POSITION, "positions": frozenset({BAKER}), "avoid": r.random() < 0.5},
    lambda r: {"type": RequestType.LOCATION, "locations": frozenset({LOC}), "avoid": True},
    lambda r: {"type": RequestType.TIME_OF_DAY, "from_time": time(10), "to_time": time(20), "avoid": r.random() < 0.5},
    lambda r: {"type": RequestType.SHIFT_LENGTH, "min_shift_hours": r.choice((6, 9))},
    lambda r: {"type": RequestType.NOT_ALONE},
    lambda r: {"type": RequestType.HOURS_LIMIT, "max_hours": r.choice((0, 16, 24)), "weekly_hours": r.random() < 0.5},
    lambda r: {"type": RequestType.SHIFTS_LIMIT, "max_shifts": r.choice((0, 1, 2)), "weekly_hours": r.random() < 0.5},
    lambda r: {"type": RequestType.DAYS_OFF, "dates": frozenset(map(day, r.sample(range(14), 4)))},
    lambda r: {"type": RequestType.DAYS_OFF, "dates": frozenset(map(day, r.sample(range(14), 4))), "min_days": 2},
    lambda r: {"type": RequestType.DAYS_IN_ROW, "max_in_row": r.choice((1, 2))},
    lambda r: {"type": RequestType.DAYS_OFF_IN_ROW, "free_in_row": r.choice((2, 4)), "weekly_hours": r.random() < 0.5},
    lambda r: {"type": RequestType.REST_AFTER, "shift_type": "afternoon", "days_after": r.choice((1, 2))},
    lambda r: {"type": RequestType.FREE_WEEKENDS, "free_weekends": r.choice((1, 2))},
    lambda r: {"type": RequestType.SAME_SHIFT_TYPE},
]


@pytest.mark.parametrize("seed", range(40))
def test_the_named_shifts_are_exactly_what_breaks_the_request(seed):
    """Whatever the request: no shifts are named when it is kept, and without the named ones it is kept."""
    random = Random(seed)
    slots = [
        made
        for n in range(14)
        for made in (
            slot(f"m{n}", day(n), "06:00", "14:00", shift_type="morning"),
            slot(f"a{n}", day(n), "14:00", "22:00", shift_type="afternoon", closing=True),
            slot(f"b{n}", day(n), "06:00", "11:00", shift_type="morning", position=BAKER),
        )
    ]
    people = [employee(name, positions=(SALES, BAKER)) for name in ("ewa", "jan", "ola")]
    dates = random.choice((frozenset(), frozenset(map(day, range(3, 10)))))
    requests = [Request(f"r{i}", "ewa", **{"dates": dates, **make(random)}) for i, make in enumerate(TYPES)]
    p = problem(people, slots, requests=requests)
    schedule = {s.id: random.choice(("ewa", "ewa", "jan", "ola", None)) for s in slots}

    degrees = {r.request_id: r.degree for r in validate(p, schedule).requests if r.request_id}
    assert len(degrees) == len(requests)
    for request, found in zip(requests, against(p, schedule), strict=True):
        assert bool(found.slots) == (degrees[request.id] > 0), request
        assert all(schedule[key] == "ewa" for key in found.slots), request
        without = {key: None if key in found.slots else who for key, who in schedule.items()}
        alone = replace(p, requests=(request,))
        [left] = validate(alone, without).requests
        assert left.degree == 0, request


def test_shifts_elsewhere_count_but_are_not_named():
    """Somebody over the limit because of another location: only the shifts of this schedule can be shown."""
    hours = shift_bounds(day(1), time(6), time(14))
    limit = Request("r1", "ewa", RequestType.DAYS_IN_ROW, max_in_row=1)
    p = problem(
        [employee("ewa")],
        [slot("s0", day(0)), slot("s2", day(2))],
        requests=[limit],
        external_shifts=(ExternalShift("ewa", day(1), *hours, label="Rynek"),),
    )

    assert against(p, {"s0": "ewa", "s2": "ewa"}) == [ShiftsAgainst(("s2",))]
