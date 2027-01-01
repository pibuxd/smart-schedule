"""Quick explanations for one slot of a schedule, and who else could take it. Pure Python, no solver.

For every person with the slot's position the validator checks the schedule as if that person took the slot
(about 5 ms per check on a month of one location). What changes is the explanation:

- hard problems that would appear ("nie mogę", another shift at that time, the labour code, a "no exceptions"
  rule): the person cannot take the slot;
- soft costs: their calendar wish for that day, rules they would break, their hours against the target;
- the three scores of the whole schedule after the change, so the manager sees what a swap costs.

The same answer serves "why is this slot empty / why this person" and the list of people in the manual editor.
A deeper analysis (re-running the solver with the slot forced) is left for later, on demand (spec, Generator g).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, replace

from engine.problem import AvailabilityState, Problem, Schedule, period_hours
from engine.rules_catalog import RULES_BY_CODE
from engine.scoring import Scores, points_for_breaches, score
from engine.validator import FORCEABLE, Code, ValidationReport, Violation, validate

WISH_WORDS = {
    AvailabilityState.PREFER: "chętnie pracuje tego dnia",
    AvailabilityState.NEUTRAL: "ma dyspozycję „mogę”",
    AvailabilityState.CANNOT: "ma tego dnia zaznaczone „nie mogę”",
}

# Why someone cannot take a slot, in words for the summary of an empty slot.
_BLOCK_WORDS = {
    Code.CANNOT: "zaznaczone „nie mogę”",
    Code.ONE_SHIFT: "dyspozycja „albo”: już ma zmianę tego dnia",
    Code.OVERLAP: "inna zmiana w tym czasie",
    Code.EXPERIENCE: "obsada wymaga tu doświadczonej osoby",
    Code.RULE: "zasada „bez wyjątków”",
    Code.FROZEN: "ten dzień już minął",
}

# At most this many soft notes per person (the list must stay readable).
MAX_NOTES = 3

_EPS = 1e-6


@dataclass(frozen=True)
class Candidate:
    employee: str
    name: str
    current: bool  # works this slot now
    blocked: tuple[str, ...]  # hard problems if they take it (empty: they can)
    block_code: Code | None  # the kind of the first hard problem
    can_force: bool  # blocked, but only by problems the manager may overrule ("Wpisz mimo to")
    notes: tuple[str, ...]  # soft costs: rules they would break
    wish: AvailabilityState  # their calendar mark for this slot
    hours: float  # their hours in this schedule if they take the slot
    # Both for this period: a part of the month has a part of the month's hours.
    target_hours: float | None
    max_hours: float | None
    scores: Scores  # the location's scores if they take the slot
    clash: bool = False  # one of the hard problems: another shift at the same time

    @property
    def possible(self) -> bool:
        return not self.blocked


@dataclass(frozen=True)
class SlotExplanation:
    slot: str
    employee: str | None
    summary: str
    reasons: tuple[str, ...]
    candidates: tuple[Candidate, ...]  # the current person first, then those who can, then those who cannot


def _few(n: int) -> bool:
    return 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14


def _people(n: int) -> str:
    if n == 1:
        return "1 osoba"
    return f"{n} {'osoby' if _few(n) else 'osób'}"


def _can(n: int) -> str:
    """Before `_people`: "może 1 osoba", "mogą 2 osoby", "może 5 osób"."""
    return "mogą" if _few(n) else "może"


def _hours(value: float) -> str:
    return f"{value:g}".replace(".", ",")


def without_pin(problem: Problem, slot_id: str) -> Problem:
    """A manual change moves the pin to the new person, so a pinned slot does not block the candidates."""
    if slot_id not in problem.pinned:
        return problem
    return replace(problem, pinned={k: v for k, v in problem.pinned.items() if k != slot_id})


def explain_slot(
    problem: Problem, schedule: Schedule, slot_id: str, base: ValidationReport | None = None
) -> SlotExplanation:
    """Why `slot_id` has its person (or nobody), and what every person with its position would change."""
    slot = problem.slot_by_id[slot_id]
    problem = without_pin(problem, slot_id)
    base = base or validate(problem, schedule)
    current = schedule.get(slot_id)

    candidates = []
    alternatives = {}
    breaches = {}  # employee -> points for two shifts in one day, which hardly show in the percentages
    for employee in problem.employees:
        if slot.position not in employee.positions:
            continue
        is_current = employee.id == current
        if not employee.available and not is_current:
            continue
        if is_current:
            report = base
            hard = [v for v in base.hard if slot_id in v.slots and v.employee in (None, employee.id)]
            notes = tuple(
                v.message for m in base.rules for v in m.violations if v.employee == employee.id and slot_id in v.slots
            )
        else:
            changed = dict(schedule)
            changed[slot_id] = employee.id
            report = validate(problem, changed)
            gained = {slot_id: employee.id}
            hard = added_violations(base, report, gained) + new_waived_violations(base, report, gained)
            notes = (
                *new_soft_violations(base, report, employee.id),
                *_worse_wishes(problem, base, report, employee.id),
            )
            if not hard and current is not None:
                alternatives[employee.id] = report
        breaches[employee.id] = points_for_breaches(problem, report, slot.location)
        candidates.append(
            Candidate(
                employee=employee.id,
                name=employee.name,
                current=is_current,
                blocked=tuple(v.message for v in hard),
                block_code=hard[0].code if hard else None,
                clash=any(v.code == Code.OVERLAP for v in hard),
                can_force=bool(hard) and not is_current and all(v.code in FORCEABLE for v in hard),
                notes=notes[:MAX_NOTES],
                wish=problem.availability_for(employee.id, slot),
                hours=round(report.hours.get(employee.id, 0.0), 2),
                target_hours=period_hours(problem.target_hours(employee)),
                max_hours=period_hours(problem.max_hours(employee)),
                scores=score(problem, report, location=slot.location),
            )
        )

    def order(c: Candidate):
        wish_rank = {
            AvailabilityState.PREFER: 0,
            AvailabilityState.NEUTRAL: 1,
            AvailabilityState.CANNOT: 3,
        }[c.wish]
        cost = breaches[c.employee] - c.scores.manager_rules
        return (not c.current, bool(c.blocked), c.scores.holes, cost, wish_rank, c.name)

    candidates.sort(key=order)
    return SlotExplanation(
        slot=slot_id,
        employee=current,
        summary=_summary(problem, slot_id, current, candidates, base),
        reasons=_assignment_reasons(problem, schedule, slot_id, base, candidates, alternatives) if current else (),
        candidates=tuple(candidates),
    )


def _worse_wishes(problem: Problem, base: ValidationReport, after: ValidationReport, employee: str) -> list[str]:
    """The person's own requests, and the manager's instructions about them, that a change makes worse."""
    before = {m.request_id: m.degree for m in base.requests if m.request_id}
    summaries = {r.id: (r.summary, r.by_manager) for r in problem.requests}
    worse = []
    for m in after.requests:
        if m.employee != employee or not m.request_id or m.degree <= before.get(m.request_id, 0.0) + _EPS:
            continue
        summary, by_manager = summaries[m.request_id]
        if summary:
            worse.append(f"Gorzej {'spełnione polecenie' if by_manager else 'spełniona prośba'}: „{summary}”")
    return worse


def _assignment_reasons(problem, schedule, slot_id, base, candidates, alternatives) -> tuple[str, ...]:
    """Explain a one-slot comparison on the displayed schedule, without guessing how the solver broke a tie."""
    current = next((c for c in candidates if c.current), None)
    if current is None:
        return ()
    other = next((c for c in candidates if c.employee in alternatives), None)
    after = alternatives[other.employee] if other else validate(problem, {**schedule, slot_id: None})
    comparison = f"Gdy zmianę przejmie {other.name}," if other else "Gdy to miejsce zostanie puste,"
    reasons = []
    baseline = {m.request_id: m.degree for m in base.requests if m.request_id}
    requests = {r.id: r for r in problem.requests}
    for measure in after.requests:
        if measure.request_id and measure.degree > baseline.get(measure.request_id, 1.0) + 1e-9:
            req = requests[measure.request_id]
            if req.summary:
                kind = "polecenie kierownika" if req.by_manager else "prośbę pracownika"
                reasons.append(f"{comparison} grafik gorzej spełnia {kind} „{req.summary}”.")
    before = {(m.location, m.code): m.degree for m in base.rules}
    for rule in after.rules:
        if rule.degree > before.get((rule.location, rule.code), 1.0) + 1e-9:
            reasons.append(f"{comparison} grafik gorzej spełnia zasadę „{RULES_BY_CODE[rule.code].label}”.")
    if other:
        if (other.scores.manager_rules, other.scores.employee_requests) == (
            current.scores.manager_rules,
            current.scores.employee_requests,
        ):
            reasons.append(f"{other.name} też może wziąć tę zmianę. Oceny zasad i próśb byłyby takie same.")
        else:
            reasons.append(
                f"{comparison} ocena zasad wyniosłaby {_hours(other.scores.manager_rules)}% "
                f"(obecnie {_hours(current.scores.manager_rules)}%), a próśb {_hours(other.scores.employee_requests)}% "
                f"(obecnie {_hours(current.scores.employee_requests)}%)."
            )
    else:
        blocks = Counter(_BLOCK_WORDS.get(c.block_code, "inne ograniczenie") for c in candidates if not c.current)
        if blocks:
            reasons.append(
                "Pozostałe osoby z tym stanowiskiem: "
                + ", ".join(f"{why} ({_people(n)})" for why, n in blocks.most_common())
                + "."
            )
        else:
            reasons.append("Na liście kandydatów do tej zmiany tylko ta osoba ma wymagane stanowisko.")
    reasons = list(dict.fromkeys(reasons))
    return tuple([*reasons[:2], reasons[-1]] if len(reasons) > 3 else reasons)


def _summary(problem: Problem, slot_id: str, current: str | None, candidates: list[Candidate], base) -> str:
    slot = problem.slot_by_id[slot_id]
    position = problem.position_names.get(slot.position, "tym stanowisku")
    others = [c for c in candidates if not c.current]
    able = [c for c in others if c.possible]
    if current is None:
        if not others:
            return f"Nikt w tym lokalu nie pracuje na stanowisku {position}, więc nie było kogo wpisać."
        if not able:
            reasons: Counter[str] = Counter()
            for candidate in others:
                reasons[_BLOCK_WORDS.get(candidate.block_code, "inny powód")] += 1
            parts = [f"{words} ({_people(n)})" for words, n in reasons.most_common()]
            return "Nikt nie mógł wziąć tej zmiany. Powody: " + ", ".join(parts) + "."
        return (
            f"Tę zmianę {_can(len(able))} wziąć {_people(len(able))} z listy niżej, ale każda z nich jest potrzebna "
            "gdzie indziej albo złamałaby ważniejsze zasady. Możesz wpisać kogoś ręcznie."
        )
    person = next((c for c in candidates if c.current), None)
    if person is None:  # the person lost the position since; the validator reports it
        return "Osoba na tej zmianie nie pracuje już na tym stanowisku."
    text = f"{person.name} {WISH_WORDS[person.wish]}. W tym grafiku ma {_hours(person.hours)} h"
    if person.target_hours:
        text += f" (cel: {_hours(person.target_hours)} h)"
    text += "."
    if able:
        text += f" Zamiast tej osoby {_can(len(able))} pracować jeszcze {_people(len(able))}."
    else:
        text += " Nikt inny nie mógł wziąć tej zmiany."
    return text


def added_violations(base: ValidationReport, after: ValidationReport, gained: Mapping[str, str]) -> list[Violation]:
    """Hard problems that a change adds or makes worse. Their text does not tell: a shift taken off someone over the
    maximum turns "ma 48 h" into "ma 40 h", which is less of the same problem and no reason to refuse the change.
    `gained`: the slots that get a person, and who. What the manager overruled about them earlier does not cover the
    new shift; about anyone else it is not new when the override ends (the person left the forced shift)."""
    known: dict[tuple[str | None, str], float] = {}  # with the person: two people may have the same name
    for v in base.hard:  # two locations of a person may both object, each with its own limit
        known[v.employee, v.message] = max(v.excess, known.get((v.employee, v.message), 0.0))
    receivers = set(gained.values())
    ended = [v for v in base.waived if v.employee not in receivers and (v.employee or not v.slots)]
    before, now = _sizes([*base.hard, *ended]), _sizes(after.hard)

    def is_new(v: Violation) -> bool:
        if (v.employee, v.message) in known:
            return v.excess > known[v.employee, v.message] + _EPS
        if v.employee and v.slots:
            return _with_gained(v, gained)
        return not v.excess or _size(v, now) > _size(v, before) + _EPS

    return [v for v in after.hard if is_new(v)]


def new_waived_violations(
    base: ValidationReport, after: ValidationReport, gained: Mapping[str, str]
) -> list[Violation]:
    """Overruled hard problems that a change adds. An earlier override must not cover a later change silently:
    a problem that was not waived before or got bigger counts, and so does a problem about a person as a whole (e.g.
    hours over the maximum) when the change gives that person (`gained`) another shift."""
    known = {_key(v) for v in base.waived}
    receivers = set(gained.values())
    before, now = _sizes([*base.hard, *base.waived]), _sizes([*after.hard, *after.waived])

    def is_new(v: Violation) -> bool:
        if v.employee and v.slots:
            return _with_gained(v, gained) and _key(v) not in known
        if v.employee in receivers:
            return True
        return _size(v, now) > _size(v, before) + _EPS if v.excess else _key(v) not in known

    return [v for v in after.waived if is_new(v)]


def _with_gained(violation: Violation, gained: Mapping[str, str]) -> bool:
    """A problem about a person's shifts with one they have just got. Without one it is what was there before, or less:
    losing a shift never makes the days, weeks and rests of a person worse."""
    return any(gained.get(slot) == violation.employee for slot in violation.slots)


def _key(violation: Violation) -> tuple:
    return (violation.code, violation.rule_code, violation.employee, violation.location, violation.slots)


def _subjects(violation: Violation) -> list[tuple]:
    """What a problem is about whatever its numbers: a person, a whole shift (by each of its places, because a change
    may add or remove one) or the location."""
    about = [violation.employee] if violation.employee else violation.slots or [None]
    return [(violation.code, violation.rule_code, violation.location, subject) for subject in about]


def _sizes(violations: Iterable[Violation]) -> Counter:
    sizes: Counter = Counter()
    for violation in violations:
        for subject in _subjects(violation):
            sizes[subject] += violation.excess
    return sizes


def _size(violation: Violation, sizes: Counter) -> float:
    return max(sizes[subject] for subject in _subjects(violation))


def new_soft_violations(base: ValidationReport, after: ValidationReport, employee: str | None = None) -> list[str]:
    """Messages of soft rules that got worse (higher degree) after a change, optionally only about one person.
    A rule that got better (e.g. hours closer to the target) is not a cost, even if its message changed."""
    before = {(m.location, m.code): m.degree for m in base.rules}
    known = {v.message for m in base.rules for v in m.violations}
    return [
        v.message
        for m in after.rules
        if not m.hard and m.degree > before.get((m.location, m.code), 0.0) + 1e-9
        for v in m.violations
        if v.message not in known and (employee is None or v.employee in (None, employee))
    ]


# Ordinary rules that new hours of a shift are still asked about: how long the person rests and how long they work.
ASKED_ABOUT_HOURS = frozenset({"min_rest_between_shifts", "max_hours_per_day"})


def worse_for_shift(
    base: ValidationReport, after: ValidationReport, slot: str, codes: Collection[str] = ASKED_ABOUT_HOURS
) -> list[Violation]:
    """Breaches of ordinary rules (`codes`) by the shift `slot` that were not there before the change, or got bigger.
    One that is still there but smaller is no news: the change made it better."""

    def broken(report: ValidationReport) -> list[tuple[tuple, Violation]]:
        return [
            ((rule.location, rule.code, v.employee, v.slots), v)
            for rule in report.rules
            if not rule.hard and rule.code in codes
            for v in rule.violations
            if slot in v.slots
        ]

    before: dict[tuple, float] = {}
    for key, v in broken(base):
        before[key] = max(v.excess, before.get(key, 0.0))
    return [v for key, v in broken(after) if v.excess > before.get(key, 0.0) + _EPS]


def scores_after(
    problem: Problem, schedule: Schedule, changes: Mapping[str, str | None], location: str | None = None
) -> tuple[ValidationReport, Scores]:
    """Validate `schedule` with `changes` applied; for the manual-edit check."""
    changed = {**schedule, **changes}
    report = validate(problem, changed)
    return report, score(problem, report, location=location)
