"""Hours worked in a month, from published schedules, split by location, with the pay; also as a CSV file for
payroll.

The schedule has the approved hours of a shift (overtime, leaving early; `apps.worktime`). Pay is
those hours times the rate of each shift on its day, plus supplements (`apps.pay.services`)."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db.models import Max
from django.http import HttpResponse
from ninja import Field, Router, Schema

from apps.accounts.models import bank_account_text
from apps.core.csv_file import csv_file
from apps.core.months import month_range
from apps.core.names import by_surname, polish_order
from apps.core.schemas import ErrorOut
from apps.pay.services import Pay, PayRules, amounts_total
from apps.scheduling.models import Assignment, ScheduleVersion
from apps.tenancy.context import TenantContext, tenant_context
from apps.worktime.services import worked_hours

router = Router(tags=["reports"])

# Employee id -> day -> hours that count; a shift belongs to the day it starts on. Days without a shift are left out.
HoursByDay = dict[UUID, dict[date, float]]

WEEKDAYS = ("pon", "wt", "śr", "czw", "pt", "sob", "nd")

ELSEWHERE_NOTE = "pracuje też w lokalach, których nie prowadzisz; suma niepełna"


class LocationColumnOut(Schema):
    id: UUID
    name: str


class LocationHoursOut(Schema):
    location_id: UUID
    hours: float


class WeekHoursOut(Schema):
    """A week from Monday to Sunday, or the part of it inside the days of the report."""

    start: date
    end: date
    # Hours of everybody in the report.
    hours: float


class EmployeeHoursOut(Schema):
    employee_id: UUID
    name: str
    home_location_name: str
    shifts: int
    # Hours of the published schedule, with approved changes of them (overtime, a shorter shift).
    total: float
    # Of the total: hours above the schedule (approved overtime) and hours below it (shorter shifts), both >= 0.
    longer: float = 0
    shorter: float = 0
    by_location: list[LocationHoursOut]
    # Of the total: hours in each of the report's `weeks`, in their order (0: none). They add up to the total.
    by_week: list[float] = Field(default_factory=list)
    # Also worked this month in locations this manager does not run: the total here is not the whole month.
    elsewhere: bool
    # Pay in złoty before tax (hours that count × the shift's rate, plus supplements); None when no shift had a rate.
    pay: float | None = None
    # Of `pay`: the supplements (e.g. for nights).
    supplements_pay: float | None = None
    # Hours on shifts without a rate (not in `pay`).
    unpriced_hours: float = 0
    # Where to send the pay (as written, any bank; "" when the person has not given it).
    bank_account: str = ""


class HoursReportOut(Schema):
    month: str
    locations: list[LocationColumnOut]
    rows: list[EmployeeHoursOut]
    # Every week of the report, also one without a shift; a week on the turn of the month has only this month's days.
    weeks: list[WeekHoursOut] = Field(default_factory=list)
    total: float
    # Sum of the people's pay; None when no shift of the month had a rate (the screen then says where to set one).
    pay: float | None = None
    supplements_pay: float | None = None
    unpriced_hours: float = 0
    # The newest month with published shifts ("YYYY-MM"; None: nothing published yet), so an empty month can
    # point there.
    latest_month: str | None


def _staffed_assignments(ctx: TenantContext, locations: list, first: date, nxt: date) -> list[Assignment]:
    """Staffed shifts of published schedules in these locations, from `first` to the day before `nxt`."""
    return list(
        ctx.qs(Assignment)
        .filter(
            employee__isnull=False,
            shift__version__status=ScheduleVersion.Status.PUBLISHED,
            shift__location__in=locations,
            shift__date__gte=first,
            shift__date__lt=nxt,
        )
        .select_related(
            "shift__version",
            "shift__position",
            "shift__location",
            "employee__membership__user",
            "employee__home_location",
        )
    )


def parts_between(ctx: TenantContext, first: date, nxt: date, daily: str | None = None) -> dict[str, Any]:
    """The same hours and pay as the report from `first` to the day before `nxt`, added up per location, per position
    of a location (what a shift was for, not what else the person can do), for the location with id `daily` also per
    day, and per position of each person (`by_person`: employee id -> rows). For the assistant's `hours_report`."""
    ctx.require_manager()
    locations = list(ctx.managed_locations().order_by("name"))
    rows = _staffed_assignments(ctx, locations, first, nxt)
    worked, rules = worked_hours(rows), PayRules(rows)
    # Each part keeps its people apart: the report rounds per person, and these sums must equal its own.
    parts: dict[tuple[str, ...], dict[Any, tuple[Pay, list[float]]]] = defaultdict(
        lambda: defaultdict(lambda: (Pay(), []))
    )
    for assignment in rows:
        shift, counted = assignment.shift, worked[assignment.pk]
        keys = [
            ("location", shift.location.name),
            ("position", shift.location.name, shift.position.name),
            ("person", str(assignment.employee_id), shift.position.name),
        ]
        if str(shift.location_id) == daily:
            keys.append(("date", shift.date.isoformat()))
        for key in keys:
            pay, seconds = parts[key][assignment.employee_id]
            rules.add(pay, assignment, counted)
            seconds.append(counted.seconds)

    def sums(key: tuple[str, ...]) -> dict[str, Any]:
        people = parts[key].values()
        return {
            "shifts": sum(len(seconds) for _, seconds in people),
            "hours": round(sum(round(sum(seconds) / 3600, 2) for _, seconds in people), 2),
            "pay": amounts_total(pay.amount for pay, _ in people),
            "supplements_pay": amounts_total(pay.supplements for pay, _ in people),
            "unpriced_hours": round(sum(pay.unpriced_seconds for pay, _ in people) / 3600, 2),
        }

    by_person: dict[str, list[dict]] = defaultdict(list)
    for key in sorted(k for k in parts if k[0] == "person"):
        by_person[key[1]].append({"position": key[2], **sums(key)})
    return {
        "by_location": [{"location": key[1], **sums(key)} for key in sorted(parts) if key[0] == "location"],
        "by_position": [
            {"location": key[1], "position": key[2], **sums(key)} for key in sorted(parts) if key[0] == "position"
        ],
        "by_day": [{"date": key[1], **sums(key)} for key in sorted(parts) if key[0] == "date"],
        "by_person": dict(by_person),
    }


def report_between(ctx: TenantContext, first: date, nxt: date) -> HoursReportOut:
    """The report of the days from `first` to the day before `nxt` (`month`: the one of the first day)."""
    return _report_and_days(ctx, first, nxt)[0]


def _report_and_days(ctx: TenantContext, first: date, nxt: date) -> tuple[HoursReportOut, HoursByDay]:
    """The report and, from the same shifts, the hours of each person on each day."""
    ctx.require_manager()
    locations = list(ctx.managed_locations().order_by("name"))
    rows = _staffed_assignments(ctx, locations, first, nxt)
    worked = worked_hours(rows)
    rules = PayRules(rows)
    day_seconds: dict = defaultdict(lambda: defaultdict(float))
    pay: dict = defaultdict(Pay)
    seconds: dict = defaultdict(lambda: defaultdict(float))  # summed first, rounded once
    shifts: dict = defaultdict(int)
    longer: dict = defaultdict(int)  # minutes
    shorter: dict = defaultdict(int)
    people = {}
    for assignment in rows:
        shift, counted = assignment.shift, worked[assignment.pk]
        seconds[assignment.employee_id][shift.location_id] += counted.seconds
        day_seconds[assignment.employee_id][shift.date] += counted.seconds
        rules.add(pay[assignment.employee_id], assignment, counted)
        difference = counted.difference_minutes
        if difference > 0:
            longer[assignment.employee_id] += difference
        else:
            shorter[assignment.employee_id] -= difference
        shifts[assignment.employee_id] += 1
        people[assignment.employee_id] = assignment.employee
    elsewhere = set(
        ctx.qs(Assignment)
        .filter(
            employee_id__in=list(people),
            shift__version__status=ScheduleVersion.Status.PUBLISHED,
            shift__date__gte=first,
            shift__date__lt=nxt,
        )
        .exclude(shift__location__in=locations)
        .values_list("employee_id", flat=True)
    )
    hours = {
        employee_id: {location_id: value / 3600 for location_id, value in by_location.items()}
        for employee_id, by_location in seconds.items()
    }
    used = [loc for loc in locations if any(loc.pk in h for h in hours.values())]
    by_day = {employee_id: _rounded_days(days) for employee_id, days in day_seconds.items()}
    weeks = _weeks(first, nxt)
    result = []
    # By the main location, then by surname, as every list of people.
    listed = sorted(
        people.items(), key=lambda p: (polish_order(p[1].home_location.name), by_surname(p[1].membership.user))
    )
    for employee_id, profile in listed:
        result.append(
            EmployeeHoursOut(
                employee_id=employee_id,
                name=profile.membership.user.full_name or "Bez imienia",
                home_location_name=profile.home_location.name,
                shifts=shifts[employee_id],
                total=round(sum(hours[employee_id].values()), 2),
                longer=round(longer[employee_id] / 60, 2),
                shorter=round(shorter[employee_id] / 60, 2),
                by_location=[
                    LocationHoursOut(location_id=loc.pk, hours=round(hours[employee_id][loc.pk], 2))
                    for loc in used
                    if hours[employee_id].get(loc.pk)
                ],
                by_week=[
                    round(sum(value for day, value in by_day[employee_id].items() if start <= day <= end), 2)
                    for start, end in weeks
                ],
                elsewhere=employee_id in elsewhere,
                pay=pay[employee_id].amount,
                supplements_pay=pay[employee_id].supplements,
                unpriced_hours=pay[employee_id].unpriced_hours,
                bank_account=profile.membership.user.bank_account,
            )
        )
    latest = (
        ctx.qs(Assignment)
        .filter(
            employee__isnull=False,
            shift__version__status=ScheduleVersion.Status.PUBLISHED,
            shift__location__in=locations,
        )
        .aggregate(day=Max("shift__date"))["day"]
    )
    report = HoursReportOut(
        month=f"{first:%Y-%m}",
        locations=[LocationColumnOut(id=loc.pk, name=loc.name) for loc in used],
        rows=result,
        weeks=[
            WeekHoursOut(start=start, end=end, hours=round(sum(row.by_week[n] for row in result), 2))
            for n, (start, end) in enumerate(weeks)
        ],
        total=round(sum(r.total for r in result), 2),
        latest_month=f"{latest:%Y-%m}" if latest else None,
        pay=amounts_total(r.pay for r in result),
        supplements_pay=amounts_total(r.supplements_pay for r in result),
        unpriced_hours=round(sum(p.unpriced_seconds for p in pay.values()) / 3600, 2),
    )
    return report, by_day


def _weeks(first: date, nxt: date) -> list[tuple[date, date]]:
    """Weeks from Monday to Sunday between `first` and the day before `nxt`, cut to these days."""
    result, start = [], first
    while start < nxt:
        end = min(start + timedelta(days=6 - start.weekday()), nxt - timedelta(days=1))
        result.append((start, end))
        start = end + timedelta(days=1)
    return result


def _rounded_days(seconds: dict[date, float]) -> dict[date, float]:
    """Hours of each day that add up to the person's total, rounded once: three days of 7 h 20 min are 22.00 h, so they
    read 7.33, 7.34 and 7.33. Each day is the step of the rounded running sum, at most 0.01 h from its own hours."""
    result, running, before = {}, 0.0, 0.0
    for day in sorted(seconds):
        running += seconds[day]
        now = round(running / 3600, 2)
        result[day] = round(now - before, 2)
        before = now
    return result


@router.get("/reports/hours", response={200: HoursReportOut, 400: ErrorOut, 403: ErrorOut, 404: ErrorOut})
def hours_report(request, company_id: UUID, month: str):
    """Hours of published shifts in a month, per person and location (the locations this manager runs). Approved
    other hours of a shift (overtime, a shorter shift) are in the schedule; `longer`/`shorter` show them.
    `pay` is what to pay before tax (hours × the shift's rate on its day, plus supplements, `supplements_pay` of it);
    hours without a rate are `unpriced_hours`."""
    return report_between(tenant_context(request, company_id), *month_range(month))


def _number(value: float) -> Decimal:
    return Decimal(f"{value:.2f}")


def _daily_table(report: HoursReportOut, by_day: HoursByDay, first: date, nxt: date) -> list[list]:
    """A row per person and a column per day of the month, with sums both ways; a day without a shift stays empty."""
    days = [first + timedelta(days=n) for n in range((nxt - first).days)]
    # The weekday goes first: a spreadsheet would turn a bare "1.12" into a date.
    header = ["Osoba", "Lokal domowy", *[f"{WEEKDAYS[d.weekday()]} {d.day}.{d:%m}" for d in days], "Razem", "Uwagi"]
    table = [["Godziny każdego dnia"], header]
    for row in report.rows:
        hours = by_day[row.employee_id]
        table.append(
            [
                row.name,
                row.home_location_name,
                *[_number(hours[d]) if d in hours else "" for d in days],
                _number(row.total),
                ELSEWHERE_NOTE if row.elsewhere else "",
            ]
        )
    sums = [sum(hours.get(d, 0.0) for hours in by_day.values()) for d in days]
    table.append(["Razem", "", *[_number(value) if value else "" for value in sums], _number(report.total), ""])
    return table


@router.get("/reports/hours.csv", response={200: str, 400: ErrorOut, 403: ErrorOut, 404: ErrorOut})
def hours_report_csv(request, company_id: UUID, month: str):
    """The same report as a CSV file (semicolons and decimal commas, so a Polish spreadsheet opens it as is)."""
    first, nxt = month_range(month)
    report, by_day = _report_and_days(tenant_context(request, company_id), first, nxt)
    header = [
        "Osoba",
        "Lokal domowy",
        "Zmiany",
        *[loc.name for loc in report.locations],
        "Razem",
        "Nadgodziny (ponad grafik)",
        "Krótsze zmiany",
        "Wypłata brutto, zł",
        "W tym dodatki, zł",
        "Godziny bez stawki",
        "Numer konta",
        "Uwagi",
    ]
    rows = []
    for row in report.rows:
        by_location = {h.location_id: h.hours for h in row.by_location}
        rows.append(
            [
                row.name,
                row.home_location_name,
                row.shifts,
                *[_number(by_location.get(loc.id, 0.0)) for loc in report.locations],
                _number(row.total),
                _number(row.longer),
                _number(row.shorter),
                _number(row.pay) if row.pay is not None else "",
                _number(row.supplements_pay) if row.supplements_pay is not None else "",
                _number(row.unpriced_hours),
                bank_account_text(row.bank_account),
                ELSEWHERE_NOTE if row.elsewhere else "",
            ]
        )
    # Under the month's summary, after an empty line: the hours of each person on each day.
    daily = [[], *_daily_table(report, by_day, first, nxt)] if report.rows else []
    response = HttpResponse(csv_file([header, *rows, *daily]), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="godziny-{report.month}.csv"'
    return response
