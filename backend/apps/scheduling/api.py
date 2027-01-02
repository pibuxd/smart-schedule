"""Schedule periods and generating a schedule (the solver runs in the worker; the frontend polls the run)."""

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from django.http import HttpResponse
from django.utils import timezone
from django.utils.http import content_disposition_header
from ninja import Field, Router, Schema
from ninja.errors import HttpError
from ninja.responses import Status

from apps.core import xlsx
from apps.core.http import public_address
from apps.core.names import by_surname
from apps.core.schemas import DeletedOut, ErrorOut
from apps.scheduling import asking, periods
from apps.scheduling.editing import manual_changes_in
from apps.scheduling.generation import ACTIVE, cancel_generation, request_generation
from apps.scheduling.models import (
    MOVED,
    Assignment,
    AssignmentEvent,
    GenerationRun,
    SchedulePeriod,
    ScheduleVersion,
    Shift,
)
from apps.scheduling.periods import add_period, move_deadline
from apps.staffing.me import employee_context
from apps.staffing.models import EmployeeProfile, Position, ShiftType, works_in_q
from apps.staffing.shortage import ExperiencedShortOut, experienced_shortages
from apps.staffing.targets import hours_missing, job_hours
from apps.tenancy.context import context_for
from apps.tenancy.models import Location
from apps.worktime.schemas import ChangedFromOut, WaitingHoursOut, changed_from, report_out

router = Router(tags=["scheduling"])

# Longest period one generation covers (a month plus a few days of slack).

PeriodStatus = Literal["collecting", "draft", "published"]
RunStatus = Literal["queued", "running", "succeeded", "failed", "cancelled"]
SolverStatus = Literal["", "optimal", "feasible", "timeout_no_solution", "infeasible"]


class PeriodIn(Schema):
    start: date
    end: date
    # The day the manager will arrange the schedule = the last day to mark availability.
    # Left out: the location's default number of days before the start.
    availability_deadline: date | None = None


class PeriodUpdateIn(Schema):
    availability_deadline: date


class PeriodOut(Schema):
    id: UUID
    location_id: UUID
    start: date
    end: date
    status: PeriodStatus
    deadline: date
    # When the employees were last asked for their availability (None: not yet).
    availability_requested_at: datetime | None
    published_version_id: UUID | None
    latest_version_id: UUID | None
    latest_version_status: Literal["draft", "published", "superseded"] | None
    # A generation queued or running for this period (the screen keeps polling it after a reload).
    active_run_id: UUID | None
    # Manual changes in the newest version that arranging again would drop (they are not pinned).
    manual_changes: int
    # Active employees of the location who have not sent their availability ("Gotowe") for this period.
    missing_availability: int
    # Positions where one shift needs more experienced people than the location has (a warning before arranging).
    experienced_short: list[ExperiencedShortOut]


class AskAvailabilityIn(Schema):
    # True: remind only those who have not finished marking yet.
    only_missing: bool = False


class AskAvailabilityOut(Schema):
    period: PeriodOut
    notified: int


class FlexIn(Schema):
    """How far the hours of shifts may move, in minutes (`engine.flex.Flex`)."""

    minutes: int = Field(ge=30, le=240, multiple_of=30)
    shortest: int = Field(ge=60, le=720, multiple_of=30)
    longest: int = Field(ge=120, le=960, multiple_of=30)
    # A handover moves on every position at once; otherwise each position moves by itself.
    together: bool = False


class GenerateIn(Schema):
    # One period, or periods of several locations ("arrange all"): each location gets its own run.
    period_ids: list[UUID] = Field(min_length=1, max_length=50)
    # "Ułóż inaczej": the new schedule has to differ clearly from the period's latest versions.
    different: bool = False
    # "Ułóż z widełkami": where the usual hours leave a place empty, hours may move within these limits.
    flex: FlexIn | None = None


class ScoresOut(Schema):
    holes: int
    slots: int
    manager_rules: float
    employee_requests: float
    stability_changes: int
    hard_violations: int
    unmeasured_rules: int
    unscored_requests: int
    is_complete: bool
    is_valid: bool
    notes: list[str]
    # False: nothing was there to measure, so the percentage (100) says nothing.
    rules_measured: bool = True
    requests_measured: bool = True


class GeneratedVersionOut(Schema):
    id: UUID
    period_id: UUID
    location_id: UUID
    number: int
    is_complete: bool
    scores: ScoresOut


class RunFactsOut(Schema):
    """What is being arranged, for the screen that waits. Counted once, when the work started; not progress."""

    shifts: int  # to fill: ahead, without the pinned ones
    people: int  # who work in the location and are not switched off
    answered: int  # of them: sent their availability for this period
    rules: int  # the location's rules that count in this period


class GenerationRunOut(Schema):
    id: UUID
    status: RunStatus
    # Asked to differ clearly from the latest versions ("Ułóż inaczej").
    different: bool
    # Hours were allowed to move ("Ułóż z widełkami").
    flex: bool = False
    solver_status: SolverStatus
    period_ids: list[UUID]
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    time_ms: int | None
    # Polish text for the manager when the run failed (may have several lines).
    error: str
    versions: list[GeneratedVersionOut]
    # None while it waits in the queue (another schedule is being arranged first).
    facts: RunFactsOut | None = None


def _period_out(period: SchedulePeriod) -> PeriodOut:
    return _periods_out([period])[0]


def _periods_out(periods: Sequence[SchedulePeriod]) -> list[PeriodOut]:
    """Periods of one location, everything about them read at once: the list never gets shorter, and a weekly
    location has 52 of them after a year."""
    if not periods:
        return []
    company_id, location_id = periods[0].company_id, periods[0].location_id
    # Runs before versions: an arranging that ends between the two reads then shows as still going on (the screen
    # asks again when it ends), never as over with the schedule from before it, which nothing would correct.
    active = dict(
        GenerationRun.objects.for_company(company_id)
        .filter(status__in=ACTIVE, periods__in=periods)
        .order_by("created_at")
        .values_list("periods", "pk")
    )
    versions: dict[UUID, list] = defaultdict(list)
    for pk, period_id, status in (
        ScheduleVersion.objects.for_company(company_id)
        .filter(period__in=periods)
        .order_by("-number")
        .values_list("pk", "period_id", "status")
    ):
        versions[period_id].append((pk, status))
    manual = manual_changes_in([rows[0][0] for rows in versions.values()])
    missing = _missing_availability(company_id, location_id, periods)
    short = experienced_shortages(company_id, location_id, [(p.start, p.end) for p in periods])
    result = []
    for period, experienced_short in zip(periods, short, strict=True):
        rows = versions[period.pk]
        latest_id, latest_status = rows[0] if rows else (None, None)
        result.append(
            PeriodOut(
                id=period.id,
                location_id=period.location_id,
                start=period.start,
                end=period.end,
                status=period.status,
                deadline=period.deadline,
                availability_requested_at=period.availability_requested_at,
                published_version_id=next(
                    (pk for pk, status in rows if status == ScheduleVersion.Status.PUBLISHED), None
                ),
                latest_version_id=latest_id,
                latest_version_status=latest_status,
                active_run_id=active.get(period.pk),
                manual_changes=manual.get(latest_id, 0),
                missing_availability=missing[period.pk],
                experienced_short=experienced_short,
            )
        )
    return result


def _missing_availability(company_id, location_id, periods: Sequence[SchedulePeriod]) -> dict[UUID, int]:
    """period id -> how many active people of the location have not sent their availability for it."""
    from apps.availability.models import AvailabilitySubmission

    people = EmployeeProfile.objects.for_company(company_id).filter(works_in_q(location_id), is_active=True)
    done = Counter(
        AvailabilitySubmission.objects.for_company(company_id)
        .filter(period__in=periods, employee__in=people)
        .values_list("period_id", flat=True)
    )
    count = people.count()
    return {p.pk: count - done[p.pk] for p in periods}


def _run_out(run: GenerationRun) -> GenerationRunOut:
    versions = [
        GeneratedVersionOut(
            id=v.id,
            period_id=v.period_id,
            location_id=v.period.location_id,
            number=v.number,
            is_complete=v.is_complete,
            scores=ScoresOut(**{"notes": [], **v.scores}),
        )
        for v in run.versions.select_related("period").order_by("period__location__name")
    ]
    return GenerationRunOut(
        id=run.id,
        status=run.status,
        different=run.different,
        flex=run.flex is not None,
        solver_status=run.solver_status,
        period_ids=sorted(run.periods.values_list("id", flat=True), key=str),
        created_at=run.created_at,
        started_at=run.started_at,
        finished_at=run.finished_at,
        time_ms=run.time_ms,
        error=run.error,
        versions=versions,
        facts=RunFactsOut(**run.facts) if run.facts else None,
    )


@router.get("/locations/{location_id}/periods", response={200: list[PeriodOut], 403: ErrorOut, 404: ErrorOut})
def location_periods(request, location_id: UUID):
    ctx, location = context_for(request, Location, location_id)
    ctx.require_manager_of(location)
    return _periods_out(ctx.qs(SchedulePeriod).filter(location=location).select_related("location").order_by("-start"))


@router.post(
    "/locations/{location_id}/periods",
    response={201: PeriodOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def create_period(request, location_id: UUID, payload: PeriodIn):
    ctx, location = context_for(request, Location, location_id)
    ctx.require_manager_of(location)
    ctx.require_writable()
    period = add_period(ctx, location, payload.start, payload.end, payload.availability_deadline)
    return Status(201, _period_out(period))


@router.patch(
    "/periods/{uuid:period_id}",
    response={200: PeriodOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def update_period(request, period_id: UUID, payload: PeriodUpdateIn):
    """Move the availability deadline (the day the manager will arrange the schedule)."""
    ctx, period = context_for(request, SchedulePeriod, period_id)
    ctx.require_manager_of(period.location)
    ctx.require_writable()
    move_deadline(period, payload.availability_deadline)
    return _period_out(period)


@router.delete(
    "/periods/{uuid:period_id}",
    response={200: DeletedOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def delete_period(request, period_id: UUID):
    """Delete a period added by mistake (e.g. wrong dates), with its drafts. A period with a published schedule stays:
    employees see it and hours are counted from it. After "Usuń grafik" it can go, unless somebody worked by it.
    For 24 hours it can be restored (`POST /deletions/{id}/restore`)."""
    ctx, period = context_for(request, SchedulePeriod, period_id)
    ctx.require_manager_of(period.location)
    ctx.require_writable()
    return DeletedOut(deletion_id=periods.delete_period(period, ctx.user).pk)


@router.post(
    "/periods/{period_id}/ask-availability",
    response={200: AskAvailabilityOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def ask_for_availability(request, period_id: UUID, payload: AskAvailabilityIn):
    """ "Poproś o dyspozycje": an in-app notice with the period and the deadline for every active employee of the
    location (or only those who have not finished). Nothing is arranged automatically: the manager arranges the
    schedule when the deadline has passed or everyone has answered."""
    ctx, period = context_for(request, SchedulePeriod, period_id)
    ctx.require_manager_of(period.location)
    ctx.require_writable()
    notified = asking.ask(ctx, period, only_missing=payload.only_missing)
    period.refresh_from_db()
    return AskAvailabilityOut(period=_period_out(period), notified=notified)


@router.post(
    "/periods/generate",
    response={
        202: list[GenerationRunOut],
        402: ErrorOut,
        403: ErrorOut,
        404: ErrorOut,
        409: ErrorOut,
    },
)
def generate_schedule(request, payload: GenerateIn):
    """Start arranging schedules, one run per location. Answers at once; poll `GET /generation-runs/{id}`.
    With `different` each new schedule differs clearly from its period's latest versions ("Ułóż inaczej")."""
    ids = list(dict.fromkeys(payload.period_ids))
    ctx, first = context_for(request, SchedulePeriod, ids[0])
    periods = [first] + [ctx.get(SchedulePeriod, pk=pk) for pk in ids[1:]]
    flex = payload.flex.dict() if payload.flex else None
    if flex and payload.different:
        raise HttpError(400, "Wybierz jedno: „Ułóż inaczej” albo „Ułóż z widełkami”.")
    if flex and flex["shortest"] > flex["longest"]:
        raise HttpError(400, "Najkrótsza zmiana nie może być dłuższa niż najdłuższa.")
    runs = request_generation(ctx, periods, different=payload.different, flex=flex)
    return Status(202, [_run_out(run) for run in runs])


@router.get("/generation-runs/{run_id}", response={200: GenerationRunOut, 403: ErrorOut, 404: ErrorOut})
def generation_run(request, run_id: UUID):
    ctx, run = context_for(request, GenerationRun, run_id)
    for period in run.periods.select_related("location"):
        ctx.require_manager_of(period.location)
    return _run_out(run)


@router.post(
    "/generation-runs/{run_id}/cancel",
    response={200: GenerationRunOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def cancel_generation_run(request, run_id: UUID):
    """Stop arranging: nothing is saved, the earlier draft stays, and the generation is not counted."""
    ctx, run = context_for(request, GenerationRun, run_id)
    return _run_out(cancel_generation(ctx, run))


# --- The employee's "Mój grafik" -------------------------------------------------------------------------

# How far ahead "Mój grafik" lists shifts: every published one, up to a year ahead (a schedule published early for
# February must show in November; the notification about it opens this screen).
MY_SCHEDULE_DAYS = 366


class CoworkerOut(Schema):
    """Someone whose published shift in the same location overlaps mine: "Z Tobą" opens the whole list."""

    name: str
    position_name: str
    # Their planned hours, local wall clock ("10:00", "18:00").
    start_time: str
    end_time: str


class ShiftSupplementOut(Schema):
    """One supplement a shift of mine gets: for how many of its hours and how much."""

    name: str
    # The supplement's hours ("09:00", "10:30"); it counts for the part of the shift inside them.
    start_time: str
    end_time: str
    hours: float
    amount: float  # złoty before tax


class MyShiftOut(Schema):
    id: UUID  # the assignment
    date: date
    start_at: datetime
    end_at: datetime
    # Local wall-clock hours of the location, e.g. "06:00" and "14:00" (an overnight shift ends the next day).
    start_time: str
    end_time: str
    hours: float
    location_name: str
    position_name: str
    shift_type_name: str
    # True when the shift is in another location than my home one.
    away: bool
    # "Z Tobą": the names by surname, each once.
    coworkers: list[str]
    # The same people with their position and hours, earliest start first (one entry per shift).
    coworker_shifts: list[CoworkerOut] = Field(default_factory=list)
    # "Oddaj zmianę": my active offer of this shift (open = nobody yet, claimed = waiting for the manager).
    offer_id: UUID | None = None
    offer_status: Literal["open", "claimed"] | None = None
    # The location hands given-away shifts over without the manager ("Weź zmianę" moves it at once).
    handover_at_once: bool = False
    # The schedule's hours before they were changed (approved overtime or a shorter shift); None: as planned.
    changed_from: ChangedFromOut | None = None
    # My report of other hours, waiting for the manager.
    report: WaitingHoursOut | None = None
    # I may report other hours of this shift ("Zgłoś inne godziny"): published, at most 14 days back.
    can_report: bool = False
    # My rate on this shift's day (złoty an hour before tax) and the pay for its hours that count with supplements;
    # None without a rate. Not on the screen (it shows the month): for the assistant, to work out earnings.
    hourly_rate: float | None = None
    pay: float | None = None
    # The supplements in `pay`, each with the hours of this shift it counts for (not on the screen either).
    supplements: list[ShiftSupplementOut] = Field(default_factory=list)


class MonthHoursOut(Schema):
    month: str  # "2026-11"
    hours: float
    # Pay for the month's published shifts in złoty before tax (hours that count × the shift's rate on its day,
    # plus supplements; docs/plan.md section 35); None when none of them has a rate, so the screen shows no pay.
    pay: float | None = None
    # Of `pay`: the supplements (e.g. for nights).
    supplements_pay: float | None = None
    # Hours of the month on shifts without a rate (not in `pay`).
    unpriced_hours: float = 0


class PreparingOut(Schema):
    """A schedule of one of my locations that the manager has arranged but not published yet."""

    location_name: str
    start: date
    end: date


class DaysOut(Schema):
    start: date
    end: date


class MyScheduleOut(Schema):
    home_location_name: str
    # From now on: shifts that have not ended (with the hours that count).
    shifts: list[MyShiftOut]
    # My shifts that ended in the last 14 days, newest first (to report overtime after the fact).
    recent: list[MyShiftOut] = Field(default_factory=list)
    # Last day covered by a published schedule of my location (days off up to it are shown too); None = none.
    published_until: date | None = None
    # The days published schedules of my locations cover, joined (from today on): only there is a day without a
    # shift a day off; between them the schedule is not out yet (tests of PR #82, 26.11.2026).
    published: list["DaysOut"] = Field(default_factory=list)
    # Hours of published shifts in each month that the list touches (and the current month).
    months: list[MonthHoursOut]
    # Schedules still being arranged (a draft, not published): their shifts appear here only after publishing.
    preparing: list[PreparingOut] = Field(default_factory=list)


def _hours(shift: Shift) -> float:
    return round((shift.end_at - shift.start_at).total_seconds() / 3600, 2)


@router.get("/me/schedule", response={200: MyScheduleOut, 404: ErrorOut})
def my_schedule(request, company_id: UUID):
    """My published shifts from today on, who works with me, my shifts of the last two weeks, and my hours per month
    with the pay. Works in read-only mode."""
    from apps.pay.services import Pay, PayRules
    from apps.worktime.services import PAST_DAYS, pending_reports, worked_hours

    ctx, profile = employee_context(request, company_id)
    today = timezone.localdate()
    now = timezone.now()
    published = ctx.qs(Assignment).filter(employee=profile, shift__version__status=ScheduleVersion.Status.PUBLISHED)
    published = published.select_related("shift__location", "shift__position", "shift__shift_type", "shift__version")
    near = list(
        published.filter(
            shift__date__gte=today - timedelta(days=PAST_DAYS + 1),
            shift__date__lte=today + timedelta(days=MY_SCHEDULE_DAYS),
        ).order_by("shift__start_at")
    )
    worked = worked_hours(near)
    near_rules = PayRules(near)
    upcoming = [a for a in near if a.shift.end_at > now]
    recent = [a for a in reversed(near) if a.shift.end_at <= now and a.shift.date >= today - timedelta(days=PAST_DAYS)]
    waiting = pending_reports(near)

    others: dict = defaultdict(list)
    if upcoming:
        same_days = (
            ctx.qs(Assignment)
            .filter(
                shift__version__status=ScheduleVersion.Status.PUBLISHED,
                shift__date__in={a.shift.date for a in upcoming},
                shift__location__in={a.shift.location_id for a in upcoming},
                employee__isnull=False,
            )
            .exclude(employee=profile)
            .select_related("shift__position", "employee__membership__user")
        )
        for other in sorted(same_days, key=lambda o: by_surname(o.employee.membership.user)):
            others[(other.shift.location_id, other.shift.date)].append(other)

    from apps.marketplace.models import ShiftOffer
    from apps.marketplace.services import ACTIVE

    offers = {
        assignment_id: (pk, status)
        for pk, assignment_id, status in ctx.qs(ShiftOffer)
        .filter(assignment__in=[a.pk for a in upcoming], status__in=ACTIVE)
        .values_list("pk", "assignment_id", "status")
    }

    def shift_out(assignment: Assignment) -> MyShiftOut:
        shift = assignment.shift
        tz = ZoneInfo(shift.location.timezone)
        rate, shift_pay, counted = near_rules.rate(assignment), Pay(), worked[assignment.pk]
        near_rules.add(shift_pay, assignment, counted)
        parts = near_rules.supplement_parts(assignment, counted.start_at, counted.end_at, rate) if rate else []
        start, end = shift.start_at.astimezone(tz), shift.end_at.astimezone(tz)
        overlapping = [
            o
            for o in others[(shift.location_id, shift.date)]
            if o.shift.start_at < shift.end_at and o.shift.end_at > shift.start_at
        ]
        names = list(dict.fromkeys(o.employee.membership.user.full_name for o in overlapping))
        overlapping.sort(key=lambda o: o.shift.start_at)  # people with the same start stay in the order of surnames
        return MyShiftOut(
            id=assignment.id,
            date=shift.date,
            start_at=start,
            end_at=end,
            start_time=f"{start:%H:%M}",
            end_time=f"{end:%H:%M}",
            hours=_hours(shift),
            location_name=shift.location.name,
            position_name=shift.position.name,
            shift_type_name=shift.shift_type.name if shift.shift_type else "",
            away=shift.location_id != profile.home_location_id,
            coworkers=names,
            coworker_shifts=[
                CoworkerOut(
                    name=o.employee.membership.user.full_name,
                    position_name=o.shift.position.name,
                    start_time=f"{o.shift.start_at.astimezone(tz):%H:%M}",
                    end_time=f"{o.shift.end_at.astimezone(tz):%H:%M}",
                )
                for o in overlapping
            ],
            offer_id=offers.get(assignment.pk, (None, None))[0],
            offer_status=offers.get(assignment.pk, (None, None))[1],
            handover_at_once=shift.location.handover_without_approval,
            changed_from=changed_from(worked[assignment.pk], shift),
            report=report_out(waiting.get(assignment.pk), shift),
            can_report=shift.date >= today - timedelta(days=PAST_DAYS),
            hourly_rate=float(rate) if rate is not None else None,
            pay=shift_pay.amount,
            supplements=[
                ShiftSupplementOut(
                    name=supplement.name,
                    start_time=f"{supplement.start_time:%H:%M}",
                    end_time=f"{supplement.end_time:%H:%M}",
                    hours=round(seconds / 3600, 2),
                    amount=float(amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                )
                for supplement, seconds, amount in parts
            ],
        )

    shifts = [shift_out(a) for a in upcoming]
    past = [shift_out(a) for a in recent]
    # The months of "Minione zmiany" too: on the 1st, yesterday's corrected shift belongs to the previous month.
    months = sorted({today.strftime("%Y-%m")} | {s.date.strftime("%Y-%m") for s in [*shifts, *past]})
    totals = dict.fromkeys(months, 0.0)  # seconds, rounded once
    pay = {month: Pay() for month in months}
    first = date.fromisoformat(months[0] + "-01")
    in_months = list(published.filter(shift__date__gte=first))
    counted, rules = worked_hours(in_months), PayRules(in_months)
    for assignment in in_months:
        key = assignment.shift.date.strftime("%Y-%m")
        if key in totals:
            totals[key] += counted[assignment.pk].seconds
            rules.add(pay[key], assignment, counted[assignment.pk])
    horizon = today + timedelta(days=MY_SCHEDULE_DAYS)
    spans: list[list[date]] = []
    for start, end in (
        ctx.qs(SchedulePeriod)
        .filter(
            location_id__in=profile.location_ids(),
            status=SchedulePeriod.Status.PUBLISHED,  # not one with only started shifts left by "Usuń grafik"
            versions__status=ScheduleVersion.Status.PUBLISHED,
            end__gte=today,
            start__lte=horizon,
        )
        .values_list("start", "end")
        .distinct()
        .order_by("start")
    ):
        if spans and start <= spans[-1][1] + timedelta(days=1):
            spans[-1][1] = max(spans[-1][1], end)
        else:
            spans.append([start, end])
    published_until = min(spans[-1][1], horizon) if spans else None
    preparing = (
        ctx.qs(SchedulePeriod)
        .filter(
            location_id__in=profile.location_ids(),
            status=SchedulePeriod.Status.DRAFT,
            end__gte=today,
            start__lte=today + timedelta(days=MY_SCHEDULE_DAYS),
        )
        .select_related("location")
        .order_by("start", "location__name")
    )
    return MyScheduleOut(
        home_location_name=profile.home_location.name,
        shifts=shifts,
        recent=past,
        published_until=published_until,
        published=[DaysOut(start=start, end=min(end, horizon)) for start, end in spans],
        months=[
            MonthHoursOut(
                month=m,
                hours=round(h / 3600, 2),
                pay=pay[m].amount,
                supplements_pay=pay[m].supplements,
                unpriced_hours=pay[m].unpriced_hours,
            )
            for m, h in totals.items()
        ],
        preparing=[PreparingOut(location_name=p.location.name, start=p.start, end=p.end) for p in preparing],
    )


# --- The manager's schedule: a version, explanations, manual changes, publishing ----------------------------

VersionStatus = Literal["draft", "published", "superseded"]
Wish = Literal["cannot", "neutral", "prefer"]


class VersionShiftOut(Schema):
    id: UUID  # the shift (slot)
    date: date
    start_time: str
    end_time: str
    hours: float
    shift_type_id: UUID | None  # empty when the shift type was deleted later
    shift_type_name: str
    position_id: UUID
    position_name: str
    employee_id: UUID | None
    employee_name: str
    pinned: bool
    manual: bool
    borrowed: bool
    # The person's calendar mark for this shift; None for a hole.
    wish: Wish | None
    # Hard problems on this shift (Polish sentences); a valid schedule has none.
    problems: list[str]
    past: bool
    # The manager put this person here against a hard rule; `overridden` are the problems they accepted.
    forced: bool
    overridden: list[str]
    # The person's assignment on this shift (for "Zmień godziny" in a published schedule).
    assignment_id: UUID | None = None
    # The hours before a change that counts as overtime or a shorter shift; None: as planned.
    changed_from: ChangedFromOut | None = None
    # The person reported other hours that wait for the manager ("Godziny").
    hours_report: WaitingHoursOut | None = None
    # The manager wrote the hours by hand; without a shift type it is a shift outside the location's settings.
    own_hours: bool = False
    # The generator moved the hours ("Ułóż z widełkami"); `own_hours` is then true too.
    moved_hours: bool = False


class VersionEmployeeOut(Schema):
    id: UUID
    name: str
    position_ids: list[UUID]
    hours: float
    shifts: int
    # For the days of this period: a part of the month has a part of the month's hours, two months have both.
    target_hours: float | None
    max_hours: float | None
    active: bool
    # Hours in published schedules of the person's other locations on the days of this period.
    hours_elsewhere: float = 0
    # `hours` + `hours_elsewhere`: everything the person has on the days of this period.
    hours_total: float = 0
    # Size of the person's job in percent (their target follows it) and the hours of such a job on the days of this
    # period by the Labour Code, not lowered by the person's own maximum. None: no job set.
    job_fte: int | None = None
    job_hours: float | None = None
    # How many hours `hours_total` is short of `job_hours`, or of `target_hours` when no job is set.
    # 0 also for a person switched off and for a deleted schedule, which keeps only the shifts that started.
    hours_missing: float = 0
    # The person's main location is another one (they work here as an extra location).
    home_location_name: str | None = None


class RuleBreachOut(Schema):
    """One place where a rule is broken, as the validator found it."""

    text: str
    # The person it is about; None when it is about a whole shift (e.g. nobody of a position at closing).
    employee_id: UUID | None = None
    # The shifts of this schedule it is about, earliest first. Empty: about nobody's shift in particular (fair shares,
    # the target of hours).
    shift_ids: list[UUID] = Field(default_factory=list)
    # The shifts only add up to it (hours of a month, days in a row), none of them is wrong by itself: lead to them,
    # do not mark each one.
    together: bool = False


class RuleResultOut(Schema):
    code: str
    label: str
    hard: bool
    # 0–100 how well it is kept; None: nothing to measure in this schedule.
    percent: float | None
    broken: int
    examples: list[str]
    # All the places it is broken in (`broken` of them; `examples` are the texts of the first three).
    breaches: list[RuleBreachOut] = Field(default_factory=list)


class UnmetRequestOut(Schema):
    employee_name: str
    employee_id: UUID | None = None
    text: str
    # "text" (written request), "prefer" ("chętnie" days), "unscored" (left to you),
    # "instruction" (the manager's own instruction about a person, scored with the manager's rules)
    kind: Literal["text", "prefer", "unscored", "instruction"]
    percent_kept: float | None
    # The shifts that are not as asked, earliest first (`engine.validator.shifts_against`). Empty when something is
    # missing instead (more hours, a shift on a "chętnie" day) or when it is left to the manager.
    shift_ids: list[UUID] = Field(default_factory=list)
    together: bool = False  # as in `RuleBreachOut`


class VersionSummaryOut(Schema):
    id: UUID
    number: int
    status: VersionStatus
    created_at: datetime
    published_at: datetime | None
    generated: bool
    created_by_name: str
    # "Wróć do tej wersji": the number of the older draft this version is a copy of.
    restored_from: int | None


class PublishedOut(VersionSummaryOut):
    """The version just published and what it did, for the sentence right after: "Opublikowane. 23 osoby widzą już
    swoje zmiany.", "Poprawione. 4 osoby mają inne zmiany."."""

    # It replaced a schedule people already had: they got "Grafik poprawiony", not "Nowy grafik".
    correction: bool = False
    # In a correction: names of the people whose shifts are different now, by surname.
    changed_people: list[str] = Field(default_factory=list)
    # People with a shift in it who can open it in "Mój grafik" now.
    seen_by: int = 0
    # People who got the notification (the location's people without a shift too).
    notified: int = 0
    # Names of the people with a shift who have not accepted the invitation: they see nothing and were not told.
    not_joined: list[str] = Field(default_factory=list)


class PositionNameOut(Schema):
    id: UUID
    name: str


class VersionOut(Schema):
    id: UUID
    number: int
    status: VersionStatus
    created_at: datetime
    published_at: datetime | None
    editable: bool
    period: PeriodOut
    location_id: UUID
    location_name: str
    scores: ScoresOut
    shifts: list[VersionShiftOut]
    employees: list[VersionEmployeeOut]
    positions: list[PositionNameOut]
    hard_problems: list[str]  # stop publishing
    # Hard rules that may stay broken: the manager's own choice (e.g. fewer experienced people than the staffing asks)
    # or, in a correction, something the published schedule already has.
    accepted_problems: list[str]
    rules: list[RuleResultOut]
    # The manager's unmet instructions in full, then at most UNMET_LISTED employee requests, then the unscored ones.
    unmet_requests: list[UnmetRequestOut]
    # Employee requests checked and found not (fully) kept, counted before the list above is cut.
    unmet_request_count: int
    notes: list[str]
    # Arranged with "Ułóż z widełkami": the screen then does not suggest trying it (docs/plan.md section 97).
    with_flex: bool
    # What a schedule with moved hours breaks of the ordinary rules about people's time (sentences with names, worked
    # out now): by the shifts that moved, and by the others. Empty when nothing moved.
    flex_broken: list[str]
    flex_broken_elsewhere: list[str]
    history: list[VersionSummaryOut]
    # An older draft the manager can go back to ("Wróć do tej wersji").
    restorable: bool
    # What the bin takes: in a published schedule the shifts that have started stay ("not_started" = only the rest
    # goes, "nothing" = all have started).
    deletes: Literal["everything", "not_started", "nothing"]
    today: date  # days before it have passed: their shifts and places cannot be changed
    # A correction of a published schedule: people whose shifts would change on publishing.
    changed_people: list[str]
    # People with a shift here who have not accepted their invitation yet: they see no schedule and get no notification.
    not_joined: list[str]


class CandidateOut(Schema):
    employee_id: UUID
    name: str
    current: bool
    possible: bool
    # Not possible, but the manager may put the person in anyway ("Wpisz mimo to").
    can_force: bool
    problems: list[str]
    # Blocked (also) because they have another shift at the same time: the manager may move them here.
    clash: bool
    notes: list[str]
    wish: Wish
    hours: float
    target_hours: float | None
    max_hours: float | None
    holes: int
    manager_rules: float
    employee_requests: float


class SlotEventOut(Schema):
    at: datetime
    reason: Literal["generated", "manual", "offer", "swap"]
    # Empty name: nobody (an unfilled shift).
    from_name: str
    to_name: str
    by_name: str


class ShiftExplanationOut(Schema):
    shift: VersionShiftOut
    summary: str
    reasons: list[str]
    candidates: list[CandidateOut]
    # Who held this shift before, newest first (published changes, given-away shifts).
    history: list[SlotEventOut]


def _slot_history(ctx, shift: Shift) -> list[SlotEventOut]:

    def name(profile) -> str:
        return profile.membership.user.full_name if profile else ""

    rows = (
        ctx.qs(AssignmentEvent)
        .filter(period_id=shift.version.period_id, slot_key=shift.slot_key)
        .select_related("from_employee__membership__user", "to_employee__membership__user", "by")
        .order_by("-at")[:20]
    )
    return [
        SlotEventOut(
            at=e.at,
            reason=e.reason,
            from_name=name(e.from_employee),
            to_name=name(e.to_employee),
            by_name=e.by.shown_name if e.by else "",
        )
        for e in rows
    ]


class ChangeIn(Schema):
    shift_id: UUID
    # None: leave the shift empty.
    employee_id: UUID | None = None


class ChangesIn(Schema):
    changes: list[ChangeIn] = Field(min_length=1, max_length=20)
    # Save even when the change breaks a hard rule ("nie mogę", a "no exceptions" rule).
    force: bool = False
    # The manager confirmed: take the person off their other shifts at the same time (they become holes).
    remove_clashes: bool = False


class ClashOut(Schema):
    shift_id: UUID
    employee_id: UUID
    kind: str  # "here" (this schedule), "draft" or "published" (another location's schedule)
    location_name: str
    text: str
    can_remove: bool
    reason: str


class CheckOut(Schema):
    ok: bool
    # Not ok, but the manager can save it anyway with `force`.
    can_force: bool
    problems: list[str]
    warnings: list[str]
    before: ScoresOut
    after: ScoresOut
    # Other shifts of the person at the same time. `problems_if_removed`: what would still be broken once the person
    # is taken off them; `ok_if_removed`: the manager may take them off and the change is then fine.
    clashes: list[ClashOut]
    problems_if_removed: list[str]
    ok_if_removed: bool
    # Not fine once the person is taken off, but only because of problems the manager may overrule: one
    # confirmation saves it with `remove_clashes` and `force`.
    can_force_if_removed: bool


class ShiftFitOut(Schema):
    shift_id: UUID
    # prefer: marked "chętnie"; can: marked "mogę"; cannot: "nie mogę" (the manager may overrule it) or another
    # shift at that time (never possible).
    fit: Literal["prefer", "can", "cannot"]
    reason: str


class DropCheckOut(CheckOut):
    shift_id: str  # the shift the person would be dropped on


class PinIn(Schema):
    pinned: bool


class SeatIn(Schema):
    date: date
    shift_type_id: UUID
    position_id: UUID


class NewShiftIn(Schema):
    """A shift outside the location's settings. An end at or before the start is the next day."""

    date: date
    start_time: time
    end_time: time
    position_id: UUID
    # None: an empty shift.
    employee_id: UUID | None = None
    force: bool = False  # as in ChangesIn
    remove_clashes: bool = False


class ShiftHoursIn(Schema):
    """Other hours of one place of the schedule. An end at or before the start is the next day."""

    start_time: time
    end_time: time
    force: bool = False  # as in ChangesIn
    remove_clashes: bool = False


def _scores_out(scores) -> ScoresOut:
    return ScoresOut(**{**scores.as_dict(), "notes": []})


def _version_context(request, version_id: UUID):
    ctx, version = context_for(request, ScheduleVersion, version_id)
    ctx.require_manager_of(version.period.location)
    return ctx, version


def _local_times(shift_start: datetime, shift_end: datetime, tz: ZoneInfo) -> tuple[str, str]:
    return f"{shift_start.astimezone(tz):%H:%M}", f"{shift_end.astimezone(tz):%H:%M}"


def _shift_rows(loaded, today: date) -> dict[str, VersionShiftOut]:
    """slot key -> the shift as the grid shows it."""
    from apps.scheduling.editing import to_fix
    from engine.problem import AvailabilityState

    problem = loaded.problem
    tz = problem.tz
    names = {e.id: e.name for e in problem.employees}
    problems_by_slot: dict[str, list[str]] = defaultdict(list)
    for violation in to_fix(loaded):
        for slot_id in violation.slots:
            problems_by_slot[slot_id].append(violation.message)
    overridden_by_slot: dict[str, list[str]] = defaultdict(list)
    for violation in loaded.report.waived:
        about = violation.slots or [s for s, e in problem.forced.items() if e == violation.employee]
        for slot_id in about:
            if slot_id in problem.forced:
                overridden_by_slot[slot_id].append(violation.message)
    rows = {}
    moved = set((loaded.version.scores or {}).get(MOVED, ()))
    shifts = list(
        Shift.objects.for_company(loaded.version.company_id)
        .filter(version=loaded.version)
        .select_related("assignment", "position", "shift_type", "version", "location")
        .order_by("date", "start_at", "position__name", "slot_key")
    )
    from apps.worktime.services import pending_reports, worked_hours

    assignments = [shift.assignment for shift in shifts]
    worked, waiting = worked_hours(assignments), pending_reports(assignments)
    for shift in shifts:
        assignment = shift.assignment
        employee_id = str(assignment.employee_id) if assignment.employee_id else None
        slot = problem.slot_by_id.get(shift.slot_key)
        wish = None
        if employee_id and slot is not None and employee_id in problem.employee_by_id:
            wish = AvailabilityState(problem.availability_for(employee_id, slot)).value
        start, end = _local_times(shift.start_at, shift.end_at, tz)
        rows[shift.slot_key] = VersionShiftOut(
            id=shift.id,
            date=shift.date,
            start_time=start,
            end_time=end,
            hours=_hours(shift),
            shift_type_id=shift.shift_type_id,
            shift_type_name=shift.shift_type.name if shift.shift_type else "",
            position_id=shift.position_id,
            position_name=shift.position.name,
            employee_id=assignment.employee_id,
            employee_name=names.get(employee_id, "") if employee_id else "",
            pinned=assignment.pinned,
            manual=assignment.manual,
            borrowed=assignment.borrowed,
            wish=wish,
            problems=problems_by_slot.get(shift.slot_key, []),
            past=shift.date < today,
            forced=assignment.forced and employee_id is not None,
            overridden=overridden_by_slot.get(shift.slot_key, []),
            assignment_id=assignment.pk,
            changed_from=changed_from(worked.get(assignment.pk), shift),
            hours_report=report_out(waiting.get(assignment.pk), shift),
            own_hours=shift.own_hours,
            moved_hours=shift.own_hours and shift.slot_key in moved,
        )
    return rows


def _rule_results(loaded, shift_ids: Mapping[str, UUID]) -> list[RuleResultOut]:
    """`shift_ids`: slot key -> shift id of the version."""
    from engine.rules_catalog import RULES_BY_CODE

    results = []
    location = loaded.location_id
    slots = loaded.problem.slot_by_id

    def breach(violation) -> RuleBreachOut:
        about = [key for key in violation.slots or violation.counted if key in shift_ids]
        return RuleBreachOut(
            text=violation.message,
            employee_id=violation.employee,
            shift_ids=[shift_ids[key] for key in sorted(about, key=lambda key: slots[key].start_utc)],
            together=not violation.slots and bool(about),
        )

    for measure in sorted(loaded.report.rules, key=lambda m: m.rank):
        if measure.location != location:
            continue
        label = RULES_BY_CODE[measure.code].label
        if measure.code == "target_hours" and measure.hard:
            label += " (do 10 % odchylenia)"
        results.append(
            RuleResultOut(
                code=measure.code,
                label=label,
                hard=measure.hard,
                percent=round(100 * (1 - measure.degree), 1) if measure.instances else None,
                broken=len(measure.violations),
                examples=[v.message for v in measure.violations[:3]],
                breaches=[breach(v) for v in measure.violations],
            )
        )
    return results


UNMET_LISTED = 30  # employee requests listed on the schedule card; the count covers all of them


def _unmet_requests(loaded, shift_ids: Mapping[str, UUID]) -> tuple[list[UnmetRequestOut], int]:
    """Unmet requests to list, and how many employee requests are unmet in total.
    The manager's own instructions are never cut: there are few and they matter most."""
    from engine.scoring import unmet_requests
    from engine.validator import RequestKind, ShiftsAgainst, shifts_against

    problem = loaded.problem
    names = {e.id: e.name for e in problem.employees}
    requests = {r.id: r for r in problem.requests}
    measures = unmet_requests(loaded.report, location=loaded.location_id)
    orders = [m for m in measures if m.by_manager]
    asked = [m for m in measures if not m.by_manager]
    listed = orders + asked[:UNMET_LISTED]
    against = shifts_against(problem, loaded.schedule, [m.request_id for m in listed if m.request_id])
    result = []
    for measure in listed:
        kept = round(100 * (1 - measure.degree), 1)
        if measure.kind == RequestKind.TEXT:
            text = requests[measure.request_id].summary
        else:
            share = f"{kept:g}".replace(".", ",")
            text = f"Dni „chętnie”: zmiany są w {share} % z nich (tyle, ile się dało)."
        kind = "instruction" if measure.by_manager else measure.kind.value
        found = against.get(measure.request_id, ShiftsAgainst())
        result.append(
            UnmetRequestOut(
                employee_name=names[measure.employee],
                employee_id=measure.employee,
                text=text,
                kind=kind,
                percent_kept=kept,
                shift_ids=[shift_ids[key] for key in found.slots if key in shift_ids],
                together=found.together,
            )
        )
    for request_id in loaded.report.unscored_requests:
        request = requests[request_id]
        if problem.request_location(request) != loaded.location_id:
            continue
        result.append(
            UnmetRequestOut(
                employee_name=names[request.employee],
                employee_id=request.employee,
                text=request.summary,
                kind="unscored",
                percent_kept=None,
            )
        )
    return result, len(asked)


def _history(version: ScheduleVersion) -> list[VersionSummaryOut]:
    rows = (
        ScheduleVersion.objects.for_company(version.company_id)
        .filter(period=version.period_id)
        .select_related("created_by")
        .order_by("-number")
    )
    return [
        VersionSummaryOut(
            id=v.id,
            number=v.number,
            status=v.status,
            created_at=v.created_at,
            published_at=v.published_at,
            generated=v.from_run_id is not None,
            created_by_name=v.created_by.shown_name if v.created_by else "",
            restored_from=v.restored_from,
        )
        for v in rows
    ]


def _version_out(ctx, loaded, today: date) -> VersionOut:
    from apps.billing.services import subscription_state
    from apps.scheduling.editing import (
        changed_people,
        is_editable,
        not_joined,
        restore_refusal,
        stops_publishing,
        to_fix,
        what_goes,
    )
    from engine.flex import broken_with_moved
    from engine.problem import period_hours

    version, problem = loaded.version, loaded.problem
    period = version.period
    hours = loaded.report.hours
    shift_count: dict[str, int] = defaultdict(int)
    for employee_id in loaded.schedule.values():
        if employee_id:
            shift_count[employee_id] += 1
    location_id = loaded.location_id
    homes = {e.home_location for e in problem.employees}
    location_names = {str(pk): name for pk, name in ctx.qs(Location).filter(pk__in=homes).values_list("pk", "name")}
    people = [e for e in problem.employees if e.works_in(location_id) or shift_count[e.id]]
    profiles = {
        str(p.pk): p
        for p in ctx.qs(EmployeeProfile).filter(pk__in=[e.id for e in people]).select_related("membership__user")
    }
    people.sort(key=lambda e: by_surname(profiles[e.id].membership.user))
    deleted = version.status == ScheduleVersion.Status.PUBLISHED and period.status != SchedulePeriod.Status.PUBLISHED
    employees = []
    for e in people:
        here = round(hours.get(e.id, 0.0), 2)
        elsewhere = round(
            sum(problem.minutes_elsewhere(e.id, problem.period_start, problem.period_end).values()) / 60, 2
        )
        total = round(here + elsewhere, 2)
        fte = profiles[e.id].target_fte
        job = None if fte is None else job_hours(fte, period.start, period.end)
        target = period_hours(problem.target_hours(e))
        employees.append(
            VersionEmployeeOut(
                id=e.id,
                name=e.name,
                position_ids=sorted(e.positions),
                hours=here,
                shifts=shift_count[e.id],
                target_hours=target,
                max_hours=period_hours(problem.max_hours(e)),
                active=e.available,
                hours_elsewhere=elsewhere,
                hours_total=total,
                job_fte=fte,
                job_hours=job,
                hours_missing=hours_missing(total, job=job, target=target) if e.available and not deleted else 0,
                home_location_name=None if e.home_location == location_id else location_names.get(e.home_location),
            )
        )
    notes = list((version.scores or {}).get("notes", []))
    moved = (version.scores or {}).get(MOVED)
    flex_broken, flex_broken_elsewhere = broken_with_moved(loaded.report, location_id, moved) if moved else ([], [])
    position_ids = {str(s.position) for s in problem.slots}
    shifts = _shift_rows(loaded, today)
    shift_ids = {key: shift.id for key, shift in shifts.items()}
    unmet, unmet_count = _unmet_requests(loaded, shift_ids)
    stopping = stops_publishing(loaded)
    return VersionOut(
        id=version.id,
        number=version.number,
        status=version.status,
        created_at=version.created_at,
        published_at=version.published_at,
        editable=is_editable(version) and not subscription_state(ctx.company.pk).read_only,
        period=_period_out(period),
        location_id=period.location_id,
        location_name=period.location.name,
        scores=_scores_out(loaded.scores),
        shifts=list(shifts.values()),
        employees=employees,
        positions=sorted(
            (PositionNameOut(id=pk, name=name) for pk, name in problem.position_names.items() if pk in position_ids),
            key=lambda p: p.name,
        ),
        hard_problems=[v.message for v in stopping],
        accepted_problems=[v.message for v in to_fix(loaded) if v not in stopping],
        rules=_rule_results(loaded, shift_ids),
        unmet_requests=unmet,
        unmet_request_count=unmet_count,
        notes=notes,
        with_flex=version.from_run is not None and version.from_run.flex is not None,
        flex_broken=flex_broken,
        flex_broken_elsewhere=flex_broken_elsewhere,
        history=_history(version),
        restorable=version.status == ScheduleVersion.Status.SUPERSEDED and not restore_refusal(version),
        deletes=what_goes(version),
        today=today,
        changed_people=changed_people(loaded),
        not_joined=not_joined(version),
    )


@router.get("/versions/{version_id}", response={200: VersionOut, 403: ErrorOut, 404: ErrorOut})
def schedule_version(request, version_id: UUID):
    """One version of a location's schedule: the grid, the three scores, rules, unmet requests and history."""
    from apps.scheduling.editing import load_version

    ctx, version = _version_context(request, version_id)
    return _version_out(ctx, load_version(version), timezone.localdate())


@router.get("/versions/{version_id}/schedule.xlsx", response={200: str, 403: ErrorOut, 404: ErrorOut})
def schedule_xlsx(request, version_id: UUID):
    """The same version as an Excel file for the manager: a sheet of days and a sheet of people. Drafts too."""
    from apps.scheduling.editing import load_version
    from apps.scheduling.export import file_name, schedule_workbook

    ctx, version = _version_context(request, version_id)
    now = timezone.localtime()
    data = _version_out(ctx, load_version(version), now.date())
    content = schedule_workbook(data, now, company=ctx.company.name, address=public_address())
    response = HttpResponse(content, content_type=xlsx.CONTENT_TYPE)
    response["Content-Disposition"] = content_disposition_header(True, file_name(data))
    return response


@router.get("/versions/{version_id}/schedule.csv", response={200: str, 403: ErrorOut, 404: ErrorOut})
def schedule_csv(request, version_id: UUID):
    """The same version as a CSV file: one shift in a row, with its day, hours, position and person. Drafts too."""
    from apps.scheduling import export
    from apps.scheduling.editing import load_version

    ctx, version = _version_context(request, version_id)
    data = _version_out(ctx, load_version(version), timezone.localdate())
    response = HttpResponse(export.schedule_csv(data), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = content_disposition_header(True, export.file_name(data, "csv"))
    return response


@router.get(
    "/versions/{version_id}/shifts/{shift_id}/explain",
    response={200: ShiftExplanationOut, 403: ErrorOut, 404: ErrorOut},
)
def explain_shift(request, version_id: UUID, shift_id: UUID):
    """Why this shift has its person (or nobody), and what each person with the position would change.
    Quick checks with the validator, no solver; the same list is the manual editor's choice of people."""
    from apps.scheduling.editing import load_version
    from engine.explain import explain_slot

    ctx, version = _version_context(request, version_id)
    shift = ctx.get(Shift, pk=shift_id, version=version)
    loaded = load_version(version)
    explanation = explain_slot(loaded.problem, loaded.schedule, shift.slot_key, base=loaded.report)
    row = _shift_rows(loaded, timezone.localdate())[shift.slot_key]
    return ShiftExplanationOut(
        shift=row,
        summary=explanation.summary,
        reasons=list(explanation.reasons),
        candidates=[
            CandidateOut(
                employee_id=c.employee,
                name=c.name,
                current=c.current,
                possible=c.possible,
                can_force=c.can_force,
                problems=list(c.blocked),
                clash=c.clash,
                notes=list(c.notes),
                wish=c.wish.value,
                hours=c.hours,
                target_hours=c.target_hours,
                max_hours=c.max_hours,
                holes=c.scores.holes,
                manager_rules=c.scores.manager_rules,
                employee_requests=c.scores.employee_requests,
            )
            for c in explanation.candidates
        ],
        history=_slot_history(ctx, shift),
    )


def _changes(ctx, payload: ChangesIn) -> dict[str, str | None]:
    changes: dict[str, str | None] = {}
    for change in payload.changes:
        if change.employee_id is not None:
            ctx.get(EmployeeProfile, pk=change.employee_id)  # 404 for another company's person
        changes[str(change.shift_id)] = str(change.employee_id) if change.employee_id else None
    return changes


def _check_out(result) -> CheckOut:
    return CheckOut(
        ok=result.ok,
        can_force=result.can_force,
        problems=result.problems,
        warnings=result.warnings,
        before=_scores_out(result.before),
        after=_scores_out(result.after),
        clashes=[
            ClashOut(
                shift_id=c.shift_id,
                employee_id=c.employee,
                kind=c.kind,
                location_name=c.location_name,
                text=c.text,
                can_remove=c.can_remove,
                reason=c.reason,
            )
            for c in result.clashes
        ],
        problems_if_removed=result.problems_if_removed,
        ok_if_removed=result.ok_if_removed,
        can_force_if_removed=result.can_force_if_removed,
    )


def _managed_ids(ctx) -> set[str]:
    return {str(pk) for pk in ctx.managed_locations().values_list("pk", flat=True)}


@router.post(
    "/versions/{version_id}/check",
    response={200: CheckOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def check_schedule_changes(request, version_id: UUID, payload: ChangesIn):
    """Validate a manual change before saving it (e.g. while dragging): new problems, the new scores and the other
    shifts of the person at the same time (the screen asks whether to take the person off them)."""
    from apps.scheduling.editing import check_changes, load_version

    ctx, version = _version_context(request, version_id)
    result, _ = check_changes(load_version(version), _changes(ctx, payload), manages=_managed_ids(ctx))
    return _check_out(result)


@router.get(
    "/versions/{version_id}/shifts/{shift_id}/drops",
    response={200: list[DropCheckOut], 403: ErrorOut, 404: ErrorOut},
)
def shift_drop_checks(request, version_id: UUID, shift_id: UUID):
    """What dropping this shift's person on each other shift would do (swap or move): new problems and scores.
    Asked once when a drag starts, so the answer for every shift is there before the manager hovers over it."""
    from apps.scheduling.editing import check_drops, load_version

    ctx, version = _version_context(request, version_id)
    shift = ctx.get(Shift, pk=shift_id, version=version)
    results = check_drops(load_version(version), str(shift.pk), manages=_managed_ids(ctx))
    return [DropCheckOut(shift_id=target, **_check_out(result).dict()) for target, result in results.items()]


@router.patch(
    "/versions/{version_id}/assignments",
    response={200: CheckOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def change_assignments(request, version_id: UUID, payload: ChangesIn):
    """Save a manual change (one shift, or two for a swap), also on days that have passed. A change that breaks
    a hard rule is refused with the reasons, unless `force` is set: the manager has the last word. With
    `remove_clashes` the person is first taken off their other shifts at the same time."""
    from apps.scheduling.editing import apply_changes

    ctx, version = _version_context(request, version_id)
    ctx.require_writable()
    result = apply_changes(
        version,
        _changes(ctx, payload),
        ctx.user,
        force=payload.force,
        remove_clashes=payload.remove_clashes,
        manages=_managed_ids(ctx),
    )
    return _check_out(result)


def _new_shift(ctx, version: ScheduleVersion, payload: NewShiftIn) -> dict:
    position = ctx.get(Position, pk=payload.position_id, location=version.period.location, removed_at__isnull=True)
    if payload.employee_id is not None:
        ctx.get(EmployeeProfile, pk=payload.employee_id)  # 404 for another company's person
    return {
        "day": payload.date,
        "start": payload.start_time,
        "end": payload.end_time,
        "position": position,
        "employee": str(payload.employee_id) if payload.employee_id else None,
        "manages": _managed_ids(ctx),
    }


@router.post(
    "/versions/{version_id}/shifts/check",
    response={200: CheckOut, 400: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def check_new_shift(request, version_id: UUID, payload: NewShiftIn):
    """What adding this shift would break, and the person's other shifts at the same time. Nothing is saved."""
    from apps.scheduling import editing

    ctx, version = _version_context(request, version_id)
    return _check_out(editing.check_new_shift(version, **_new_shift(ctx, version, payload)))


@router.post(
    "/versions/{version_id}/shifts",
    response={201: VersionShiftOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def add_shift(request, version_id: UUID, payload: NewShiftIn):
    """A shift outside the location's settings: any day of the period, any hours and position, with a person or empty.
    Arranging the schedule again keeps it. `force` and `remove_clashes` as in `change_assignments`."""
    from apps.scheduling import editing

    ctx, version = _version_context(request, version_id)
    ctx.require_writable()
    shift = editing.add_shift(
        version,
        **_new_shift(ctx, version, payload),
        user=ctx.user,
        force=payload.force,
        remove_clashes=payload.remove_clashes,
    )
    return Status(201, _shift_rows(editing.load_version(version), timezone.localdate())[shift.slot_key])


@router.post(
    "/versions/{version_id}/shifts/{shift_id}/hours/check",
    response={200: CheckOut, 400: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def check_shift_hours(request, version_id: UUID, shift_id: UUID, payload: ShiftHoursIn):
    """What other hours of this shift would break, and the person's other shifts then. Nothing is saved."""
    from apps.scheduling import editing

    ctx, version = _version_context(request, version_id)
    shift = ctx.get(Shift, pk=shift_id, version=version)
    return _check_out(
        editing.check_hours(version, str(shift.pk), payload.start_time, payload.end_time, _managed_ids(ctx))
    )


@router.put(
    "/versions/{version_id}/shifts/{shift_id}/hours",
    response={200: VersionShiftOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def change_shift_hours(request, version_id: UUID, shift_id: UUID, payload: ShiftHoursIn):
    """Other hours of one place in the draft, for whoever has it; the location's settings stay as they are. Arranging
    the schedule again keeps them. `force` and `remove_clashes` as in `change_assignments`."""
    from apps.scheduling import editing

    ctx, version = _version_context(request, version_id)
    ctx.require_writable()
    shift = editing.change_hours(
        version,
        str(ctx.get(Shift, pk=shift_id, version=version).pk),
        payload.start_time,
        payload.end_time,
        ctx.user,
        force=payload.force,
        remove_clashes=payload.remove_clashes,
        manages=_managed_ids(ctx),
    )
    return _shift_rows(editing.load_version(version), timezone.localdate())[shift.slot_key]


@router.get(
    "/versions/{version_id}/employees/{employee_id}/fit",
    response={200: list[ShiftFitOut], 403: ErrorOut, 404: ErrorOut},
)
def employee_fit(request, version_id: UUID, employee_id: UUID, moving_shift_id: UUID | None = None):
    """Where one person could work in this schedule, for colouring the grid while the manager moves them: every
    shift of their positions that they do not hold, with their calendar mark. Calendar and overlaps only (fast);
    the rules are checked when the manager picks a shift. `moving_shift_id`: the shift the person is being
    dragged away from, so it does not count as "another shift at that time"."""
    from apps.scheduling.editing import load_version
    from engine.problem import AvailabilityState

    ctx, version = _version_context(request, version_id)
    profile = ctx.get(EmployeeProfile, pk=employee_id)
    loaded = load_version(version)
    problem = loaded.problem
    employee = problem.employee_by_id.get(str(profile.pk))
    if employee is None:
        return []
    ids = dict(ctx.qs(Shift).filter(version=version).values_list("slot_key", "pk"))
    busy = [
        (s.start_utc, s.end_utc)
        for s in problem.slots
        if loaded.schedule.get(s.id) == employee.id and ids[s.id] != moving_shift_id
    ] + [(e.start_utc, e.end_utc) for e in problem.external_shifts if e.employee == employee.id]
    result = []
    for slot in problem.slots:
        if slot.position not in employee.positions or loaded.schedule.get(slot.id) == employee.id:
            continue
        wish = problem.availability_for(employee.id, slot)
        if wish == AvailabilityState.CANNOT:
            fit, reason = "cannot", "ma zaznaczone „nie mogę”"
        elif any(start < slot.end_utc and slot.start_utc < end for start, end in busy):
            fit, reason = "cannot", "ma inną zmianę w tym czasie"
        elif wish == AvailabilityState.PREFER:
            fit, reason = "prefer", "chętnie"
        else:
            fit, reason = "can", "może"
        result.append(ShiftFitOut(shift_id=ids[slot.id], fit=fit, reason=reason))
    return result


@router.post(
    "/versions/{version_id}/shifts/{shift_id}/pin",
    response={200: VersionShiftOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def pin_shift(request, version_id: UUID, shift_id: UUID, payload: PinIn):
    """Pin (or unpin) the person on a shift: arranging the schedule again keeps pinned people in place."""
    from apps.scheduling.editing import load_version, set_pinned

    ctx, version = _version_context(request, version_id)
    ctx.require_writable()
    shift = ctx.get(Shift, pk=shift_id, version=version)
    set_pinned(version, str(shift.pk), payload.pinned)
    return _shift_rows(load_version(version), timezone.localdate())[shift.slot_key]


@router.post(
    "/versions/{version_id}/seats",
    response={201: VersionShiftOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def add_schedule_seat(request, version_id: UUID, payload: SeatIn):
    """One more person needed on a shift that day: an empty place in the draft, kept when arranging again
    (the date's staffing in the location's settings gets the same number)."""
    from apps.scheduling.editing import add_seat, load_version

    ctx, version = _version_context(request, version_id)
    ctx.require_writable()
    location = version.period.location
    shift_type = ctx.get(ShiftType, pk=payload.shift_type_id, location=location)
    position = ctx.get(Position, pk=payload.position_id, location=location)
    shift = add_seat(version, payload.date, shift_type, position)
    return Status(201, _shift_rows(load_version(version), timezone.localdate())[shift.slot_key])


@router.delete(
    "/versions/{version_id}/shifts/{shift_id}",
    response={204: None, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def remove_schedule_seat(request, version_id: UUID, shift_id: UUID):
    """One person fewer needed on a shift that day: the place leaves the draft (with whoever had it) and the
    date's staffing gets the same number. Also removes a shift outside the location's settings."""
    from apps.scheduling.editing import remove_seat

    ctx, version = _version_context(request, version_id)
    ctx.require_writable()
    remove_seat(version, str(ctx.get(Shift, pk=shift_id, version=version).pk))
    return Status(204, None)


@router.post(
    "/versions/{version_id}/draft",
    response={201: VersionSummaryOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut},
)
def start_correcting(request, version_id: UUID):
    """Correct a published schedule: a new draft copy (or the newest draft, if there already is one)."""
    from apps.scheduling.editing import start_draft

    ctx, version = _version_context(request, version_id)
    ctx.require_writable()
    draft = start_draft(version, ctx.user)
    return Status(201, next(v for v in _history(draft) if v.id == draft.id))


@router.post(
    "/versions/{version_id}/restore",
    response={201: VersionSummaryOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def restore_version(request, version_id: UUID):
    """ "Wróć do tej wersji": an older draft becomes a new draft (the next number); the current one stays as history."""
    from apps.scheduling import editing

    ctx, version = _version_context(request, version_id)
    ctx.require_writable()
    copy = editing.restore_version(version, ctx.user)
    return Status(201, next(v for v in _history(copy) if v.id == copy.id))


@router.delete(
    "/versions/{version_id}",
    response={200: DeletedOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def delete_schedule_version(request, version_id: UUID, published: bool = False):
    """The bin in "Grafik": remove the version on screen. After the newest draft the version before it is current again;
    an older one just goes. The published schedule goes only with `published=true` (the manager saw it as published):
    people no longer see it and are told, but shifts that have started stay, because hours are counted from them.
    With no draft and no published schedule left the period goes back to collecting. For 24 hours the version can be
    restored (`POST /deletions/{id}/restore`)."""
    from apps.scheduling.editing import delete_version

    ctx, version = _version_context(request, version_id)
    ctx.require_writable()
    return DeletedOut(deletion_id=delete_version(version, ctx.user, published=published).pk)


@router.post(
    "/versions/{version_id}/publish",
    response={200: PublishedOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def publish_schedule(request, version_id: UUID):
    """Publish the newest draft: employees see it in "Mój grafik"; the previous version stays as history. The answer
    says how many people see it now and who does not."""
    from apps.scheduling.editing import publish_version

    ctx, version = _version_context(request, version_id)
    ctx.require_writable()
    done = publish_version(version, ctx.user)
    summary = next(v for v in _history(done.version) if v.id == done.version.id)
    return PublishedOut(
        **summary.dict(),
        correction=done.correction,
        changed_people=done.changed_people,
        seen_by=done.seen_by,
        notified=done.notified,
        not_joined=done.not_joined,
    )
