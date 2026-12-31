"""Hours of a full-time job (Kodeks pracy, art. 130) and of its parts: docs/plan.md, section 72."""

from datetime import date, timedelta

import pytest
from django.utils import timezone

from apps.core.working_time import full_time_hours
from apps.staffing.models import EmployeeProfile
from apps.staffing.targets import hours_missing, job_hours, month_days, target_by_month

# Published tables for settlement periods of one month (kadry.infor.pl, checked on 28.12.2026).
HOURS_2027 = [152, 160, 176, 176, 144, 176, 176, 176, 176, 168, 160, 168]


def month(year, number):
    return month_days(year, number)


def test_a_year_as_in_the_published_table():
    assert [full_time_hours(*month(2027, m)) for m in range(1, 13)] == HOURS_2027


def test_a_holiday_on_a_saturday_takes_a_day_off_and_one_on_a_sunday_does_not():
    # December 2026: 23 working days, Christmas Eve on Thursday, Christmas on Friday and Saturday.
    assert full_time_hours(*month(2026, 12)) == (23 - 3) * 8
    # August 2027: the 15th is a Sunday.
    assert full_time_hours(*month(2027, 8)) == 22 * 8


def test_weeks_add_up_to_the_month():
    first, last = month(2027, 1)
    weeks = [(first + timedelta(days=n), min(first + timedelta(days=n + 6), last)) for n in range(0, 31, 7)]
    assert sum(full_time_hours(*week) for week in weeks) == 152
    assert full_time_hours(date(2027, 2, 1), date(2027, 2, 7)) == 40
    assert full_time_hours(date(2027, 5, 1), date(2027, 5, 1)) == 0  # a holiday on Saturday alone, never below zero


@pytest.mark.parametrize("fte, hours", [(100, 152), (75, 114), (50, 76)])
def test_part_of_a_job_is_a_part_of_the_hours(fte, hours):
    assert job_hours(fte, *month(2027, 1)) == hours


@pytest.mark.django_db
def test_the_form_reads_the_hours_of_a_year_ahead(api, make_company):
    assert api.get("/api/job-hours").status_code == 401
    rows = api.login(make_company("Kłos")["manager"]).get("/api/job-hours").json()
    today = timezone.localdate()
    assert len(rows) == 12 and (rows[0]["year"], rows[0]["month"]) == (today.year, today.month)
    for row in rows:
        full = full_time_hours(*month(row["year"], row["month"]))
        assert (row["full"], row["three_quarters"], row["half"]) == (full, full * 0.75, full / 2)


def test_hours_missing_are_counted_to_the_job_and_only_then_to_the_target():
    assert hours_missing(140, job=152, target=120) == 12  # the person's own maximum lowers the target, not the job
    assert hours_missing(152, job=152, target=152) == 0
    assert hours_missing(160, job=152, target=152) == 0
    assert hours_missing(90.5, job=None, target=100) == 9.5
    assert hours_missing(0, job=None, target=None) == 0


def test_a_holiday_on_the_saturday_that_starts_a_month_lowers_the_target_of_its_week():
    # 1 May 2027 is a Saturday: May has no working day in this week, so the day off comes from April's part.
    week = date(2027, 4, 26), date(2027, 5, 2)
    april, may = (2027, 4), (2027, 5)
    assert job_hours(100, *week) == 32
    assert target_by_month(EmployeeProfile(target_fte=100), *week) == {april: 32, may: 0}
    assert target_by_month(EmployeeProfile(target_fte=50), *week) == {april: 16, may: 0}
    # The maximum still comes first: 60 h a month is 10 h on five days of April.
    assert target_by_month(EmployeeProfile(target_fte=100, max_hours_month=60), *week) == {april: 10, may: 0}
    # With Monday, 3 May, there is one working day in May and two holidays.
    assert target_by_month(EmployeeProfile(target_fte=100), week[0], date(2027, 5, 3)) == {april: 32, may: 0}


@pytest.mark.parametrize("days", [7, 14, 31])
def test_the_target_of_a_job_is_the_hours_of_that_job_in_every_period(days):
    """What the manager sees as the target and what the shortage is counted from are the same number."""
    person = EmployeeProfile(target_fte=100)
    for n in range(6 * 366):
        first = date(2026, 1, 1) + timedelta(days=n)
        last = first + timedelta(days=days - 1)
        assert sum((target_by_month(person, first, last) or {}).values()) == job_hours(100, first, last), first
