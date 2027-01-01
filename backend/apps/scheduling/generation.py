"""Generating a schedule: asking for it (API), running it (worker) and saving the result as draft versions.

- `request_generation` checks the manager and the read-only mode, then saves one queued
  `GenerationRun` per location and defers its solver job in one transaction (no job without a run, no run
  without a job). Locations are independent, so each is arranged on its own.
- `run_generation` is what the worker does: build the `Problem`, solve it within the time limit, check the result
  with the independent validator and save one draft `ScheduleVersion` per location. A schedule that breaks a hard
  rule is never saved, nor is one built from people who have changed since (`_decided`: a shift handed over, a
  correction published). It is safe to run twice: only a queued run is started.
- `cancel_generation` stops a queued or running run when the manager asks: the run is marked cancelled at once,
  the worker's solver notices within about a second and nothing is saved.
- A `different` run ("Ułóż inaczej", docs/plan.md section 36) asks the solver to give at least `DIFFERENT_SHARE`
  of the person-shifts of each earlier version of the period (up to `COMPARED_VERSIONS`) to someone else, without more
  holes; the new draft's notes say how different it came out.
"""

from __future__ import annotations

import logging
import math
import threading
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from itertools import groupby

from django.conf import settings
from django.db import connection, transaction
from django.db.models import Max, Q
from django.utils import timezone
from ninja.errors import HttpError

from apps.core import memory
from apps.core.alerts import alert
from apps.scheduling.models import MOVED, Assignment, GenerationRun, SchedulePeriod, ScheduleVersion, Shift
from apps.scheduling.problem_builder import BuildError, BuiltProblem, build_problem
from apps.staffing.models import MAIN_SET, EmployeeProfile
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Company
from engine.flex import Flex, longest_allowed
from engine.problem import AvailabilityState, Problem
from engine.rules_catalog import RULES_BY_CODE
from engine.scoring import Scores, score
from engine.validator import validate

logger = logging.getLogger(__name__)

ACTIVE = (GenerationRun.Status.QUEUED, GenerationRun.Status.RUNNING)
# A run still "running" after this long lost its worker (restart, crash); queued ones wait longer for a worker.
STALE_RUNNING_AFTER = timedelta(minutes=10)
STALE_QUEUED_AFTER = timedelta(minutes=30)

INTERNAL_ERROR = "Nie udało się ułożyć grafiku z powodu błędu programu. Spróbuj ponownie za chwilę."
INVALID_RESULT = (
    "Ułożony grafik nie przeszedł końcowego sprawdzenia reguł, więc nie został zapisany. "
    "To błąd programu, nie ustawień. Spróbuj ponownie."
)
NO_SLOTS = "W tym okresie nie ma żadnych zmian do obsadzenia. Ustaw obsadę w ustawieniach lokalu."
TOO_BIG = (
    "Na ułożenie tego grafiku zabrakło pamięci na serwerze, więc nic się nie zapisało. Spróbuj ułożyć krótszy okres. "
    "Jeśli to nie pomoże, napisz do zespołu Grafikomatu."
)
STALE = "Układanie grafiku zostało przerwane. Spróbuj ponownie."
SOMEBODY_LEFT = "W czasie układania ktoś usunął z lokalu osobę z tego grafiku. Ułóż grafik jeszcze raz."
CHANGED_MEANWHILE = (
    "W czasie układania ktoś zmienił ten grafik, np. przejął zmianę. Nowy szkic by tego nie uwzględnił, więc nie "
    "został zapisany. Ułóż grafik jeszcze raz."
)
# "Ułóż inaczej": the share of person-shifts that should get someone else, compared with this many newest versions
# (more than one, so arranging differently again does not bring back the schedule from a moment ago).
DIFFERENT_SHARE = 0.3
COMPARED_VERSIONS = 100  # every version in practice; only a bound on the solver's work
ALREADY_FINISHED = "Układanie grafiku już się skończyło, więc nie ma czego anulować."


def request_generation(
    ctx: TenantContext, periods: Sequence[SchedulePeriod], *, different: bool = False, flex: dict | None = None
) -> list[GenerationRun]:
    """Queue one generation per period. Locations are independent: each is arranged on its own, with its own
    rules and weights ("arrange all" = one run per location).
    `different`: the result has to differ clearly from the period's latest versions ("Ułóż inaczej").
    `flex`: where the usual hours leave a place empty, hours may move within these limits ("Ułóż z widełkami")."""
    periods = list({p.pk: p for p in periods}.values())
    for period in periods:
        ctx.require_manager_of(period.location)
        if period.location.archived_at is not None:
            raise HttpError(409, f"Lokal {period.location.name} jest w archiwum. Przywróć go, żeby ułożyć grafik.")
    ctx.require_writable()

    with transaction.atomic():
        # The company row serialises generations of one company (the "already running" check).
        Company.objects.select_for_update(no_key=True).get(pk=ctx.company.pk)
        busy = ctx.qs(GenerationRun).filter(status__in=ACTIVE, periods__in=periods).exists()
        if busy:
            raise HttpError(409, "Grafik dla tego okresu już się układa. Poczekaj na wynik.")

        from apps.scheduling.tasks import solve_schedule  # tasks import this module

        runs = []
        for period in periods:
            run = GenerationRun.objects.create(
                company=ctx.company, location=period.location, requested_by=ctx.user, different=different, flex=flex
            )
            run.periods.set([period])
            solve_schedule.defer(run_id=str(run.pk))
            runs.append(run)
    return runs


def cancel_generation(ctx: TenantContext, run: GenerationRun) -> GenerationRun:
    """Stop a queued or running generation. Nothing is saved."""
    for period in run.periods.select_related("location"):
        ctx.require_manager_of(period.location)
    ctx.require_writable()
    with transaction.atomic():
        run = ctx.qs(GenerationRun).select_for_update().get(pk=run.pk)
        if run.status not in ACTIVE:
            raise HttpError(409, ALREADY_FINISHED)
        run.status = GenerationRun.Status.CANCELLED
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "finished_at"])
    return run


def _cancelled(run_id) -> bool:
    return GenerationRun.objects.filter(pk=run_id, status=GenerationRun.Status.CANCELLED).exists()  # by run id


def _stop_check(run_id):
    """What the solver asks about once a second, mostly from its helper thread. That thread gets its own
    database connection, closed after every question so none is left open when the search ends."""
    caller = threading.get_ident()

    def should_stop() -> bool:
        try:
            return _cancelled(run_id)
        finally:
            if threading.get_ident() != caller:
                connection.close()

    return should_stop


class _MemoryLimit:
    """Stops the search before the process outgrows `SOLVER_MEMORY_LIMIT_MB`: one schedule that is too big fails with a
    clear message instead of taking the memory of the website and the database. Asked together with `_stop_check`."""

    def __init__(self, should_stop) -> None:
        self.should_stop = should_stop
        self.exceeded_at: int | None = None

    def __call__(self) -> bool:
        limit, used = settings.SOLVER_MEMORY_LIMIT_MB, memory.used_mb()
        if limit and used is not None and used > limit:
            self.exceeded_at = used
            return True
        return self.should_stop()


def _still_active(run: GenerationRun) -> bool:
    """Lock the run and say whether its outcome may still be written (False once it was cancelled or ended)."""
    status = GenerationRun.objects.select_for_update().filter(pk=run.pk).values_list("status", flat=True).first()
    return status in ACTIVE


def _fail(run: GenerationRun, message: str, solver_status: str = "") -> GenerationRun:
    with transaction.atomic():
        if not _still_active(run):
            run.refresh_from_db()
            return run
        run.status = GenerationRun.Status.FAILED
        run.error = message
        run.solver_status = solver_status
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "error", "solver_status", "finished_at", "time_ms"])
    return run


def run_generation(
    run_id,
    *,
    time_limit_s: float | None = None,
    workers: int | None = None,
    today: date | None = None,
    should_stop=None,
) -> GenerationRun:
    """Solve a queued run and save its draft versions. Does nothing for a run that is not queued."""
    with transaction.atomic():
        run = GenerationRun.objects.select_for_update().filter(pk=run_id).first()
        if run is None or run.status != GenerationRun.Status.QUEUED:
            return run
        run.status = GenerationRun.Status.RUNNING
        run.started_at = timezone.now()
        run.save(update_fields=["status", "started_at"])

    from engine.solver import SolveStatus, solve

    started = timezone.now()
    stop = _MemoryLimit(should_stop or _stop_check(run.pk))
    try:
        periods = list(run.periods.select_related("location"))
        decided = _decided(periods)
        built = build_problem(periods, today=today)
        if not built.problem.slots:
            return _fail(run, NO_SLOTS)
        run.facts = _facts(periods, built)
        run.save(update_fields=["facts"])
        earlier = _earlier_versions(periods) if run.different else {}
        result = solve(
            built.problem,
            time_limit_s=time_limit_s or settings.SOLVER_TIME_LIMIT_S,
            workers=workers or settings.SOLVER_WORKERS,
            should_stop=stop,
            diversity_from=[schedule for versions in earlier.values() for _, schedule in versions],
            min_difference=DIFFERENT_SHARE,
            flex=Flex(**run.flex) if run.flex else None,
        )
        run.time_ms = result.time_ms
        if result.status == SolveStatus.STOPPED and stop.exceeded_at is not None:
            limit = settings.SOLVER_MEMORY_LIMIT_MB
            logger.error("generation run %s stopped at %s MB (limit %s MB)", run.pk, stop.exceeded_at, limit)
            run = _fail(run, TOO_BIG)
            alert("solver-memory", f"Układanie grafiku przerwane: przekroczony limit pamięci {limit} MB.")
            return run
        if result.status == SolveStatus.STOPPED:
            run.refresh_from_db()
            return run
        if not result.has_schedule:
            return _fail(run, "\n".join(result.messages), result.status)
        whole, built = built.problem, built.with_sets(result.sets)
        usual, built = built.problem, built.with_hours(result.moved)
        report = validate(built.problem, result.schedule)
        if not report.ok:
            logger.error(
                "generation run %s: solver result breaks hard rules: %s",
                run.pk,
                "; ".join(v.message for v in report.hard[:20]),
            )
            return _fail(run, INVALID_RESULT, result.status)
        with transaction.atomic():
            if not _still_active(run):  # cancelled while the result was being checked
                run.refresh_from_db()
                return run
            for period in periods:  # also numbers versions one at a time
                SchedulePeriod.objects.select_for_update(no_key=True).filter(pk=period.pk).first()
            if _decided(periods) != decided:
                raise BuildError(CHANGED_MEANWHILE)
            if _somebody_left(built, result.schedule):
                raise BuildError(SOMEBODY_LEFT)
            locations = {period.pk: str(period.location_id) for period in periods}
            notes = {
                pk: _difference_notes(
                    whole,
                    versions,
                    result.schedule,
                    result.sets,
                    score(built.problem, report, location=locations[pk]),
                )
                for pk, versions in earlier.items()
            }
            for period in periods:
                used = _spare_set_notes({**built.settled_sets, **result.sets}, locations[period.pk])
                by_manager = sorted(day for (place, day) in built.chosen_sets if place == locations[period.pk])
                if by_manager:
                    days = ", ".join(f"{day:%d.%m}" for day in by_manager)
                    used.append(f"Zestaw zmian wybrany w ustawieniach lokalu: {days}.")
                if run.flex:
                    used += _flex_notes(usual, built.problem, result, locations[period.pk], Flex(**run.flex))
                notes[period.pk] = [*notes.get(period.pk, []), *used]
            _save_versions(run, built, result.schedule, report, notes, result.moved)
            run.status = GenerationRun.Status.SUCCEEDED
            run.solver_status = result.status
            run.finished_at = timezone.now()
            run.save(update_fields=["status", "solver_status", "finished_at", "time_ms"])
        return run
    except BuildError as exc:
        return _fail(run, str(exc))
    except Exception:
        logger.exception("generation run %s failed", run.pk)
        run.time_ms = round((timezone.now() - started).total_seconds() * 1000)
        return _fail(run, INTERNAL_ERROR)


def _facts(periods: Sequence[SchedulePeriod], built: BuiltProblem) -> dict[str, int]:
    """What the manager may know while the schedule is being arranged (docs/plan.md section 106): numbers of the very
    problem the solver gets, never progress, which the solver cannot tell."""
    from apps.availability.models import AvailabilitySubmission

    problem = built.with_sets({}).problem  # the main sets: which spare one will be used is not known yet
    locations = {str(period.location_id) for period in periods}
    people = [e.id for e in problem.employees if e.available and any(e.works_in(place) for place in locations)]
    answered = AvailabilitySubmission.objects.for_company(periods[0].company_id).filter(
        period__in=periods, employee__in=people
    )
    return {
        "shifts": sum(not problem.has_passed(slot) and slot.id not in problem.pinned for slot in problem.slots),
        "people": len(people),
        "answered": answered.values("employee").distinct().count(),
        "rules": len(problem.rules),
    }


def _decided(periods: Sequence[SchedulePeriod]) -> list[tuple]:
    """What the new schedule is built around: the people of the published version, who is pinned or put there anyway in
    the newest one, and the hours written by hand in both. Handing a shift over, changing its hours or publishing goes
    on while a schedule is being arranged, so this is read before building the problem and again (periods locked)
    before saving the result."""
    versions = ScheduleVersion.objects.filter(period__in=periods)  # the run's own periods
    newest = versions.order_by("period_id", "-number").distinct("period_id").values("pk")
    rows = Assignment.objects.filter(
        Q(shift__version__in=versions.filter(status=ScheduleVersion.Status.PUBLISHED))
        | Q(Q(pinned=True) | Q(forced=True), shift__version__in=newest)
    )
    current = Q(version__in=newest) | Q(version__in=versions.filter(status=ScheduleVersion.Status.PUBLISHED))
    by_hand = Shift.objects.filter(current, own_hours=True)
    return [
        *sorted(rows.values_list("shift", "employee", "pinned", "forced"), key=str),
        *sorted(by_hand.values_list("pk", "start_at", "end_at"), key=str),
    ]


def _somebody_left(built: BuiltProblem, schedule) -> bool:
    """Somebody the new schedule gives a shift ahead has been removed from that location while it was being arranged
    ("Usuń z lokalu" holds the same periods, so it is either seen here or sees the saved draft)."""
    now = timezone.now()
    gives = {(schedule.get(s.id), s.location) for s in built.problem.slots if s.start_utc > now}
    people = {
        str(p.pk): p
        for p in EmployeeProfile.objects.filter(pk__in={e for e, _ in gives if e}).prefetch_related("extra_locations")
    }
    for employee, location in gives:
        if employee is None or not built.problem.employee_by_id[employee].works_in(location):
            continue  # an empty place, or somebody lent there by the manager
        person = people.get(employee)
        if person is None or person.removed_at or location not in {str(pk) for pk in person.location_ids()}:
            return True
    return False


def _earlier_versions(periods: Sequence[SchedulePeriod]) -> dict:
    """Period id -> its versions (newest first, at most COMPARED_VERSIONS) with their schedules (slot key -> employee
    id or None). All of them, so that clicking "Ułóż inaczej" again and again keeps giving new schedules."""
    earlier = {}
    for period in periods:
        versions = list(
            ScheduleVersion.objects.for_company(period.company_id)
            .filter(period=period)
            .order_by("-number")[:COMPARED_VERSIONS]
        )
        schedules: dict = {version.pk: {} for version in versions}
        rows = Assignment.objects.for_company(period.company_id).filter(shift__version__in=versions)
        for version_id, key, employee in rows.values_list("shift__version", "shift__slot_key", "employee"):
            schedules[version_id][key] = str(employee) if employee else None
        if versions:
            earlier[period.pk] = [(version, schedules[version.pk]) for version in versions]
    return earlier


def _difference_notes(problem: Problem, versions, schedule, sets, scores: Scores) -> list[str]:
    """What "Ułóż inaczej" achieved (`problem` has all the sets of shifts, `sets` are the chosen ones): compared
    with the version the manager saw, then with the older ones, and the
    scores that came out lower than in the version the manager saw (difference goes before rules and requests)."""
    from engine.solver import changed_shifts

    version, before = versions[0]
    changed, total = changed_shifts(problem, before, schedule, sets)
    if total == 0:
        return [
            f"Ułożony inaczej niż wersja {version.number}, ale nie było czego zmienić: wszystkie obsadzone zmiany "
            "są przypięte albo minęły."
        ]
    note = f"Ułożony inaczej niż wersja {version.number}: inne osoby na {changed} z {total} {_shifts_of(total)}."
    reached = changed >= math.ceil(DIFFERENT_SHARE * total)
    older = []
    for other, shifts in versions[1:]:
        other_changed, other_total = changed_shifts(problem, shifts, schedule, sets)
        if other_total:
            older.append((other_changed / other_total, other.number, other_changed, other_total))
    if older:
        _share, number, least, out_of = min(older)
        if least >= math.ceil(DIFFERENT_SHARE * out_of):
            note += " Od starszych wersji też różni się co najmniej co trzecią zmianą."
        else:
            reached = False
            note += f" Od wersji {number} różni się mniej: inne osoby na {least} z {out_of} {_shifts_of(out_of)}."
    if not reached:
        note += " Bardziej się nie dało przy tych dyspozycjach i zasadach bez zostawiania zmian bez obsady."
    lower = [
        f"{label} {_percent(getattr(scores, key))} zamiast {_percent(before)}"
        for key, label in (("manager_rules", "zasady kierownika"), ("employee_requests", "prośby pracowników"))
        if (before := (version.scores or {}).get(key)) is not None and round(getattr(scores, key), 1) < round(before, 1)
    ]
    if lower:
        note += f" Słabiej niż w wersji {version.number}: {', '.join(lower)}."
    return [note]


def _spare_set_notes(sets: Mapping[tuple[str, date], int], location_id: str) -> list[str]:
    """Which days use a spare set of shifts instead of the main one, a sentence for each set."""
    days: dict[int, list[date]] = defaultdict(list)
    for (location, day), number in sets.items():
        if location == location_id and number != MAIN_SET:
            days[number].append(day)
    return [
        f"Zestaw zapasowy {number - 1} zamiast głównego: {', '.join(f'{day:%d.%m}' for day in sorted(dates))}."
        for number, dates in sorted(days.items())
    ]


def _flex_notes(usual: Problem, problem: Problem, result, location_id: str, flex: Flex) -> list[str]:
    """What "Ułóż z widełkami" did in a location: which shifts got other hours and why. Without names: a note stays
    with the version after the person's account is gone."""
    before = {s.id: s for s in usual.slots}
    moved = sorted((s for s in problem.slots if s.id in result.moved and s.location == location_id), key=_when)
    if not result.usual_holes:
        return ["Widełki nie były potrzebne: zwykłe godziny obsadzają wszystkie zmiany."]
    # Why a longer shift was not tried, when places are still empty: a "no exceptions" rule wins over the limit.
    cap = longest_allowed(usual, location_id, flex)
    capped = (
        [
            f"Widełki: zmiana po przesunięciu może mieć najwyżej {_hours(cap)}, bo tyle pozwala zasada "
            f"„{RULES_BY_CODE['max_hours_per_day'].label}”, a jest „bez wyjątków”."
        ]
        if result.holes and cap < flex.longest
        else []
    )
    if not moved:
        return [
            "Widełki nie pomogły: w tych granicach nie znalazło się przesunięcie godzin, które obsadzi brakujące "
            "zmiany.",
            *capped,
        ]
    notes = [
        f"Ułożony z widełkami: zmian bez obsady jest {result.holes}, a przy zwykłych godzinach {result.usual_holes}."
    ]
    for day, slots in groupby(moved, key=lambda s: s.date):
        parts = []
        for slot in slots:
            name = slot.shift_name or "Zmiana"
            position = problem.position_names.get(slot.position, "")
            usual_hours = _span(before[slot.id].start, before[slot.id].end)
            part = f"{name}{f' ({position})' if position else ''} {_span(slot.start, slot.end)} zamiast {usual_hours}"
            parts.append(part + _why(usual, before[slot.id], result.schedule.get(slot.id)))
        notes.append(f"Inne godziny {day:%d.%m}: {'; '.join(dict.fromkeys(parts))}.")
    return notes + capped


def _hours(minutes: int) -> str:
    return f"{minutes / 60:g}".replace(".", ",") + " godz."


def _when(slot) -> tuple:
    return (slot.date, slot.start, slot.position, slot.id)


def _span(start: datetime, end: datetime) -> str:
    return f"{start:%-H:%M}–{end:%-H:%M}"


def _why(usual: Problem, slot, employee_id: str | None) -> str:
    """The person's hours of that day, when they are why the usual hours of the place were not for them."""
    entry = usual.availability_by_key.get((employee_id, slot.date)) if employee_id else None
    if entry is None or not entry.has_hours or usual.availability_for(employee_id, slot) != AvailabilityState.CANNOT:
        return ""
    if entry.from_time_2 is not None:
        return ", bo osoba z tej zmiany może tego dnia tylko w wybranych godzinach"
    if entry.from_time and entry.to_time:
        return f", bo osoba z tej zmiany może tego dnia tylko {entry.from_time:%-H:%M}–{entry.to_time:%-H:%M}"
    if entry.from_time:
        return f", bo osoba z tej zmiany może tego dnia dopiero od {entry.from_time:%-H:%M}"
    return f", bo osoba z tej zmiany może tego dnia tylko do {entry.to_time:%-H:%M}"


def _percent(value: float) -> str:
    """Like the screen: one decimal at most, a decimal comma ("81,6 %", "90 %")."""
    return f"{round(value, 1):g}".replace(".", ",") + " %"


def _shifts_of(count: int) -> str:
    """After "z <count>": "z 1 zmiany", "z 2 zmian"."""
    return "zmiany" if count == 1 else "zmian"


def _save_versions(
    run: GenerationRun, built: BuiltProblem, schedule, report, extra_notes: dict | None = None, moved=()
) -> list[ScheduleVersion]:
    problem = built.problem
    people = problem.employee_by_id
    versions = []
    for period in built.periods:
        location_id = str(period.location_id)
        last = ScheduleVersion.objects.for_company(period.company_id).filter(period=period).aggregate(n=Max("number"))
        scores = score(problem, report, location=location_id)
        version = ScheduleVersion.objects.create(
            company_id=period.company_id,
            period=period,
            number=(last["n"] or 0) + 1,
            created_by=run.requested_by,
            from_run=run,
            scores={**scores.as_dict(), "notes": [*built.notes, *(extra_notes or {}).get(period.pk, [])]},
            is_complete=scores.is_complete,
        )
        slots = [s for s in problem.slots if s.location == location_id]
        if here := sorted(s.id for s in slots if s.id in moved):
            version.scores = {**version.scores, MOVED: here}
            version.save(update_fields=["scores"])
        shifts = Shift.objects.bulk_create(
            Shift(
                company_id=period.company_id,
                version=version,
                location_id=location_id,
                date=slot.date,
                shift_type_id=built.sources[slot.id].shift_type_id,
                position_id=built.sources[slot.id].position_id,
                start_at=slot.start,
                end_at=slot.end,
                slot_key=slot.id,
                needs_experienced=slot.needs_experienced,
                own_hours=built.sources[slot.id].own_hours,
            )
            for slot in slots
        )
        Assignment.objects.bulk_create(
            Assignment(
                company_id=period.company_id,
                shift=shift,
                employee_id=schedule.get(shift.slot_key),
                pinned=shift.slot_key in problem.pinned,
                forced=shift.slot_key in problem.forced
                and schedule.get(shift.slot_key) == problem.forced[shift.slot_key],
                borrowed=schedule.get(shift.slot_key) is not None
                and not people[schedule[shift.slot_key]].works_in(location_id),
            )
            for shift in shifts
        )
        # Older drafts become history: arranging again replaces them (pins were carried over by the builder).
        ScheduleVersion.objects.for_company(period.company_id).filter(
            period=period, status=ScheduleVersion.Status.DRAFT, number__lt=version.number
        ).update(status=ScheduleVersion.Status.SUPERSEDED)
        if period.status == SchedulePeriod.Status.COLLECTING:
            period.status = SchedulePeriod.Status.DRAFT
            period.save(update_fields=["status"])
        versions.append(version)
    return versions


def fail_stale_runs(now=None) -> int:
    """Runs whose worker vanished would be "in progress" forever; mark them failed and give the generation back."""
    now = now or timezone.now()
    stale = GenerationRun.objects.filter(  # all companies: a housekeeping job
        status=GenerationRun.Status.RUNNING, started_at__lt=now - STALE_RUNNING_AFTER
    ) | GenerationRun.objects.filter(status=GenerationRun.Status.QUEUED, created_at__lt=now - STALE_QUEUED_AFTER)
    count = 0
    for run_id in stale.values_list("pk", flat=True):
        with transaction.atomic():
            run = GenerationRun.objects.select_for_update().get(pk=run_id)
            if run.status in ACTIVE:
                _fail(run, STALE)
                count += 1
    return count
