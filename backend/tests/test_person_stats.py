# ruff: noqa: F811  (the `bakery` fixture is imported from test_worktime)
"""The statistics of one person ("Pracownicy" → the person): what counts, that they agree with "Godziny", and who may
read them."""

from datetime import datetime, time, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.pay.models import PaySupplement, PersonalRate, PositionRate
from apps.reports.person import STATS_DAYS, person_stats
from apps.scheduling.models import AssignmentEvent, SchedulePeriod, ScheduleVersion
from apps.staffing.models import Position
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Membership
from tests.test_generation import add_employee
from tests.test_worktime import TZ, bakery, user_of  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


def stats(api, b, who="ola", user="manager"):
    api.login(b[user])
    return api.get(f"/api/employees/{b[who].pk}/stats")


def at_noon(b, who="ola"):
    """The same at 12:00 today, so that shifts of today are surely ended, under way or ahead."""
    membership = Membership.objects.select_related("company", "user").get(user=b["manager"], company=b["company"])
    noon = datetime.combine(b["today"], time(12), tzinfo=TZ)
    return person_stats(TenantContext(b["company"], membership), b[who], noon)


def ago(b, days):
    return b["today"] - timedelta(days=days)


def last_monday(b):
    """A Monday at least a week back, so that its whole week is over."""
    return ago(b, 7 + b["today"].weekday())


def test_hours_and_pay_are_the_ones_of_the_hours_report(api, bakery):
    b = bakery
    cook = Position.objects.create(location=b["location"], name="Kucharz")
    PositionRate.objects.create(position=b["position"], valid_from=None, hourly_rate=Decimal("30"))
    PersonalRate.objects.create(employee=b["ola"], position=cook, valid_from=None, hourly_rate=Decimal("41.50"))
    PaySupplement.objects.create(
        location=b["location"], name="Wieczór", start_time="18:00", end_time="22:00", value=Decimal("6")
    )
    # The days of one month, so that the report of that month counts exactly the same shifts.
    last = ago(b, 1).replace(day=1) - timedelta(days=1)
    days = [last - timedelta(days=n) for n in range(4)]
    b["shift"](b["ola"], days[0])
    b["shift"](b["ola"], days[1], (14, 0), (21, 20))
    b["shift"](b["ola"], days[2], position=cook)
    b["shift"](b["ola"], days[3], (6, 0), (13, 20))
    b["shift"](b["ewa"], days[0])

    body = stats(api, b).json()

    report = api.get(f"/api/reports/hours?company_id={b['company'].id}&month={last:%Y-%m}").json()
    row = next(r for r in report["rows"] if r["employee_id"] == str(b["ola"].pk))
    for mine, theirs in {
        "hours": "total",
        "pay": "pay",
        "supplements_pay": "supplements_pay",
        "shifts": "shifts",
    }.items():
        assert body[mine] == row[theirs], mine
    assert (body["shifts"], body["hours"]) == (4, 30.67)
    assert body["pay"] == pytest.approx(8 * 30 + 22 / 3 * 30 + 8 * 41.5 + 22 / 3 * 30 + 10 / 3 * 6, abs=0.01)
    assert body["pay_per_hour"] == pytest.approx(body["pay"] / (92 / 3), abs=0.01)
    assert body["positions"] == [
        {"name": "Sprzedawca", "shifts": 3, "hours": 22.67},
        {"name": "Kucharz", "shifts": 1, "hours": 8.0},
    ]
    assert round(sum(w["hours"] for w in body["weeks"]), 2) == body["hours"]
    assert body["elsewhere"] is False and body["unpriced_hours"] == 0


def test_only_published_shifts_that_have_ended_in_the_last_90_days(bakery):
    b = bakery
    draft = ScheduleVersion.objects.create(period=b["period"], number=2, status="draft")
    b["shift"](b["ola"], b["today"], (4, 0), (11, 0))
    b["shift"](b["ola"], b["today"], (11, 30), (19, 0))  # under way at noon
    b["shift"](b["ola"], b["today"] + timedelta(days=2))
    b["shift"](b["ola"], b["today"] + timedelta(days=1), version=draft)
    b["shift"](b["ola"], ago(b, 3), version=draft)
    b["shift"](b["ola"], ago(b, STATS_DAYS - 1))  # the first of the 90 days
    b["shift"](b["ola"], ago(b, STATS_DAYS))

    found = at_noon(b)

    assert (found.date_from, found.date_to) == (ago(b, STATS_DAYS - 1), b["today"])
    assert (found.shifts, found.hours) == (2, 15)
    assert (found.first_day, found.all_shifts, found.all_hours) == (ago(b, STATS_DAYS), 3, 23)
    ahead = found.next_shift
    assert (ahead.date, ahead.start_time, ahead.end_time) == (b["today"] + timedelta(days=2), "06:00", "14:00")
    assert (ahead.location_name, ahead.position_name) == (b["location"].name, "Sprzedawca")
    assert found.weeks[0].start == found.date_from and found.weeks[-1].end == found.date_to


def test_facts_about_days_hours_and_company(bakery):
    b = bakery
    jan = add_employee(b["company"], b["location"], [b["position"]], "Jan")
    monday = last_monday(b)
    for n in range(4):  # Monday to Thursday
        b["shift"](b["ola"], monday + timedelta(days=n))
    b["shift"](b["ola"], monday + timedelta(days=5), (14, 0), (22, 0))
    b["shift"](b["ola"], monday - timedelta(days=7))
    b["shift"](b["ewa"], monday, (13, 0), (21, 0))  # an hour together
    b["shift"](b["ewa"], monday + timedelta(days=1), (14, 0), (22, 0))  # Ola leaves as Ewa comes
    for n in (2, 3):
        b["shift"](jan, monday + timedelta(days=n))

    found = at_noon(b)

    assert found.by_weekday == [2, 1, 1, 1, 0, 1, 0]
    assert found.longest_streak == 4
    assert found.usual_hours.model_dump() == {"start_time": "06:00", "end_time": "14:00", "shifts": 5}
    assert found.companion.model_dump() == {"employee_id": jan.pk, "name": "Jan Nowak", "shifts": 2}
    assert found.weekends_worked == 1
    # Since the first shift: that week's weekend, the next one, and the one of this week once its Saturday is here.
    assert found.weekends == 2 + (b["today"].weekday() >= 5)


def test_one_shift_says_nothing_about_what_is_usual(bakery):
    b = bakery
    b["shift"](b["ola"], ago(b, 2))
    b["shift"](b["ewa"], ago(b, 2))

    found = at_noon(b)

    assert (found.usual_hours, found.companion, found.longest_streak) == (None, None, 1)


def test_somebody_removed_is_not_named_as_company(bakery):
    b = bakery
    for n in (2, 3):
        b["shift"](b["ola"], ago(b, n))
        b["shift"](b["ewa"], ago(b, n))
    b["ewa"].removed_at, b["ewa"].is_active = timezone.now(), False
    b["ewa"].save()

    assert at_noon(b).companion is None


def test_given_and_taken_shifts_and_other_hours(api, bakery):
    b = bakery
    shift = b["shift"](b["ola"], ago(b, 2))
    b["shift"](b["ola"], ago(b, 3))
    offer = AssignmentEvent.Reason.OFFER
    people = {"ola": b["ola"], "ewa": b["ewa"]}

    def handed(giver, taker, days=1, reason=offer):
        AssignmentEvent.objects.create(
            location=b["location"],
            period=b["period"],
            slot_key="slot-0",
            from_employee=people[giver],
            to_employee=people[taker],
            reason=reason,
            at=timezone.now() - timedelta(days=days),
        )

    handed("ola", "ewa")
    handed("ola", "ewa", days=10)
    handed("ewa", "ola")
    handed("ewa", "ola", days=STATS_DAYS + 1)
    handed("ewa", "ola", reason=AssignmentEvent.Reason.MANUAL)
    api.login(b["manager"])
    changed = api.post(
        f"/api/assignments/{shift.pk}/hours",
        {"employee_id": str(b["ola"].pk), "start_time": "06:00", "end_time": "15:30", "force": True},
    )
    assert changed.status_code == 200, changed.content

    body = stats(api, b).json()

    assert (body["given_away"], body["taken_over"]) == (2, 1)
    assert (body["hours"], body["longer"], body["shorter"]) == (17.5, 1.5, 0)


def test_nobody_has_worked_yet(api, bakery):
    body = stats(api, bakery).json()

    assert (body["shifts"], body["hours"], body["all_shifts"], body["all_hours"]) == (0, 0, 0, 0)
    assert body["pay"] is None and body["pay_per_hour"] is None and body["first_day"] is None
    assert body["positions"] == [] and body["next_shift"] is None and body["weekends"] == 0


def test_without_rates_there_is_no_pay_and_hours_without_one_are_named(api, bakery):
    b = bakery
    b["shift"](b["ola"], ago(b, 2))
    body = stats(api, b).json()
    assert (body["pay"], body["pay_per_hour"], body["unpriced_hours"]) == (None, None, 8)

    PositionRate.objects.create(position=b["position"], valid_from=ago(b, 1), hourly_rate=Decimal("30"))
    b["shift"](b["ola"], ago(b, 1))
    body = stats(api, b).json()
    assert (body["pay"], body["pay_per_hour"], body["unpriced_hours"]) == (240, 30, 8)


# ------------------------------------------------------------------------------------------------- who may read


def test_a_manager_sees_only_the_locations_they_run(api, bakery):
    b = bakery
    counter = Position.objects.create(location=b["rynek"], name="Kasjer")
    for position, rate in ((b["position"], "30"), (counter, "50")):
        PositionRate.objects.create(position=position, valid_from=None, hourly_rate=Decimal(rate))
    period = SchedulePeriod.objects.create(location=b["rynek"], start=ago(b, 20), end=b["today"], status="published")
    version = ScheduleVersion.objects.create(period=period, number=1, status="published")
    b["shift"](b["ola"], ago(b, 3))
    b["shift"](b["ola"], ago(b, 4), version=version, location=b["rynek"], position=counter)

    # Teresa runs only Rynek, where Ola does not work (she was borrowed once): nothing about her, no pay.
    assert stats(api, b, user="rynek_manager").status_code == 403

    b["ola"].extra_locations.add(b["rynek"])
    body = stats(api, b, user="rynek_manager").json()
    assert (body["hours"], body["pay"], body["elsewhere"]) == (8, 400, True)
    assert [p["name"] for p in body["positions"]] == ["Kasjer"] and body["all_shifts"] == 1

    everything = stats(api, b).json()  # the owner
    assert (everything["hours"], everything["pay"], everything["elsewhere"]) == (16, 640, False)


def test_an_employee_reads_nobodys_statistics(api, bakery):
    b = bakery
    b["shift"](b["ola"], ago(b, 2))
    for who in ("ola", "ewa"):
        api.login(user_of(b["ola"]))
        assert api.get(f"/api/employees/{b[who].pk}/stats").status_code == 403
    api.logout()
    assert api.get(f"/api/employees/{b['ola'].pk}/stats").status_code == 401


def test_another_company_and_a_removed_person_do_not_exist(api, bakery, make_company):
    b, other = bakery, make_company("Obca")
    api.login(other["manager"])
    assert api.get(f"/api/employees/{b['ola'].pk}/stats").status_code == 404

    b["ola"].removed_at, b["ola"].is_active = timezone.now(), False
    b["ola"].save()
    assert stats(api, b).status_code == 404


def test_a_company_without_access_still_reads_them(api, bakery, make_company):
    """Statistics change nothing, so they stay readable when the company's access has ended."""
    expired = make_company("Bez dostępu")
    api.login(expired["manager"])
    assert api.get(f"/api/employees/{expired['employee'].pk}/stats").status_code == 200
