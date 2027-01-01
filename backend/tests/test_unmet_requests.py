"""The schedule card's unmet requests: the list is cut, the count is not, and the manager's instructions stay."""

from datetime import date
from types import SimpleNamespace
from uuid import uuid4

from apps.scheduling.api import UNMET_LISTED, _unmet_requests
from engine.problem import Request, RequestType
from engine.validator import validate
from tests.engine.factory import LOC, employee, problem, slot

DAY = date(2026, 11, 2)
IDS = [str(uuid4()) for _ in range(40)]


def _loaded(people: int, instructions: set[int]):
    """Everyone wanted this day off and everyone works."""
    requests = [
        Request(
            f"r{i}",
            IDS[i],
            RequestType.DAYS_OFF,
            dates=frozenset({DAY}),
            summary=f"Wolne {i}",
            by_manager=i in instructions,
            rank=99,  # an instruction far down the manager's list: it sorts after the employees' requests
        )
        for i in range(people)
    ]
    built = problem(
        [employee(IDS[i], name=f"Osoba {i}") for i in range(people)],
        [slot(f"s{i}", DAY) for i in range(people)],
        requests=requests,
    )
    schedule = {f"s{i}": IDS[i] for i in range(people)}
    return SimpleNamespace(problem=built, schedule=schedule, report=validate(built, schedule), location_id=LOC)


def test_the_count_covers_every_unmet_employee_request_and_instructions_are_never_cut():
    # 35 unmet: 34 employee requests and 1 manager instruction that sorts last.
    listed, count = _unmet_requests(_loaded(35, instructions={34}), {})
    assert count == 34
    assert len([r for r in listed if r.kind == "text"]) == UNMET_LISTED
    assert [r.text for r in listed if r.kind == "instruction"] == ["Wolne 34"]


def test_a_short_list_is_not_cut():
    shifts = {f"s{i}": uuid4() for i in range(3)}
    listed, count = _unmet_requests(_loaded(3, instructions=set()), shifts)
    assert count == 3
    assert sorted(r.text for r in listed) == ["Wolne 0", "Wolne 1", "Wolne 2"]
    # Each one leads to the person and to the shift that is not as asked.
    assert {(r.text, str(r.employee_id), *r.shift_ids, r.together) for r in listed} == {
        (f"Wolne {i}", IDS[i], shifts[f"s{i}"], False) for i in range(3)
    }
