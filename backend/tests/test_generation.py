"""Generating a schedule: reading the database into a Problem, the API, the worker job, limits and stability."""

import math
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from procrastinate.contrib.django import app
from procrastinate.contrib.django.models import ProcrastinateJob

from apps.accounts.models import User
from apps.availability.models import AvailabilityDay, AvailabilitySubmission, TextRequest
from apps.rules.models import RuleSetting, WeightProfile
from apps.scheduling.generation import (
    DIFFERENT_SHARE,
    cancel_generation,
    fail_stale_runs,
    request_generation,
    run_generation,
)
from apps.scheduling.models import Assignment, GenerationRun, SchedulePeriod, ScheduleVersion, Shift
from apps.scheduling.problem_builder import BuildError, build_problem, slot_key
from apps.staffing.models import (
    EmployeeProfile,
    LocationClosure,
    Position,
    PositionExperience,
    ShiftType,
    StaffingException,
    StaffingRule,
)
from apps.tenancy.models import LocationGroup, Membership
from engine.problem import RequestType
from engine.validator import validate
from tests.conftest import next_phone


def _test_monday(today: date) -> date:
    """The Monday of the test week: 3 to 7 weeks ahead, so its days are never past days (a fixed 7.12.2026 became one,
    and editing, handovers and clashes then refused them) and stay within the year "Mój grafik" shows. Its week lies
    in days 1–21 of one month: one month for the hours report, and never the last Sunday of March or October, when
    the clocks change."""
    day = today + timedelta(days=21)
    day += timedelta(days=-day.weekday() % 7)
    while day.day > 15:
        day += timedelta(days=7)
    return day


MON = _test_monday(date.today())
TODAY = MON - timedelta(days=25)
FAST = {"time_limit_s": 3, "workers": 4}


def add_employee(company, location, positions, first="Ola", **fields):
    user = User.objects.create_user(next_phone(), first_name=first, last_name="Nowak")
    membership = Membership.objects.create(company=company, user=user)
    profile = EmployeeProfile.objects.create(membership=membership, home_location=location, **fields)
    profile.positions.set(positions)
    return profile


@pytest.fixture
def shop(make_company, subscribe):
    """One location: mornings 06–14 (2 sellers Mon–Fri, 1 at weekends), 3 sellers, a one-week period."""
    data = make_company("Piekarnia")
    company, location, seller, morning = data["company"], data["location"], data["position"], data["shift_type"]
    subscribe(company)
    data["employee"].positions.set([seller])
    people = [
        data["employee"],
        add_employee(company, location, [seller], "Ewa"),
        add_employee(company, location, [seller], "Jan"),
    ]
    StaffingRule.objects.bulk_create(
        StaffingRule(
            company=company, location=location, weekday=d, shift_type=morning, position=seller, count=2 if d < 5 else 1
        )
        for d in range(7)
    )
    period = SchedulePeriod.objects.create(location=location, start=MON, end=MON + timedelta(days=6))
    return {**data, "people": people, "period": period}


def generate(api, *periods):
    return api.post("/api/periods/generate", {"period_ids": [str(p.id) for p in periods]})


# ----------------------------------------------------------------- reading the database


@pytest.mark.django_db
def test_slots_come_from_staffing_with_exceptions_and_flexible_hours(shop):
    company, location, seller = shop["company"], shop["location"], shop["position"]
    deliveries = ShiftType.objects.create(location=location, name="Dostawy", kind=ShiftType.Kind.FLEXIBLE)
    StaffingRule.objects.create(
        location=location,
        weekday=1,
        shift_type=deliveries,
        position=seller,
        count=1,
        start_time=time(4),
        end_time=time(9),
    )
    StaffingException.objects.create(
        location=location, date=MON, shift_type=shop["shift_type"], position=seller, count=0
    )
    StaffingException.objects.create(
        location=location,
        date=MON + timedelta(days=3),
        shift_type=shop["shift_type"],
        position=seller,
        count=3,
        start_time=time(7),
        end_time=time(15),
    )

    built = build_problem([shop["period"]], today=TODAY)
    slots = {s.id: s for s in built.problem.slots}

    assert not any(s.date == MON for s in slots.values())  # closed on Monday (count 0)
    tuesday = [s for s in slots.values() if s.date == MON + timedelta(days=1)]
    assert len(tuesday) == 3  # 2 mornings + 1 delivery 04–09
    delivery = slots[slot_key(MON + timedelta(days=1), str(deliveries.id), str(seller.id), 1)]
    assert (delivery.start.hour, delivery.end.hour) == (4, 9)
    thursday = [s for s in slots.values() if s.date == MON + timedelta(days=3)]
    assert len(thursday) == 3 and {(s.start.hour, s.end.hour) for s in thursday} == {(7, 15)}
    assert len(slots) == 3 + 2 + 3 + 2 + 1 + 1  # Tue 2+1, Wed 2, Thu 3, Fri 2, Sat 1, Sun 1
    assert {s.location for s in slots.values()} == {str(location.id)}
    assert company.id == shop["period"].company_id


@pytest.mark.django_db
def test_two_availability_windows_reach_the_problem(shop):
    from apps.availability.models import AvailabilityDay

    person = shop["people"][0]
    AvailabilityDay.objects.create(
        employee=person,
        date=MON,
        state="prefer",
        from_time=time(6),
        to_time=time(10),
        from_time_2=time(16),
        to_time_2=time(22),
        one_shift=True,
    )
    [entry] = [a for a in build_problem([shop["period"]], today=TODAY).problem.availability if a.date == MON]
    assert (entry.from_time_2, entry.to_time_2, entry.one_shift) == (time(16), time(22), True)


@pytest.mark.django_db
def test_closed_days_get_no_shifts(shop):
    location = shop["location"]
    LocationClosure.objects.create(location=location, date=MON + timedelta(days=2), note="Inwentaryzacja")
    StaffingException.objects.create(  # a closure wins over a staffing exception on the same day
        location=location,
        date=MON + timedelta(days=2),
        shift_type=shop["shift_type"],
        position=shop["position"],
        count=4,
    )
    slots = build_problem([shop["period"]], today=TODAY).problem.slots
    assert slots and not any(s.date == MON + timedelta(days=2) for s in slots)


@pytest.mark.django_db
def test_experienced_staffing_and_levels_per_position_reach_the_problem(shop):
    location, seller = shop["location"], shop["position"]
    baker = Position.objects.create(location=location, name="Piekarz")
    StaffingRule.objects.filter(location=location, weekday=0).update(experienced=1)
    StaffingException.objects.create(
        location=location,
        date=MON + timedelta(days=1),
        shift_type=shop["shift_type"],
        position=seller,
        count=3,
        experienced=2,
    )
    ewa = shop["people"][1]
    ewa.positions.add(baker)
    EmployeeProfile.objects.filter(pk=ewa.pk).update(experience=3)
    PositionExperience.objects.create(employee=ewa, position=baker, level=1)
    # A level left behind for a position the person no longer has is ignored.
    PositionExperience.objects.create(employee=shop["people"][2], position=baker, level=3)

    problem = build_problem([shop["period"]], today=TODAY).problem
    marked = lambda day: sorted(s.needs_experienced for s in problem.slots if s.date == day)  # noqa: E731
    assert marked(MON) == [False, True]
    assert marked(MON + timedelta(days=1)) == [False, True, True]  # the exception has its own number
    assert marked(MON + timedelta(days=2)) == [False, False]
    person = problem.employee_by_id[str(ewa.pk)]
    assert person.level(str(seller.pk)) == 3 and person.level(str(baker.pk)) == 1
    assert dict(problem.employee_by_id[str(shop["people"][2].pk)].experience_by_position) == {}


@pytest.mark.django_db
def test_the_target_of_a_job_follows_the_days_of_the_period(shop):
    anna, ewa, jan = shop["people"]
    EmployeeProfile.objects.filter(pk=anna.pk).update(target_fte=100)
    EmployeeProfile.objects.filter(pk=ewa.pk).update(target_fte=50, max_hours_month=70)
    EmployeeProfile.objects.filter(pk=jan.pk).update(target_hours_month=62)
    period = SchedulePeriod.objects.create(location=shop["location"], start=date(2026, 12, 28), end=date(2027, 1, 31))

    problem = build_problem([period], today=date(2026, 12, 1)).problem
    targets = {p.pk: problem.target_hours(problem.employee_by_id[str(p.pk)]) for p in shop["people"]}

    december, january = (2026, 12), (2027, 1)
    assert targets[anna.pk] == {december: 32, january: 152}  # four working days, then January without 1.01 and 6.01
    # Half of it, but never above her own maximum: 70 h a month is 9 h on four days of December.
    assert targets[ewa.pk] == {december: pytest.approx(70 * 4 / 31), january: 70}
    assert targets[jan.pk] == {december: 8, january: 62}


@pytest.mark.django_db
def test_flexible_shift_without_hours_stops_the_run_instead_of_hiding_it(shop):
    nameless = ShiftType.objects.create(location=shop["location"], name="Bez godzin", kind=ShiftType.Kind.FLEXIBLE)
    StaffingRule.objects.create(
        location=shop["location"], weekday=2, shift_type=nameless, position=shop["position"], count=1
    )
    run = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST)

    assert run.status == GenerationRun.Status.FAILED
    assert "„Bez godzin”" in run.error and "Uzupełnij godziny" in run.error


@pytest.mark.django_db
def test_rules_of_the_group_with_location_changes_in_one_ordered_list(shop):
    company, location = shop["company"], shop["location"]
    group = LocationGroup.objects.create(company=company, name="Grupa")
    location.group = group
    location.save()
    for position, code in enumerate(["min_rest_between_shifts", "target_hours", "fair_weekends"], start=1):
        RuleSetting.objects.create(group=group, rule_code=code, position=position)
    RuleSetting.objects.create(location=location, rule_code="target_hours", position=1, is_hard=True)
    RuleSetting.objects.create(location=location, rule_code="fair_weekends", position=3, enabled=False)
    RuleSetting.objects.create(location=location, rule_code="max_shifts_per_week", position=2, params={"shifts": 4})
    WeightProfile.objects.create(group=group, manager_share=Decimal("0.85"))

    problem = build_problem([shop["period"]], today=TODAY).problem

    rules = [(r.code, r.rank, r.hard) for r in problem.rules_for(str(location.id))]
    assert rules == [
        ("target_hours", 1, True),  # the location's own setting, first
        ("min_rest_between_shifts", 2, False),
        ("max_shifts_per_week", 3, False),
    ]
    assert problem.weights.manager_share == pytest.approx(0.85)


@pytest.mark.django_db
def test_people_availability_and_requests_are_read(shop):
    anna, ewa, jan = shop["people"]
    jan.is_active = False
    jan.save()
    AvailabilityDay.objects.create(employee=anna, date=MON, state="cannot")
    period = shop["period"]
    base = {"employee": anna, "period": period}
    TextRequest.objects.create(
        **base,
        text="Nie z Ewą",
        status=TextRequest.Status.INTERPRETED,
        interpretation={"type": "unikaj_osoby", "subject_employee": str(ewa.id), "dates": [], "level": "wazne"},
        manager_priority=TextRequest.ManagerPriority.HIGHER,
    )
    TextRequest.objects.create(**base, text="Coś niejasnego", status=TextRequest.Status.NEEDS_MANAGER)
    TextRequest.objects.create(**base, text="Odrzucona", status=TextRequest.Status.REJECTED, manager_rejected=True)
    TextRequest.objects.create(
        **base,
        text="Nie z Janem",
        status=TextRequest.Status.INTERPRETED,
        interpretation={"type": "unikaj_osoby", "subject_employee": str(jan.id), "level": "wazne"},
    )

    problem = build_problem([period], today=TODAY).problem

    assert {e.id for e in problem.employees} == {str(anna.id), str(ewa.id)}  # Jan is switched off
    assert [(a.employee, a.date, a.state) for a in problem.availability] == [(str(anna.id), MON, "cannot")]
    kinds = sorted((r.type, r.manager_priority) for r in problem.requests)
    assert kinds == [
        (RequestType.AVOID_PERSON, "higher"),
        (RequestType.OTHER, "normal"),  # unclear: left to the manager
        (RequestType.OTHER, "normal"),  # about someone not in the schedule
    ]


@pytest.mark.django_db
def test_published_version_pins_frozen_days_and_other_periods(shop):
    anna, ewa, _ = shop["people"]
    period = shop["period"]
    built = build_problem([period], today=TODAY)
    version = ScheduleVersion.objects.create(period=period, number=1, status=ScheduleVersion.Status.PUBLISHED)
    for i, slot in enumerate(sorted(built.problem.slots, key=lambda s: s.id)):
        source = built.sources[slot.id]
        shift = Shift.objects.create(
            version=version,
            location_id=source.location_id,
            date=slot.date,
            shift_type_id=source.shift_type_id,
            position_id=source.position_id,
            start_at=slot.start,
            end_at=slot.end,
            slot_key=slot.id,
        )
        Assignment.objects.create(shift=shift, employee=anna if i % 2 else ewa, pinned=i == 0)
    # The previous week, published: Anna worked late on Sunday.
    previous = SchedulePeriod.objects.create(
        location=shop["location"], start=MON - timedelta(days=7), end=MON - timedelta(days=1)
    )
    old = ScheduleVersion.objects.create(period=previous, number=1, status=ScheduleVersion.Status.PUBLISHED)
    sunday = MON - timedelta(days=1)
    shift = Shift.objects.create(
        version=old,
        location=shop["location"],
        date=sunday,
        shift_type=shop["shift_type"],
        position=shop["position"],
        start_at=timezone.make_aware(timezone.datetime.combine(sunday, time(14))),
        end_at=timezone.make_aware(timezone.datetime.combine(sunday, time(22))),
        slot_key="old",
    )
    Assignment.objects.create(shift=shift, employee=anna)

    # Three days into the period: Monday–Wednesday are frozen and keep the published shifts.
    problem = build_problem([period], today=MON + timedelta(days=3)).problem

    assert len(problem.published) == len(built.problem.slots)
    assert len(problem.pinned) == 1
    assert problem.frozen_before == MON + timedelta(days=3)
    assert [(e.employee, e.date) for e in problem.external_shifts] == [(str(anna.id), sunday)]


@pytest.mark.django_db
def test_periods_of_different_dates_or_groups_are_refused(shop, make_company):
    other = SchedulePeriod.objects.create(
        location=make_company("B")["location"], start=MON, end=MON + timedelta(days=6)
    )
    with pytest.raises(BuildError):
        build_problem([shop["period"], other])


# ----------------------------------------------------------------- the API


@pytest.mark.django_db
def test_generate_saves_a_run_and_defers_the_job_together(api, shop):
    api.login(shop["manager"])

    response = generate(api, shop["period"])

    assert response.status_code == 202, response.json()
    [body] = response.json()
    assert body["status"] == "queued" and body["versions"] == []
    run = GenerationRun.objects.get(pk=body["id"])
    job = ProcrastinateJob.objects.get(task_name="scheduling.solve_schedule")
    assert job.queue_name == "solver" and job.args == {"run_id": str(run.pk)}

    again = generate(api, shop["period"])
    assert again.status_code == 409
    assert not run.different and body["different"] is False


@pytest.mark.django_db
def test_generate_differently_from_the_api(api, shop):
    api.login(shop["manager"])

    response = api.post("/api/periods/generate", {"period_ids": [str(shop["period"].id)], "different": True})

    assert response.status_code == 202, response.json()
    [body] = response.json()
    assert body["different"] is True
    assert GenerationRun.objects.get(pk=body["id"]).different


@pytest.mark.django_db
def test_arranging_again_and_again_is_never_limited(api, shop):
    api.login(shop["manager"])
    for _ in range(5):
        assert generate(api, shop["period"]).status_code == 202
        GenerationRun.objects.update(status=GenerationRun.Status.SUCCEEDED)

    assert GenerationRun.objects.count() == 5


@pytest.mark.django_db
def test_read_only_company_and_employees_cannot_generate(api, shop, subscribe):
    api.login(shop["worker"])
    assert generate(api, shop["period"]).status_code == 403
    subscribe(shop["company"], days=-1)
    api.login(shop["manager"])
    assert generate(api, shop["period"]).status_code == 402
    assert not GenerationRun.objects.exists()


@pytest.mark.django_db
def test_other_company_gets_404_on_every_scheduling_endpoint(api, shop, make_company):
    run = request_generation(_ctx(shop), [shop["period"]])[0]
    stranger = make_company("Obca")
    api.login(stranger["manager"])

    assert generate(api, shop["period"]).status_code == 404
    assert api.get(f"/api/generation-runs/{run.pk}").status_code == 404
    assert api.get(f"/api/locations/{shop['location'].id}/periods").status_code == 404
    response = api.post(
        f"/api/locations/{shop['location'].id}/periods",
        {"start": str(MON + timedelta(28)), "end": str(MON + timedelta(34))},
    )
    assert response.status_code == 404
    # Mixing a period of another company into a request is a 404 too.
    own = SchedulePeriod.objects.create(location=stranger["location"], start=MON, end=MON + timedelta(days=6))
    assert generate(api, own, shop["period"]).status_code == 404


@pytest.mark.django_db
def test_create_and_list_periods(api, shop):
    api.login(shop["manager"])
    url = f"/api/locations/{shop['location'].id}/periods"

    created = api.post(url, {"start": str(MON + timedelta(28)), "end": str(MON + timedelta(34))})
    overlapping = api.post(url, {"start": str(MON + timedelta(34)), "end": str(MON + timedelta(40))})
    backwards = api.post(url, {"start": str(MON + timedelta(34)), "end": str(MON + timedelta(28))})
    listed = api.get(url).json()

    assert created.status_code == 201 and created.json()["status"] == "collecting"
    assert overlapping.status_code == 409
    assert backwards.status_code == 400
    assert [p["start"] for p in listed] == [str(MON + timedelta(28)), str(MON)]


def _ctx(data):
    from apps.tenancy.context import TenantContext

    membership = Membership.objects.get(user=data["manager"], company=data["company"])
    return TenantContext(company=data["company"], membership=membership)


# ----------------------------------------------------------------- running a generation


@pytest.mark.django_db(transaction=True)
def test_worker_arranges_the_schedule_and_saves_a_draft_version(api, shop, settings):
    settings.SOLVER_TIME_LIMIT_S = 3
    settings.SOLVER_WORKERS = 4
    api.login(shop["manager"])
    with transaction.atomic():
        run_id = generate(api, shop["period"]).json()[0]["id"]

    worker_app = app.with_connector(app.connector.get_worker_connector())
    worker_app.run_worker(queues=["solver"], wait=False, install_signal_handlers=False, listen_notify=False)

    body = api.get(f"/api/generation-runs/{run_id}").json()
    assert body["status"] == "succeeded", body["error"]
    assert body["solver_status"] in ("optimal", "feasible")
    [version] = body["versions"]
    assert version["number"] == 1 and version["is_complete"]
    assert version["scores"]["holes"] == 0 and version["scores"]["slots"] == 12
    assert version["scores"]["hard_violations"] == 0
    saved = ScheduleVersion.objects.get(pk=version["id"])
    assert saved.status == ScheduleVersion.Status.DRAFT
    assert Assignment.objects.filter(shift__version=saved, employee__isnull=False).count() == 12
    shop["period"].refresh_from_db()
    assert shop["period"].status == SchedulePeriod.Status.DRAFT
    periods = api.get(f"/api/locations/{shop['location'].id}/periods").json()
    assert periods[0]["latest_version_id"] == version["id"]


@pytest.mark.django_db
def test_the_screen_that_waits_knows_what_is_being_arranged(api, shop, monkeypatch):
    """Numbers of the problem the solver really gets, already there while it works; none while the run is queued."""
    from engine import solver

    first, second, off = shop["people"]
    off.is_active = False
    off.save()
    RuleSetting.objects.create(location=shop["location"], rule_code="target_hours", position=1)
    RuleSetting.objects.create(location=shop["location"], rule_code="fair_weekends", position=2, enabled=False)
    AvailabilitySubmission.objects.create(period=shop["period"], employee=first)
    AvailabilitySubmission.objects.create(period=shop["period"], employee=off)  # switched off: counts on no side
    version = ScheduleVersion.objects.create(period=shop["period"], number=1)
    shift = Shift.objects.create(
        version=version,
        location=shop["location"],
        position=shop["position"],
        shift_type=shop["shift_type"],
        date=MON,
        start_at=timezone.make_aware(datetime.combine(MON, time(6))),
        end_at=timezone.make_aware(datetime.combine(MON, time(14))),
        slot_key=slot_key(MON, str(shop["shift_type"].id), str(shop["position"].id), 1),
    )
    Assignment.objects.create(shift=shift, employee=second, pinned=True)
    api.login(shop["manager"])
    run_id = generate(api, shop["period"]).json()[0]["id"]
    assert api.get(f"/api/generation-runs/{run_id}").json()["facts"] is None

    seen = []
    solve = solver.solve

    def watched(*args, **kwargs):
        seen.append(api.get(f"/api/generation-runs/{run_id}").json())
        return solve(*args, **kwargs)

    monkeypatch.setattr(solver, "solve", watched)
    run_generation(run_id, **FAST)

    assert seen[0]["status"] == "running"
    assert seen[0]["facts"] == {"shifts": 11, "people": 2, "answered": 1, "rules": 1}


@pytest.mark.django_db
def test_a_long_list_of_periods_costs_as_many_queries_as_a_short_one(api, shop):
    """A location with weekly schedules has 52 periods after a year, and each of them took eight more queries."""
    location, people = shop["location"], shop["people"]
    StaffingRule.objects.filter(weekday=2).update(experienced=1)  # nobody here is experienced
    api.login(shop["manager"])

    def periods():
        with CaptureQueriesContext(connection) as asked:
            rows = api.get(f"/api/locations/{location.id}/periods").json()
        return rows, len(asked)

    def add(week):
        start = MON + timedelta(days=7 * week)
        return SchedulePeriod.objects.create(location=location, start=start, end=start + timedelta(days=6))

    AvailabilitySubmission.objects.create(employee=people[0], period=shop["period"])
    corrected = add(1)
    published = ScheduleVersion.objects.create(period=corrected, number=1, status="published")
    draft = ScheduleVersion.objects.create(period=corrected, number=2, status="draft")
    for version in (published, draft):
        for place in range(3):
            shift = Shift.objects.create(
                version=version,
                location=location,
                date=corrected.start,
                shift_type=shop["shift_type"],
                position=shop["position"],
                start_at=datetime(2026, 1, 1, 6, tzinfo=UTC),
                end_at=datetime(2026, 1, 1, 14, tzinfo=UTC),
                slot_key=f"{place}",
            )
            Assignment.objects.create(shift=shift, employee=people[place], manual=True, pinned=place == 0)
    busy = add(2)
    old, run = (GenerationRun.objects.create(location=location, status=s) for s in ("failed", "queued"))
    for each in (old, run):
        each.periods.set([busy])
    few, asked = periods()
    for week in range(3, 12):
        add(week)
    many, asked_for_many = periods()

    assert len(many) == len(few) + 9 == 12 and asked_for_many <= asked
    assert many[-3:] == few  # newest first
    by_id = {p["id"]: p for p in many}
    assert by_id[str(shop["period"].pk)]["missing_availability"] == len(people) - 1
    second = by_id[str(corrected.pk)]
    assert (second["published_version_id"], second["latest_version_id"]) == (str(published.pk), str(draft.pk))
    assert (second["latest_version_status"], second["manual_changes"]) == ("draft", 2)
    assert (second["active_run_id"], second["missing_availability"]) == (None, len(people))
    assert by_id[str(busy.pk)]["active_run_id"] == str(run.pk)
    assert by_id[str(busy.pk)]["latest_version_id"] is None and by_id[str(busy.pk)]["manual_changes"] == 0
    for period in many:
        wednesday = date.fromisoformat(period["start"]) + timedelta(days=2)
        assert [short["day"] for short in period["experienced_short"]] == [wednesday.isoformat()]


@pytest.mark.django_db
def test_generation_without_shifts_to_fill_fails(shop):
    StaffingRule.objects.all().delete()
    run = request_generation(_ctx(shop), [shop["period"]])[0]

    run = run_generation(run.pk, **FAST)

    assert run.status == GenerationRun.Status.FAILED
    assert "nie ma żadnych zmian" in run.error
    assert run_generation(run.pk, **FAST).status == GenerationRun.Status.FAILED  # a second run does nothing


@pytest.mark.django_db
def test_impossible_no_exceptions_rule_fails_with_an_explanation(shop):
    anna = shop["people"][0]
    anna.target_hours_month = 160  # 37 h in this week, but there are at most 7 mornings of 8 h minus "cannot"
    anna.save()
    AvailabilityDay.objects.bulk_create(
        AvailabilityDay(company=shop["company"], employee=anna, date=MON + timedelta(days=d), state="cannot")
        for d in range(4)
    )
    RuleSetting.objects.create(location=shop["location"], rule_code="target_hours", position=1, is_hard=True)
    run = request_generation(_ctx(shop), [shop["period"]])[0]

    run = run_generation(run.pk, **FAST)

    assert run.status == GenerationRun.Status.FAILED
    assert run.solver_status == GenerationRun.SolverStatus.INFEASIBLE
    assert "„Cel godzin”" in run.error
    assert not ScheduleVersion.objects.exists()


@pytest.mark.django_db
def test_holes_when_people_are_missing(shop):
    for person in shop["people"][1:]:
        person.positions.clear()
    run = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST)

    version = run.versions.get()
    assert run.status == GenerationRun.Status.SUCCEEDED
    assert not version.is_complete
    assert version.scores["holes"] == 12 - 7  # one person, at most one shift a day
    assert Assignment.objects.filter(shift__version=version, employee__isnull=True).count() == 5


@pytest.mark.django_db
def test_stale_runs_are_failed(shop):
    run = request_generation(_ctx(shop), [shop["period"]])[0]
    GenerationRun.objects.filter(pk=run.pk).update(
        status=GenerationRun.Status.RUNNING, started_at=timezone.now() - timedelta(hours=1)
    )

    assert fail_stale_runs() == 1

    run.refresh_from_db()
    assert run.status == GenerationRun.Status.FAILED


def _person_shifts(version) -> set:
    rows = Assignment.objects.filter(shift__version=version, employee__isnull=False)
    return set(rows.values_list("shift__date", "shift__shift_type", "shift__position", "employee"))


@pytest.mark.django_db
def test_arranging_differently_gives_other_people_and_says_how_many(shop):
    period = shop["period"]
    first = run_generation(request_generation(_ctx(shop), [period])[0].pk, **FAST).versions.get()
    again = run_generation(request_generation(_ctx(shop), [period])[0].pk, **FAST).versions.get()

    run = request_generation(_ctx(shop), [period], different=True)[0]
    assert run.different
    third = run_generation(run.pk, **FAST).versions.get()

    for earlier in (first, again):
        changed = len(_person_shifts(earlier) - _person_shifts(third))
        assert changed >= math.ceil(DIFFERENT_SHARE * 12)
    assert third.scores["holes"] == 0
    changed = len(_person_shifts(again) - _person_shifts(third))
    [note] = [note for note in third.scores["notes"] if "inaczej" in note]
    assert note.startswith(
        f"Ułożony inaczej niż wersja 2: inne osoby na {changed} z 12 zmian. "
        "Od starszych wersji też różni się co najmniej co trzecią zmianą."
    )
    assert not any("inaczej" in note for note in again.scores["notes"])


@pytest.mark.django_db
def test_the_notes_say_when_rules_or_requests_came_out_lower(shop):
    from apps.scheduling.generation import _difference_notes
    from engine.scoring import Scores

    period = shop["period"]
    first = run_generation(request_generation(_ctx(shop), [period])[0].pk, **FAST).versions.get()
    first.scores = {**first.scores, "manager_rules": 90.0, "employee_requests": 75.31}
    rows = Assignment.objects.filter(shift__version=first).values_list("shift__slot_key", "employee")
    schedule = {key: str(e) if e else None for key, e in rows}
    built = build_problem([period])

    def notes(manager_rules, employee_requests):
        scores = Scores(12, 12, manager_rules, employee_requests, 0, 0)
        return _difference_notes(built.problem, [(first, schedule)], schedule, {}, scores)[0]

    assert notes(85.54, 75.31).endswith("Słabiej niż w wersji 1: zasady kierownika 85,5 % zamiast 90 %.")
    assert notes(85.54, 70.0).endswith(
        "Słabiej niż w wersji 1: zasady kierownika 85,5 % zamiast 90 %, prośby pracowników 70 % zamiast 75,3 %."
    )
    assert "Słabiej" not in notes(90.0, 80.0)


@pytest.mark.django_db
def test_arranging_differently_again_and_again_compares_with_every_version(shop, monkeypatch):
    # Clicking "Ułóż inaczej" until it fits: each new schedule is kept away from all earlier ones, not the last three.
    from engine import solver

    period = shop["period"]
    versions = [run_generation(request_generation(_ctx(shop), [period])[0].pk, **FAST).versions.get() for _ in range(5)]
    given = {}
    solve = solver.solve

    def spy(*args, **kwargs):
        given.update(kwargs)
        return solve(*args, **kwargs)

    monkeypatch.setattr(solver, "solve", spy)
    run_generation(request_generation(_ctx(shop), [period], different=True)[0].pk, **FAST)

    def schedule(version):
        rows = Assignment.objects.filter(shift__version=version).values_list("shift__slot_key", "employee")
        return {key: str(e) if e else None for key, e in rows}

    assert given["diversity_from"] == [schedule(v) for v in reversed(versions)]
    assert given["min_difference"] == DIFFERENT_SHARE


@pytest.mark.django_db
def test_arranging_differently_keeps_pins_and_says_when_it_could_not_differ_more(shop):
    period = shop["period"]
    first = run_generation(request_generation(_ctx(shop), [period])[0].pk, **FAST).versions.get()
    # Everything but Monday pinned: only the two Monday places can change, and there are three people.
    Assignment.objects.filter(shift__version=first).exclude(shift__date=MON).update(pinned=True)
    pinned = dict(
        Assignment.objects.filter(shift__version=first, pinned=True).values_list("shift__slot_key", "employee")
    )

    run = request_generation(_ctx(shop), [period], different=True)[0]
    second = run_generation(run.pk, **FAST).versions.get()

    after = dict(Assignment.objects.filter(shift__version=second).values_list("shift__slot_key", "employee"))
    assert all(after[key] == employee for key, employee in pinned.items())
    monday = {e for (day, _, _, e) in _person_shifts(first) if day == MON}
    assert len(monday - {e for (day, _, _, e) in _person_shifts(second) if day == MON}) == 1
    assert "Ułożony inaczej niż wersja 1: inne osoby na 1 z 2 zmian." in second.scores["notes"]


@pytest.mark.django_db
def test_regenerating_a_published_schedule_mid_period_keeps_the_past_and_most_of_the_rest(shop):
    period = shop["period"]
    first = run_generation(request_generation(_ctx(shop), [period])[0].pk, **FAST).versions.get()
    ScheduleVersion.objects.filter(pk=first.pk).update(status=ScheduleVersion.Status.PUBLISHED)
    before = dict(Assignment.objects.filter(shift__version=first).values_list("shift__slot_key", "employee"))
    # Ewa cannot work on Friday any more; we are on Wednesday.
    ewa = shop["people"][1]
    AvailabilityDay.objects.create(employee=ewa, date=MON + timedelta(days=4), state="cannot")

    run = run_generation(request_generation(_ctx(shop), [period])[0].pk, today=MON + timedelta(days=2), **FAST)

    second = run.versions.get()
    after = dict(Assignment.objects.filter(shift__version=second).values_list("shift__slot_key", "employee"))
    assert second.number == 2
    assert set(after) == set(before)
    past = [k for k in before if date.fromisoformat(k[:10]) < MON + timedelta(days=2)]
    assert all(after[k] == before[k] for k in past)
    changed = [k for k in before if after[k] != before[k]]
    assert len(changed) <= 2  # Ewa's Friday shift and at most one swap
    assert second.scores["stability_changes"] == len(changed)


@pytest.mark.django_db
def test_arrange_all_runs_each_demo_bakery_on_its_own():
    from apps.core.demo_data import BAKERY_COMPANY_ID, create_demo_data
    from apps.tenancy.context import TenantContext

    create_demo_data(today=TODAY)
    periods = list(SchedulePeriod.objects.filter(company_id=BAKERY_COMPANY_ID).select_related("location"))
    manager = Membership.objects.get(company_id=BAKERY_COMPANY_ID, role="owner")

    runs = request_generation(TenantContext(company=manager.company, membership=manager), periods)

    assert len(runs) == 4
    worked = set()
    for run in runs:
        run = run_generation(run.pk, time_limit_s=8, workers=4, today=TODAY)
        assert run.status == GenerationRun.Status.SUCCEEDED, run.error
        [period] = run.periods.all()
        assert run.location_id == period.location_id and run.group_id is None
        version = run.versions.get()
        schedule = {
            key: str(employee) if employee else None
            for key, employee in Assignment.objects.filter(shift__version=version).values_list(
                "shift__slot_key", "employee"
            )
        }
        report = validate(build_problem([period], today=TODAY).problem, schedule)
        assert report.ok
        worked |= {e for e, hours in report.hours.items() if hours > 0}
    # Full-time people (one shift lead and one baker per bakery) are in the schedule.
    full_time = EmployeeProfile.objects.filter(company_id=BAKERY_COMPANY_ID, max_hours_month=184)
    assert {str(e.id) for e in full_time} <= worked


@pytest.mark.django_db
def test_manager_cancels_a_queued_generation(api, shop):
    api.login(shop["manager"])
    run_id = generate(api, shop["period"]).json()[0]["id"]

    response = api.post(f"/api/generation-runs/{run_id}/cancel")

    assert response.status_code == 200, response.content
    assert response.json()["status"] == "cancelled"
    periods = api.get(f"/api/locations/{shop['location'].id}/periods").json()
    assert periods[0]["active_run_id"] is None
    # The worker finds the job later and leaves the cancelled run alone.
    assert run_generation(run_id, **FAST).status == GenerationRun.Status.CANCELLED
    assert not ScheduleVersion.objects.exists()
    assert api.post(f"/api/generation-runs/{run_id}/cancel").status_code == 409
    assert generate(api, shop["period"]).status_code == 202  # arranging again is possible at once


@pytest.mark.django_db
def test_cancelling_while_the_solver_works_saves_nothing(shop):
    run = request_generation(_ctx(shop), [shop["period"]])[0]

    def manager_cancels() -> bool:
        cancel_generation(_ctx(shop), GenerationRun.objects.get(pk=run.pk))
        return True  # the solver hears about it

    run = run_generation(run.pk, **FAST, should_stop=manager_cancels)

    assert run.status == GenerationRun.Status.CANCELLED
    assert not ScheduleVersion.objects.exists()
    shop["period"].refresh_from_db()
    assert shop["period"].status == SchedulePeriod.Status.COLLECTING


@pytest.mark.django_db
def test_a_result_that_arrives_after_the_cancel_is_dropped(shop):
    run = request_generation(_ctx(shop), [shop["period"]])[0]
    cancelled = []

    def cancelled_too_late_for_the_solver() -> bool:
        if not cancelled:
            cancelled.append(cancel_generation(_ctx(shop), GenerationRun.objects.get(pk=run.pk)))
        return False

    run = run_generation(run.pk, **FAST, should_stop=cancelled_too_late_for_the_solver)

    assert run.status == GenerationRun.Status.CANCELLED
    assert not ScheduleVersion.objects.exists()


@pytest.mark.django_db
def test_cancel_is_for_managers_of_a_writable_company_only(api, shop, make_company, subscribe):
    run = request_generation(_ctx(shop), [shop["period"]])[0]
    api.login(shop["worker"])
    assert api.post(f"/api/generation-runs/{run.pk}/cancel").status_code == 403
    api.login(make_company("Obca")["manager"])
    assert api.post(f"/api/generation-runs/{run.pk}/cancel").status_code == 404
    subscribe(shop["company"], days=-1)
    api.login(shop["manager"])
    assert api.post(f"/api/generation-runs/{run.pk}/cancel").status_code == 402
    run.refresh_from_db()
    assert run.status == GenerationRun.Status.QUEUED


@pytest.mark.django_db
def test_period_warns_when_staffing_needs_more_experienced_people_than_the_location_has(api, shop):
    location, seller, period = shop["location"], shop["position"], shop["period"]
    api.login(shop["manager"])
    periods = lambda: api.get(f"/api/locations/{location.id}/periods").json()  # noqa: E731
    overview = lambda: api.get(f"/api/manager/overview?company_id={shop['company'].id}").json()  # noqa: E731
    assert periods()[0]["experienced_short"] == []

    # Mondays need 1 experienced seller and nobody is experienced.
    StaffingRule.objects.filter(location=location, weekday=0).update(experienced=1)
    assert periods()[0]["experienced_short"] == [
        {
            "position_id": str(seller.id),
            "position_name": seller.name,
            "needed": 1,
            "available": 0,
            "day": str(MON),
            "shift_name": shop["shift_type"].name,
        }
    ]
    assert overview()["locations"][0]["period"]["experienced_short"][0]["needed"] == 1

    # One experienced person is enough for the usual days, but not for a day that needs two at once.
    ewa, jan = shop["people"][1], shop["people"][2]
    EmployeeProfile.objects.filter(pk=ewa.pk).update(experience=3)
    assert periods()[0]["experienced_short"] == []
    StaffingException.objects.create(
        location=location,
        date=MON + timedelta(days=2),
        shift_type=shop["shift_type"],
        position=seller,
        count=3,
        experienced=2,
    )
    assert [(row["needed"], row["available"], row["day"]) for row in periods()[0]["experienced_short"]] == [
        (2, 1, str(MON + timedelta(days=2)))
    ]

    # The level on the position counts, not the person's default; people who left do not count.
    EmployeeProfile.objects.filter(pk=jan.pk).update(experience=3)
    PositionExperience.objects.create(employee=jan, position=seller, level=2)
    assert len(periods()[0]["experienced_short"]) == 1
    PositionExperience.objects.filter(employee=jan).update(level=3)
    EmployeeProfile.objects.filter(pk=jan.pk).update(experience=1)
    assert periods()[0]["experienced_short"] == []
    EmployeeProfile.objects.filter(pk=jan.pk).update(is_active=False)
    assert len(periods()[0]["experienced_short"]) == 1

    # An exception outside the period, or one that replaces the only Monday, changes what is needed.
    StaffingException.objects.all().delete()
    StaffingException.objects.create(
        location=location,
        date=period.end + timedelta(days=3),
        shift_type=shop["shift_type"],
        position=seller,
        count=3,
        experienced=3,
    )
    assert periods()[0]["experienced_short"] == []
    EmployeeProfile.objects.filter(pk=ewa.pk).update(experience=2)
    assert len(periods()[0]["experienced_short"]) == 1
    StaffingException.objects.create(
        location=location, date=MON, shift_type=shop["shift_type"], position=seller, count=2
    )
    assert periods()[0]["experienced_short"] == []
