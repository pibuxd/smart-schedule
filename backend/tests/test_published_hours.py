# ruff: noqa: F811  (the `shop` and `draft` fixtures are imported)
"""Hours are always changed in the published schedule itself (docs/plan.md, section 98): what the schedule shows, what
the rules say, and what happens to drafts, given-away shifts and arranging again."""

import importlib
from datetime import time, timedelta

import pytest
from django.apps import apps
from django.utils import timezone

from apps.marketplace.models import ShiftOffer
from apps.notifications.models import Notification
from apps.notifications.services import notification_text
from apps.rules.models import RuleSetting
from apps.scheduling.editing import publish, start_draft
from apps.scheduling.models import Assignment, ScheduleVersion, Shift
from apps.worktime import services
from apps.worktime.models import HoursChange
from tests.test_generation import MON, shop  # noqa: F401  (fixture)
from tests.test_schedule_editing import draft, shift_of, url  # noqa: F401  (fixture)
from tests.test_schedule_own_hours import arrange, put, times

pytestmark = pytest.mark.django_db

TUE = MON + timedelta(days=1)


@pytest.fixture
def published(api, shop, draft):
    """The week of `shop`, published, with the manager logged in. No shift of it has started yet."""
    publish(draft, shop["manager"], notify=False)
    api.login(shop["manager"])
    return ScheduleVersion.objects.get(pk=draft.pk)


def new_hours(assignment, start, end, **more):
    return {"employee_id": str(assignment.employee_id), "start_time": start, "end_time": end, **more}


def set_hours(api, assignment, start, end, **more):
    return api.post(f"/api/assignments/{assignment.pk}/hours", new_hours(assignment, start, end, **more))


def user_of(profile):
    return profile.membership.user


def rest_between_shifts(shop, *, is_hard=True):
    RuleSetting.objects.create(
        location=shop["location"],
        rule_code="min_rest_between_shifts",
        position=1,
        is_hard=is_hard,
        params={"hours": 11},
    )


def hours_a_day(shop, hours=8, *, enabled=True):
    RuleSetting.objects.create(
        location=shop["location"],
        rule_code="max_hours_per_day",
        position=2,
        enabled=enabled,
        params={"max_hours": hours},
    )


def works_next_morning(published, row):
    """The person of `row` has one shift on Tuesday too, and nobody else works that day."""
    Assignment.objects.filter(shift__version=published, shift__date=TUE).update(employee=None)
    Assignment.objects.filter(shift__in=Shift.objects.filter(version=published, date=TUE)[:1]).update(
        employee=row.employee
    )


def test_hours_of_a_coming_shift_change_for_everyone(api, shop, published):
    row = shift_of(published, MON)
    mate = Assignment.objects.filter(shift__version=published, shift__date=MON).exclude(pk=row.pk).first()
    employee = row.employee

    saved = set_hours(api, row, "11:00", "18:00", force=False)

    assert saved.status_code == 200, saved.json()
    assert (saved.json()["start_time"], saved.json()["end_time"]) == ("11:00", "18:00")
    assert saved.json()["changed_from"] is None  # a new plan, not overtime
    grid = {s["assignment_id"]: s for s in api.get(url(published)).json()["shifts"]}[str(row.pk)]
    assert (grid["start_time"], grid["end_time"], grid["own_hours"], grid["pinned"]) == ("11:00", "18:00", True, True)
    assert grid["shift_type_name"] == row.shift.shift_type.name  # still a place of that shift

    company = shop["company"].pk
    api.login(user_of(employee))
    [mine] = [s for s in api.get(f"/api/me/schedule?company_id={company}").json()["shifts"] if s["id"] == str(row.pk)]
    assert (mine["start_time"], mine["end_time"], mine["changed_from"]) == ("11:00", "18:00", None)
    if mate is not None and mate.employee is not None:
        api.login(user_of(mate.employee))
        shifts = api.get(f"/api/me/schedule?company_id={company}").json()["shifts"]
        [theirs] = [s for s in shifts if s["id"] == str(mate.pk)]
        assert ("11:00", "18:00") in {(c["start_time"], c["end_time"]) for c in theirs["coworker_shifts"]}

    told = Notification.objects.get(kind="hours_set")
    text = notification_text(told.kind, told.payload)
    assert told.user_id == user_of(employee).pk
    assert text.startswith("Kierownik zmienił w grafiku godziny Twojej zmiany") and "11:00–18:00 zamiast" in text
    assert "nadgodziny" not in text and "krócej" not in text
    change = HoursChange.objects.get()
    assert change.status == "plan" and change.by_manager and change.decided_by == shop["manager"]
    api.login(shop["manager"])
    [decided] = api.get(f"/api/manager/hours-changes?company_id={company}").json()["recent"]
    assert decided["in_advance"] is True and decided["status"] == "approved" and decided["difference_minutes"] == 0
    report = api.get(f"/api/reports/hours?company_id={company}&month={MON:%Y-%m}").json()
    assert {(r["longer"], r["shorter"]) for r in report["rows"]} == {(0, 0)}


def test_overtime_starts_where_the_longer_plan_ends(api, shop, published, monkeypatch):
    """Two hours more written in the day before are the plan; overtime is only staying past it (Piotr, 1.01.2027)."""
    row = shift_of(published, MON)
    assert set_hours(api, row, "09:00", "18:00").json()["changed_from"] is None
    row.shift.refresh_from_db()
    after = row.shift.end_at + timedelta(hours=2)
    monkeypatch.setattr(timezone, "now", lambda: after)

    stayed = services.set_hours(row, time(9), time(19), "", shop["manager"])

    assert stayed.change.planned_end_at == row.shift.end_at  # 18:00, not the hour from before the plan
    assert stayed.difference_minutes == 60


def test_the_usual_hours_need_no_mark(api, published):
    row = shift_of(published, MON)
    start, end = times(row.shift)
    set_hours(api, row, "11:00", "18:00")

    assert set_hours(api, row, start, end).status_code == 200

    row.shift.refresh_from_db()
    assert times(row.shift) == (start, end) and row.shift.own_hours is False


def test_rules_ask_before_the_hours_are_saved(api, shop, published):
    """The person works again the next morning: too short a rest is named, and the manager decides."""
    rest_between_shifts(shop)
    row = shift_of(published, MON)
    Assignment.objects.filter(shift__version=published, shift__date=TUE).update(employee=None)
    Assignment.objects.filter(shift__in=Shift.objects.filter(version=published, date=TUE)[:1]).update(
        employee=row.employee
    )
    before = times(row.shift)
    late = {"start_time": "15:00", "end_time": "23:00"}

    check = api.post(f"/api/assignments/{row.pk}/hours/check", late)
    refused = set_hours(api, row, *late.values(), force=False)

    assert check.status_code == 200 and len(check.json()["problems"]) == 1, check.json()
    assert refused.status_code == 409 and check.json()["problems"][0] in refused.json()["detail"]
    assert times(row.shift) == before and not HoursChange.objects.exists()

    assert set_hours(api, row, *late.values(), force=True).status_code == 200
    row.refresh_from_db()
    assert times(row.shift) == ("15:00", "23:00") and row.forced and row.pinned
    # The manager took it upon themselves, so a correction of the schedule can still be published.
    assert api.get(url(published)).json()["hard_problems"] == []
    publish(start_draft(published, shop["manager"]), shop["manager"], notify=False)

    good = api.post(f"/api/assignments/{row.pk}/hours/check", {"start_time": "07:00", "end_time": "12:00"})
    assert good.status_code == 409  # that version is history now


def test_a_short_rest_is_asked_about_when_the_rule_is_an_ordinary_one(api, shop, published):
    """Only a question: the hours are no exception that the manager forces, so the shift is not marked as one."""
    rest_between_shifts(shop, is_hard=False)
    row = shift_of(published, MON)
    works_next_morning(published, row)
    before = times(row.shift)

    check = api.post(f"/api/assignments/{row.pk}/hours/check", {"start_time": "15:00", "end_time": "23:00"}).json()
    refused = set_hours(api, row, "15:00", "23:00", force=False)

    assert len(check["problems"]) == 1 and "przerwy między" in check["problems"][0]
    assert refused.status_code == 409 and check["problems"][0] in refused.json()["detail"]
    assert times(row.shift) == before

    assert set_hours(api, row, "15:00", "23:00", force=True).status_code == 200
    row.refresh_from_db()
    assert times(row.shift) == ("15:00", "23:00") and row.forced is False

    # Still too short, but longer than before: the change only makes it better.
    better = api.post(f"/api/assignments/{row.pk}/hours/check", {"start_time": "14:00", "end_time": "22:00"}).json()
    assert better["problems"] == []


def test_a_long_day_is_asked_about_when_the_rule_is_on(api, shop, published):
    hours_a_day(shop)
    row = shift_of(published, MON)

    refused = set_hours(api, row, "06:00", "21:30", force=False)

    assert refused.status_code == 409 and "najwyżej 8 h w ciągu dnia" in refused.json()["detail"]
    assert set_hours(api, row, "06:00", "13:00", force=False).status_code == 200


def test_other_ordinary_rules_and_rules_switched_off_ask_nothing(api, shop, published):
    hours_a_day(shop, enabled=False)
    RuleSetting.objects.create(
        location=shop["location"], rule_code="max_consecutive_days", position=3, params={"days": 1}
    )
    row = shift_of(published, MON)
    works_next_morning(published, row)

    assert set_hours(api, row, "06:00", "21:30", force=False).status_code == 200


def test_a_long_day_that_has_started_is_a_fact(api, shop, published, monkeypatch, subscribe):
    subscribe(shop["company"], days=1000)
    hours_a_day(shop)
    row = shift_of(published, MON)
    monkeypatch.setattr(timezone, "now", lambda: row.shift.start_at + timedelta(hours=9))

    assert set_hours(api, row, *times(row.shift)[:1], "23:00", force=False).status_code == 200


def test_an_app_from_before_the_question_saves_as_it_did(api, shop, published):
    rest_between_shifts(shop)
    row = shift_of(published, MON)
    Assignment.objects.filter(shift__in=Shift.objects.filter(version=published, date=TUE)[:1]).update(
        employee=row.employee
    )

    saved = set_hours(api, row, "15:00", "23:00")

    assert saved.status_code == 200
    row.refresh_from_db()
    assert row.forced is True


def test_the_app_up_to_1_0_6_can_read_the_answer(api, published):
    """Its client refuses an answer without any of these fields, and then says that the connection failed."""
    saved = set_hours(api, shift_of(published, MON), "07:00", "12:00").json()

    assert {"assignment_id", "planned_start_time", "planned_end_time", "worked"} <= saved.keys()
    assert saved["worked"] is None


def test_a_report_that_breaks_rules_asks_too(api, shop, published):
    rest_between_shifts(shop)
    row = shift_of(published, MON)
    Assignment.objects.filter(shift__version=published, shift__date=TUE).update(employee=None)
    Assignment.objects.filter(shift__in=Shift.objects.filter(version=published, date=TUE)[:1]).update(
        employee=row.employee
    )
    start, _ = times(row.shift)
    api.login(user_of(row.employee))
    sent = api.post("/api/me/hours-changes", {"assignment_id": str(row.pk), "start_time": start, "end_time": "23:00"})
    assert sent.status_code == 201, sent.json()
    address = f"/api/hours-changes/{sent.json()['id']}/approve"
    api.login(shop["manager"])

    refused = api.post(address, {"force": False})
    assert refused.status_code == 409 and refused.json()["detail"].startswith("Te godziny łamią zasady")
    assert HoursChange.objects.get().status == "pending"

    approved = api.post(address, {"force": True})
    assert approved.status_code == 200 and approved.json()["difference_minutes"] > 0  # what was reported is overtime
    assert times(row.shift) == (start, "23:00")


def test_a_draft_made_before_follows(api, shop, published):
    """Publishing a correction started earlier must not bring the old hours back; hours the manager wrote in the draft
    are their newer decision and stay."""
    followed, own = shift_of(published, MON), shift_of(published, TUE)
    correction = start_draft(published, shop["manager"])
    copies = {row.shift.slot_key: row.shift for row in Assignment.objects.filter(shift__version=correction)}
    in_draft = copies[own.shift.slot_key]
    saved = put(api, url(correction, f"/shifts/{in_draft.pk}/hours"), {"start_time": "08:00", "end_time": "13:00"})
    assert saved.status_code == 200, saved.json()

    assert set_hours(api, followed, "11:00", "18:00").status_code == 200
    assert set_hours(api, own, "09:00", "12:00").status_code == 200

    assert times(copies[followed.shift.slot_key]) == ("11:00", "18:00")
    assert times(in_draft) == ("08:00", "13:00")


def test_an_offer_of_the_shift_ends(api, shop, published):
    row = shift_of(published, MON)
    offer = ShiftOffer.objects.create(assignment=row, offered_by=row.employee)

    assert set_hours(api, row, "11:00", "18:00").status_code == 200

    offer.refresh_from_db()
    assert offer.status == "expired"  # whoever wanted it agreed to its old hours
    assert Notification.objects.filter(kind="offer_expired", user=user_of(row.employee)).exists()


def test_arranging_again_keeps_the_hours_and_the_person(api, shop, published):
    row = shift_of(published, MON)
    assert set_hours(api, row, "11:00", "18:00").status_code == 200

    again = Shift.objects.get(version=arrange(shop), slot_key=row.shift.slot_key)

    assert times(again) == ("11:00", "18:00") and again.own_hours
    assert again.assignment.employee_id == row.employee_id and again.assignment.pinned


def test_an_evening_hour_of_a_morning_shift_is_that_evening(api, published):
    row = shift_of(published, MON)

    assert set_hours(api, row, "19:00", "23:30").status_code == 200

    row.shift.refresh_from_db()
    assert timezone.localtime(row.shift.start_at).date() == MON
    assert set_hours(api, row, "06:00", "14:00").status_code == 200  # and back again
    row.shift.refresh_from_db()
    assert timezone.localtime(row.shift.start_at).date() == MON


def test_who_may_check_the_hours(api, shop, published, make_company):
    row = shift_of(published, MON)
    address, body = f"/api/assignments/{row.pk}/hours/check", {"start_time": "11:00", "end_time": "18:00"}
    assert api.post(address, body).json() == {"problems": []}
    api.login(user_of(row.employee))
    assert api.post(address, body).status_code == 403
    api.login(make_company("Inna")["manager"])
    assert api.post(address, body).status_code == 404


def test_hours_approved_until_now_are_written_into_the_schedule(shop, published):
    """The migration: sums stay the same, because the shift gets the hours that counted, also in the open draft."""
    row, other = shift_of(published, MON), shift_of(published, TUE)
    plan, longer = (row.shift.start_at, row.shift.end_at), row.shift.end_at + timedelta(hours=1)
    published.scores = {**published.scores, "moved": [row.shift.slot_key, other.shift.slot_key]}
    published.save()
    correction = start_draft(published, shop["manager"])
    common = {"location": shop["location"], "period": shop["period"], "start_at": plan[0], "end_at": longer}
    old_plan = {"planned_start_at": plan[0], "planned_end_at": plan[1]}
    change = HoursChange.objects.create(
        **common, **old_plan, slot_key=row.shift.slot_key, employee=row.employee, date=MON, status="approved"
    )
    HoursChange.objects.create(
        **common, **old_plan, slot_key=other.shift.slot_key, employee=other.employee, date=TUE, status="pending"
    )
    migration = importlib.import_module("apps.worktime.migrations.0002_hours_in_the_schedule")

    migration.into_the_schedule(apps, None)
    migration.into_the_schedule(apps, None)  # nothing more to do

    copy = Shift.objects.get(version=correction, slot_key=row.shift.slot_key)
    row.shift.refresh_from_db()
    change.refresh_from_db()
    assert row.shift.end_at == copy.end_at == longer and row.shift.own_hours
    for version in ScheduleVersion.objects.filter(pk__in=(published.pk, correction.pk)):
        assert version.scores["moved"] == [other.shift.slot_key]
    assert (change.planned_start_at, change.planned_end_at) == plan
    unchanged = Shift.objects.get(pk=other.shift_id)
    assert (unchanged.start_at, unchanged.end_at) == (other.shift.start_at, other.shift.end_at)

    migration.beside_the_schedule(apps, None)

    row.shift.refresh_from_db()
    assert (row.shift.start_at, row.shift.end_at) == plan and not row.shift.own_hours
