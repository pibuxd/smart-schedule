# ruff: noqa: F811  (the `shop` fixture is imported from test_generation)
"""The manager's schedule: a version with scores, explanations, manual changes checked by the validator,
pins, publishing with history, and correcting a published schedule."""

from calendar import monthrange
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.db import models
from django.utils import timezone

from apps.availability.models import AvailabilityDay, TextRequest
from apps.core.working_time import full_time_hours
from apps.notifications.models import Notification
from apps.rules.models import RuleSetting
from apps.scheduling import editing
from apps.scheduling.generation import request_generation, run_generation
from apps.scheduling.models import Assignment, AssignmentEvent, SchedulePeriod, ScheduleVersion, Shift
from apps.staffing import removal
from apps.staffing.models import (
    EmployeeProfile,
    LocationClosure,
    Position,
    ShiftType,
    StaffingException,
    StaffingRule,
)
from apps.tenancy.models import Location
from tests.test_generation import FAST, MON, _ctx, shop  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

WARSAW = ZoneInfo("Europe/Warsaw")


@pytest.fixture
def draft(shop):
    run = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST)
    assert run.status == "succeeded", run.error
    return run.versions.get()


def url(version, rest=""):
    return f"/api/versions/{version.id}{rest}"


def shift_of(version, day, employee=None):
    rows = Assignment.objects.filter(shift__version=version, shift__date=day).select_related("shift")
    if employee is not None:
        rows = rows.filter(employee=employee)
    return rows.order_by("shift__slot_key").first()


def free_person(shop, version, day):
    busy = set(Assignment.objects.filter(shift__version=version, shift__date=day).values_list("employee", flat=True))
    return next(p for p in shop["people"] if p.pk not in busy)


def test_version_shows_the_grid_scores_rules_and_history(api, shop, draft):
    api.login(shop["manager"])

    body = api.get(url(draft)).json()

    assert body["status"] == "draft" and body["editable"] is True and body["number"] == 1
    assert len(body["shifts"]) == 12 and body["scores"]["holes"] == 0
    first = body["shifts"][0]
    assert (first["start_time"], first["end_time"], first["hours"]) == ("06:00", "14:00", 8)
    assert first["position_name"] == "Sprzedawca" and first["employee_name"]
    assert {e["name"] for e in body["employees"]} == {"Pracownik", "Ewa Nowak", "Jan Nowak"}
    assert sum(e["shifts"] for e in body["employees"]) == 12
    assert body["hard_problems"] == []
    assert [h["number"] for h in body["history"]] == [1] and body["history"][0]["generated"] is True
    assert body["period"]["latest_version_status"] == "draft"


def test_people_of_a_schedule_are_in_the_order_of_surnames(api, shop, draft):
    names = [("Ewa", "Żak"), ("Jan", "Ćwik"), ("Zofia", "Adamska")]
    for person, (first, last) in zip(shop["people"], names, strict=True):
        user = person.membership.user
        user.first_name, user.last_name = first, last
        user.save()
    api.login(shop["manager"])

    body = api.get(url(draft)).json()

    assert [e["name"] for e in body["employees"]] == ["Zofia Adamska", "Jan Ćwik", "Ewa Żak"]


def test_broken_rules_and_unmet_requests_lead_to_their_shifts(api, shop, draft):
    """ "Złamana 16×" has to take the manager to the 16 places, not only count them (docs/plan.md section 106)."""
    location, person = shop["location"], shop["people"][0]
    # Nobody at the weekend: whom the generator put there differs from run to run, and a sixth shift is a breach too.
    Assignment.objects.filter(shift__version=draft, shift__date__gte=MON + timedelta(days=5)).update(employee=None)
    week = list(Shift.objects.filter(version=draft, slot_key__endswith="/1", date__lt=MON + timedelta(days=5)))
    Assignment.objects.filter(shift__in=week).update(employee=person, manual=True)
    others = Assignment.objects.filter(shift__version=draft, shift__slot_key__endswith="/2")
    others.update(employee=shop["people"][1])
    rules = {"max_shifts_per_week": {"shifts": 4}, "max_consecutive_days": {"days": 3}, "target_hours": {}}
    for place, (code, params) in enumerate(rules.items(), 1):
        RuleSetting.objects.create(location=location, rule_code=code, position=place, params=params)
    person.target_hours_month = 400
    person.save()
    tuesday = MON + timedelta(days=1)
    TextRequest.objects.create(
        employee=person,
        period=shop["period"],
        text="Wtorek wolny, jeśli się da",
        status=TextRequest.Status.INTERPRETED,
        interpretation={"type": "wolne_dni", "dates": [str(tuesday)], "level": "wazne"},
    )
    api.login(shop["manager"])

    body = api.get(url(draft)).json()

    mine = [str(s.pk) for s in sorted(week, key=lambda s: s.date)]
    breaches = {
        rule["code"]: [b for b in rule["breaches"] if b["employee_id"] == str(person.pk)] for rule in body["rules"]
    }
    [too_many], [in_row], [hours] = (breaches[code] for code in rules)
    assert too_many["shift_ids"] == in_row["shift_ids"] == mine
    # Days in a row only add up: no single shift is wrong. Hours that are missing have no shift at all.
    assert too_many["together"] is False and in_row["together"] is True
    assert hours["shift_ids"] == [] and hours["together"] is False
    for rule in body["rules"]:
        assert len(rule["breaches"]) == rule["broken"]
        assert [b["text"] for b in rule["breaches"]][:3] == rule["examples"]
    [request] = body["unmet_requests"]
    assert request["employee_id"] == str(person.pk) and request["together"] is False
    assert request["shift_ids"] == [str(s.pk) for s in week if s.date == tuesday]


def test_explanation_lists_who_could_take_the_shift(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)

    body = api.get(url(draft, f"/shifts/{taken.shift_id}/explain")).json()

    assert body["shift"]["id"] == str(taken.shift_id)
    assert body["candidates"][0]["current"] is True
    assert body["candidates"][0]["employee_id"] == str(taken.employee_id)
    others = body["candidates"][1:]
    # Monday needs 2 of 3 sellers: one other person is free, the other already works that morning.
    assert sorted(c["possible"] for c in others) == [False, True]
    blocked = next(c for c in others if not c["possible"])
    assert "na tej samej zmianie" in blocked["problems"][0]
    assert body["summary"]


def test_manual_change_is_checked_saved_and_scored(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    Assignment.objects.filter(pk=taken.pk).update(pinned=True)  # the old person was pinned
    free = free_person(shop, draft, MON)
    change = {"changes": [{"shift_id": str(taken.shift_id), "employee_id": str(free.pk)}]}

    check = api.post(url(draft, "/check"), change).json()
    assert check["ok"] is True and check["problems"] == []
    taken.refresh_from_db()
    assert taken.employee_id != free.pk  # checking saves nothing

    saved = api.patch(url(draft, "/assignments"), change)

    assert saved.status_code == 200
    taken.refresh_from_db()
    assert taken.employee_id == free.pk and taken.manual is True and taken.pinned is False
    periods = api.get(f"/api/locations/{shop['location'].id}/periods").json()
    assert periods[0]["manual_changes"] == 1  # arranging again would drop it


def test_change_that_breaks_a_hard_rule_is_refused_with_the_reason(api, shop, draft):
    api.login(shop["manager"])
    a, b = Assignment.objects.filter(shift__version=draft, shift__date=MON).order_by("shift__slot_key")
    change = {"changes": [{"shift_id": str(a.shift_id), "employee_id": str(b.employee_id)}]}

    check = api.post(url(draft, "/check"), change).json()
    refused = api.patch(url(draft, "/assignments"), change)

    assert check["ok"] is False and "na tej samej zmianie" in check["problems"][0]
    assert refused.status_code == 409 and "na tej samej zmianie" in refused.json()["detail"]
    a.refresh_from_db()
    assert a.employee_id != b.employee_id and a.manual is False


def test_moving_a_person_from_a_shift_at_the_same_time_asks_first(api, shop, draft):
    api.login(shop["manager"])
    a, b = Assignment.objects.filter(shift__version=draft, shift__date=MON).order_by("shift__slot_key")
    person = b.employee_id
    change = {"changes": [{"shift_id": str(a.shift_id), "employee_id": str(person)}]}

    check = api.post(url(draft, "/check"), change).json()

    assert [(c["shift_id"], c["kind"], c["can_remove"]) for c in check["clashes"]] == [(str(b.shift_id), "here", True)]
    assert f"ma w tym czasie inną zmianę: pon. {MON:%d.%m}, 06:00–14:00" in check["clashes"][0]["text"]
    assert check["ok_if_removed"] and check["problems_if_removed"] == []
    moved = api.patch(url(draft, "/assignments"), {**change, "remove_clashes": True})
    assert moved.status_code == 200, moved.json()
    a.refresh_from_db()
    b.refresh_from_db()
    assert a.employee_id == person and b.employee_id is None and b.manual


def test_warnings_of_a_moved_person_count_only_the_shift_they_keep(api, shop, draft):
    """31.12.2026: "Ewa ma 48 godz., a cel to 40" about a person the change takes off the other shift."""
    api.login(shop["manager"])
    a, b = Assignment.objects.filter(shift__version=draft, shift__date=MON).order_by("shift__slot_key")
    person = b.employee_id
    hours = 8 * Assignment.objects.filter(shift__version=draft, employee=person).count()
    EmployeeProfile.objects.filter(pk=person).update(target_hours_month=round(hours * 28 / 7))
    RuleSetting.objects.create(location=shop["location"], rule_code="target_hours", position=1, is_hard=False)
    change = {"changes": [{"shift_id": str(a.shift_id), "employee_id": str(person)}]}

    check = api.post(url(draft, "/check"), change).json()

    assert check["clashes"]
    who = b.employee.membership.user.first_name
    assert not [text for text in check["warnings"] if "a cel to" in text and who in text]


def test_cannot_day_blocks_a_manual_change(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    free = free_person(shop, draft, MON)
    AvailabilityDay.objects.create(employee=free, date=MON, state="cannot")

    refused = api.patch(
        url(draft, "/assignments"), {"changes": [{"shift_id": str(taken.shift_id), "employee_id": str(free.pk)}]}
    )

    assert refused.status_code == 409 and "nie mogę" in refused.json()["detail"]


def test_swap_two_people_in_one_change(api, shop, draft):
    api.login(shop["manager"])
    rows = list(Assignment.objects.filter(shift__version=draft).select_related("shift"))
    days = {(r.employee_id, r.shift.date) for r in rows}
    first, second = next(
        (a, b)
        for a in rows
        for b in rows
        if a.employee_id != b.employee_id
        and (a.employee_id, b.shift.date) not in days
        and (b.employee_id, a.shift.date) not in days
    )
    change = [
        {"shift_id": str(first.shift_id), "employee_id": str(second.employee_id)},
        {"shift_id": str(second.shift_id), "employee_id": str(first.employee_id)},
    ]

    response = api.patch(url(draft, "/assignments"), {"changes": change})

    assert response.status_code == 200, response.json()
    people = (first.employee_id, second.employee_id)
    first.refresh_from_db()
    second.refresh_from_db()
    assert (first.employee_id, second.employee_id) == (people[1], people[0])


def test_drop_checks_answer_every_drop_of_a_drag_at_once(api, shop, draft):
    api.login(shop["manager"])
    rows = list(Assignment.objects.filter(shift__version=draft).select_related("shift").order_by("shift__slot_key"))
    dragged = next(r for r in rows if r.employee_id)
    Assignment.objects.filter(pk__in=[dragged.pk, rows[-1].pk]).update(pinned=True)  # pins move with the person

    response = api.get(url(draft, f"/shifts/{dragged.shift_id}/drops"))

    assert response.status_code == 200, response.json()
    drops = {d["shift_id"]: d for d in response.json()}
    others = [r for r in rows if r.employee_id != dragged.employee_id]
    assert set(drops) == {str(r.shift_id) for r in others}  # not the shift itself, nor the person's other shifts
    assert {d["ok"] for d in drops.values()} == {True, False}
    for target in others:  # each answer is what checking that one swap says
        swap = [
            {"shift_id": str(target.shift_id), "employee_id": str(dragged.employee_id)},
            {"shift_id": str(dragged.shift_id), "employee_id": str(target.employee_id) if target.employee_id else None},
        ]
        single = api.post(url(draft, "/check"), {"changes": swap}).json()
        assert drops[str(target.shift_id)] == {**single, "shift_id": str(target.shift_id)}
    dragged.refresh_from_db()
    assert dragged.manual is False  # nothing is saved


def test_drop_checks_skip_empty_shifts_and_cover_days_that_have_passed(api, shop, draft, monkeypatch):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    later = shift_of(draft, MON + timedelta(days=3))
    Assignment.objects.filter(pk=later.pk).update(employee=None)

    assert api.get(url(draft, f"/shifts/{later.shift_id}/drops")).json() == []  # nobody to drag
    # A draft can correct days that have passed (a swap made outside the app), so they are checked too.
    monkeypatch.setattr(timezone, "localdate", lambda *args, **kwargs: MON + timedelta(days=2))
    days = Shift.objects.filter(version=draft).values_list("pk", "date")
    past = {str(pk) for pk, day in days if day < MON + timedelta(days=2)}
    drops = api.get(url(draft, f"/shifts/{taken.shift_id}/drops")).json()
    assert drops and past & {d["shift_id"] for d in drops}


def test_drop_checks_of_a_big_schedule_stop_in_time_and_start_with_the_nearest_days(api, shop, draft, monkeypatch):
    """With 60 people the answer for every shift took ten seconds of the server, at every drag. The screen checks the
    shifts that are left out one by one, when the manager gets there."""
    api.login(shop["manager"])
    taken = shift_of(draft, MON + timedelta(days=2))
    everything = {d["shift_id"]: d for d in api.get(url(draft, f"/shifts/{taken.shift_id}/drops")).json()}
    clock = iter(range(1000))  # each look at the clock is a second later
    monkeypatch.setattr(editing, "monotonic", lambda: next(clock))
    monkeypatch.setattr(editing, "DROPS_BUDGET_S", 4)

    some = {d["shift_id"]: d for d in api.get(url(draft, f"/shifts/{taken.shift_id}/drops")).json()}

    assert len(some) == 4 < len(everything)
    assert some == {pk: everything[pk] for pk in some}
    days = {str(pk): abs(day - taken.shift.date) for pk, day in Shift.objects.values_list("pk", "date")}
    assert max(days[pk] for pk in some) <= min(days[pk] for pk in everything if pk not in some)


def test_leaving_a_shift_empty_makes_a_hole(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)

    body = api.patch(url(draft, "/assignments"), {"changes": [{"shift_id": str(taken.shift_id)}]}).json()

    assert body["after"]["holes"] == 1 and body["after"]["is_complete"] is False
    draft.refresh_from_db()
    assert draft.is_complete is False and draft.scores["holes"] == 1


def test_pins_survive_arranging_again(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)

    pinned = api.post(url(draft, f"/shifts/{taken.shift_id}/pin"), {"pinned": True})
    assert pinned.status_code == 200 and pinned.json()["pinned"] is True

    api.patch(
        url(draft, "/assignments"), {"changes": [{"shift_id": str(shift_of(draft, MON + timedelta(1)).shift_id)}]}
    )
    hole = Assignment.objects.get(shift__version=draft, employee__isnull=True)
    # "Zostaw bez obsady" can be pinned too, so arranging again does not fill the slot.
    assert api.post(url(draft, f"/shifts/{hole.shift_id}/pin"), {"pinned": True}).json()["pinned"] is True

    run = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST)
    second = run.versions.get()
    again = Assignment.objects.get(shift__version=second, shift__slot_key=taken.shift.slot_key)
    assert again.employee_id == taken.employee_id and again.pinned is True
    empty = Assignment.objects.get(shift__version=second, shift__slot_key=hole.shift.slot_key)
    assert empty.employee_id is None and empty.pinned is True
    draft.refresh_from_db()
    assert draft.status == ScheduleVersion.Status.SUPERSEDED  # the older draft is history now


def test_publishing_records_history_and_notifies_employees(api, shop, draft):
    api.login(shop["manager"])

    response = api.post(url(draft, "/publish"))

    assert response.status_code == 200 and response.json()["status"] == "published"
    working = set(Assignment.objects.filter(shift__version=draft).values_list("employee", flat=True)) - {None}
    said = {key: response.json()[key] for key in ("correction", "changed_people", "seen_by", "notified", "not_joined")}
    assert said == {
        "correction": False,
        "changed_people": [],
        "seen_by": len(working),
        "notified": len(shop["people"]),
        "not_joined": [],
    }
    draft.refresh_from_db()
    shop["period"].refresh_from_db()
    assert draft.status == "published" and draft.published_at is not None
    assert shop["period"].status == SchedulePeriod.Status.PUBLISHED
    events = AssignmentEvent.objects.filter(period=shop["period"])
    assert events.count() == 12 and set(events.values_list("reason", flat=True)) == {"generated"}
    notified = set(Notification.objects.filter(kind="schedule_published").values_list("user", flat=True))
    assert notified == {p.membership.user_id for p in shop["people"]}
    assert api.get(url(draft)).json()["editable"] is False
    assert (
        api.patch(
            url(draft, "/assignments"), {"changes": [{"shift_id": str(shift_of(draft, MON).shift_id)}]}
        ).status_code
        == 409
    )


def test_only_people_who_can_open_the_schedule_count_as_seeing_it(api, shop, draft):
    """Somebody taken off the company keeps their past shifts in the schedule, but no longer opens the app."""
    gone = shift_of(draft, MON).employee
    gone.is_active, gone.removed_at = False, timezone.now()
    gone.save()
    working = set(Assignment.objects.filter(shift__version=draft).values_list("employee", flat=True)) - {None}

    done = editing.publish_version(draft, shop["manager"], notify=False)

    assert done.seen_by == len(working) - 1 and done.notified == 0 and done.not_joined == []


def test_correcting_a_published_schedule_starts_a_draft_copy(api, shop, draft):
    api.login(shop["manager"])
    api.post(url(draft, "/publish"))

    copy = api.post(url(draft, "/draft"))
    assert copy.status_code == 201 and copy.json()["number"] == 2 and copy.json()["status"] == "draft"
    assert api.post(url(draft, "/draft")).json()["id"] == copy.json()["id"]  # the same draft again
    corrected = ScheduleVersion.objects.get(pk=copy.json()["id"])
    assert Shift.objects.filter(version=corrected).count() == 12

    taken = shift_of(corrected, MON)
    free = free_person(shop, corrected, MON)
    assert api.get(url(corrected)).json()["changed_people"] == []
    api.patch(
        url(corrected, "/assignments"), {"changes": [{"shift_id": str(taken.shift_id), "employee_id": str(free.pk)}]}
    )
    changed = api.get(url(corrected)).json()["changed_people"]
    assert len(changed) == 2 and api.get(url(draft)).json()["changed_people"] == []
    corrected_now = api.post(url(corrected, "/publish"))
    assert corrected_now.status_code == 200
    assert corrected_now.json()["correction"] is True and corrected_now.json()["changed_people"] == changed

    draft.refresh_from_db()
    assert draft.status == "superseded"
    manual = AssignmentEvent.objects.filter(reason="manual")
    assert manual.count() == 1 and manual.get().to_employee_id == free.pk
    assert manual.get().from_employee_id == taken.employee_id
    assert Notification.objects.filter(kind="schedule_published", payload__changed=True).exists()


def test_a_published_schedule_can_be_corrected_after_its_position_is_removed(api, shop, draft):
    """Removing a position keeps it in the schedules arranged earlier, so the people there still work on it."""
    api.login(shop["manager"])
    assert api.post(url(draft, "/publish")).status_code == 200
    assert api.client.delete(f"/api/positions/{shop['position'].id}").status_code == 200

    assert api.get(url(draft)).json()["hard_problems"] == []
    corrected = ScheduleVersion.objects.get(pk=api.post(url(draft, "/draft")).json()["id"])
    taken, free = shift_of(corrected, MON), free_person(shop, corrected, MON)
    change = [{"shift_id": str(taken.shift_id), "employee_id": str(free.pk)}]
    assert api.patch(url(corrected, "/assignments"), {"changes": change}).status_code == 200
    assert api.post(url(corrected, "/publish")).status_code == 200


def test_correcting_from_an_old_screen_copies_the_newest_publication(api, shop, draft):
    """Two managers: one has the first publication on the screen while the other publishes a correction of it."""
    api.login(shop["manager"])
    assert api.post(url(draft, "/publish")).status_code == 200
    correction = ScheduleVersion.objects.get(pk=api.post(url(draft, "/draft")).json()["id"])
    taken, free = shift_of(correction, MON), free_person(shop, correction, MON)
    change = [{"shift_id": str(taken.shift_id), "employee_id": str(free.pk)}]
    assert api.patch(url(correction, "/assignments"), {"changes": change}).status_code == 200
    assert api.post(url(correction, "/publish")).status_code == 200

    from_old_screen = api.post(url(draft, "/draft"))

    assert from_old_screen.status_code == 201 and from_old_screen.json()["number"] == 3
    copied = Assignment.objects.get(shift__version=from_old_screen.json()["id"], shift__slot_key=taken.shift.slot_key)
    assert copied.employee == free


def test_deleting_a_draft_brings_back_the_attempt_before_it(api, shop, draft):
    api.login(shop["manager"])
    newer = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST).versions.get()
    draft.refresh_from_db()
    assert draft.status == "superseded"

    assert api.client.delete(url(newer)).status_code == 200

    # Only the newest draft goes: the attempt before it is the editable draft again.
    left = dict(ScheduleVersion.objects.filter(period=shop["period"]).values_list("number", "status"))
    assert left == {draft.number: "draft"}
    assert Shift.objects.filter(version=draft).exists() and not Shift.objects.filter(version_id=newer.pk).exists()
    assert api.get(url(draft)).json()["editable"] is True
    shop["period"].refresh_from_db()
    assert shop["period"].status == SchedulePeriod.Status.DRAFT
    period = api.get(f"/api/locations/{shop['location'].id}/periods").json()[0]
    assert period["latest_version_id"] == str(draft.id)


def test_deleting_a_new_draft_brings_back_the_manual_changes_of_the_one_before(api, shop, draft):
    # "Ułóż inaczej" and the assistant promise this: the bin gives back the current draft with its changes.
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    free = free_person(shop, draft, MON)
    change = {"changes": [{"shift_id": str(taken.shift_id), "employee_id": str(free.pk)}]}
    assert api.patch(url(draft, "/assignments"), change).status_code == 200
    run = request_generation(_ctx(shop), [shop["period"]], different=True)[0]
    newer = run_generation(run.pk, **FAST).versions.get()

    assert api.client.delete(url(newer)).status_code == 200

    taken.refresh_from_db()
    assert taken.employee_id == free.pk and taken.manual is True
    assert api.get(url(draft)).json()["editable"] is True
    period = api.get(f"/api/locations/{shop['location'].id}/periods").json()[0]
    assert period["latest_version_id"] == str(draft.id) and period["manual_changes"] == 1


def test_going_back_to_an_older_draft_keeps_every_attempt(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    free = free_person(shop, draft, MON)
    api.patch(url(draft, "/assignments"), {"changes": [{"shift_id": str(taken.shift_id), "employee_id": str(free.pk)}]})
    Assignment.objects.filter(pk=shift_of(draft, MON + timedelta(days=1)).pk).update(pinned=True)
    newer = run_generation(request_generation(_ctx(shop), [shop["period"]], different=True)[0].pk, **FAST)
    newer = newer.versions.get()
    assert api.get(url(draft)).json()["restorable"] is True
    assert api.get(url(newer)).json()["restorable"] is False  # already the current one

    response = api.post(url(draft, "/restore"))

    assert response.status_code == 201
    body = response.json()
    assert body["number"] == 3 and body["status"] == "draft" and body["restored_from"] == 1
    left = dict(ScheduleVersion.objects.filter(period=shop["period"]).values_list("number", "status"))
    assert left == {1: "superseded", 2: "superseded", 3: "draft"}  # nothing is lost
    copy = ScheduleVersion.objects.get(pk=body["id"])
    before = Assignment.objects.filter(shift__version=draft).order_by("shift__slot_key")
    after = Assignment.objects.filter(shift__version=copy).order_by("shift__slot_key")
    fields = ("shift__slot_key", "employee", "pinned", "manual", "forced", "borrowed")
    assert list(after.values_list(*fields)) == list(before.values_list(*fields))
    shown = api.get(url(copy)).json()
    assert shown["editable"] is True and shown["restorable"] is False
    assert [h["restored_from"] for h in shown["history"]] == [1, None, None]
    assert shown["scores"]["holes"] == draft.scores["holes"]
    # The attempt in between can be brought back the same way.
    assert api.post(url(newer, "/restore")).json()["number"] == 4


def test_going_back_is_only_for_drafts_since_the_last_publication(api, shop, draft):
    api.login(shop["manager"])
    published = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST).versions.get()
    assert api.post(url(published, "/publish")).status_code == 200
    corrected = ScheduleVersion.objects.get(pk=api.post(url(published, "/draft")).json()["id"])
    run_generation(request_generation(_ctx(shop), [shop["period"]], different=True)[0].pk, **FAST)

    for version, reason in ((draft, "przed publikacją"), (published, "opublikowanej")):
        assert api.get(url(version)).json()["restorable"] is False
        refused = api.post(url(version, "/restore"))
        assert refused.status_code == 409 and reason in refused.json()["detail"]
    assert api.get(url(corrected)).json()["restorable"] is True

    request_generation(_ctx(shop), [shop["period"]])
    busy = api.post(url(corrected, "/restore"))

    assert busy.status_code == 409 and "układa" in busy.json()["detail"]
    assert ScheduleVersion.objects.filter(period=shop["period"]).count() == 4


def test_deleting_an_older_attempt_leaves_the_current_draft(api, shop, draft):
    api.login(shop["manager"])
    newer = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST).versions.get()

    assert api.client.delete(url(draft)).status_code == 200  # the version on screen, not the newest

    left = dict(ScheduleVersion.objects.filter(period=shop["period"]).values_list("number", "status"))
    assert left == {newer.number: "draft"}
    assert api.get(url(newer)).json()["editable"] is True
    shop["period"].refresh_from_db()
    assert shop["period"].status == SchedulePeriod.Status.DRAFT


def test_deleting_the_only_draft_reopens_availability(api, shop, draft):
    api.login(shop["manager"])

    assert api.client.delete(url(draft)).status_code == 200

    assert not ScheduleVersion.objects.filter(period=shop["period"]).exists()
    assert not Shift.objects.exists()
    shop["period"].refresh_from_db()
    assert shop["period"].status == SchedulePeriod.Status.COLLECTING
    period = api.get(f"/api/locations/{shop['location'].id}/periods").json()[0]
    assert period["latest_version_id"] is None and period["status"] == "collecting"
    asked = api.post(f"/api/periods/{shop['period'].id}/ask-availability", {"only_missing": False})
    assert asked.status_code == 200


def test_deleting_corrections_brings_back_the_published_schedule(api, shop, draft):
    api.login(shop["manager"])
    published = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST).versions.get()
    assert api.post(url(published, "/publish")).status_code == 200
    corrected = ScheduleVersion.objects.get(pk=api.post(url(published, "/draft")).json()["id"])
    taken = shift_of(corrected, MON)
    api.patch(url(corrected, "/assignments"), {"changes": [{"shift_id": str(taken.shift_id)}]})
    again = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST).versions.get()

    # Without saying that it is the published one (a screen from before the publication) nothing goes.
    assert api.client.delete(url(published)).status_code == 409
    assert api.client.delete(url(again)).status_code == 200

    # Only the newest draft goes: the correction before it is the draft again.
    left = dict(ScheduleVersion.objects.filter(period=shop["period"]).values_list("number", "status"))
    assert left == {1: "superseded", 2: "published", 3: "draft"}
    assert api.client.delete(url(corrected)).status_code == 200
    left = dict(ScheduleVersion.objects.filter(period=shop["period"]).values_list("number", "status"))
    assert left == {1: "superseded", 2: "published"}  # never revives a version from before the publication
    assert Shift.objects.filter(version=published).count() == 12
    shop["period"].refresh_from_db()
    assert shop["period"].status == SchedulePeriod.Status.PUBLISHED
    period = api.get(f"/api/locations/{shop['location'].id}/periods").json()[0]
    assert period["latest_version_id"] == period["published_version_id"] == str(published.id)
    assert api.post(url(published, "/draft")).json()["number"] == 3  # correcting starts over from the published one


def test_draft_cannot_be_deleted_while_arranging(api, shop, draft):
    api.login(shop["manager"])
    request_generation(_ctx(shop), [shop["period"]])

    response = api.client.delete(url(draft))

    assert response.status_code == 409 and "układa" in response.json()["detail"]
    assert ScheduleVersion.objects.filter(pk=draft.pk).exists()


def test_employee_cannot_delete_the_draft(api, shop, draft):
    api.login(shop["worker"])

    assert api.client.delete(url(draft)).status_code == 403
    assert ScheduleVersion.objects.filter(pk=draft.pk).exists()


def test_days_that_have_passed_can_be_corrected_and_the_correction_stays(api, shop, draft, monkeypatch):
    """Someone swapped outside the app: the manager fixes the past shift so the hours are counted as worked."""
    api.login(shop["manager"])
    api.post(url(draft, "/publish"))
    today = MON + timedelta(days=2)
    monkeypatch.setattr(timezone, "localdate", lambda *args, **kwargs: today)
    correction = ScheduleVersion.objects.get(pk=api.post(url(draft, "/draft")).json()["id"])
    taken = shift_of(correction, MON)
    free = free_person(shop, correction, MON)
    was = taken.employee_id

    saved = api.patch(
        url(correction, "/assignments"), {"changes": [{"shift_id": str(taken.shift_id), "employee_id": str(free.pk)}]}
    )

    assert saved.status_code == 200
    taken.refresh_from_db()
    # A correction of the past is pinned by itself: arranging again must not undo what really happened.
    assert taken.employee_id == free.pk and taken.pinned is True
    assert next(s for s in api.get(url(correction)).json()["shifts"] if s["id"] == str(taken.shift_id))["past"]

    run = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, today=today, **FAST)
    assert run.status == "succeeded", run.error
    again = Assignment.objects.get(shift__version=run.versions.get(), shift__slot_key=taken.shift.slot_key)
    assert again.employee_id == free.pk

    assert api.post(url(run.versions.get(), "/publish")).status_code == 200
    hours = {
        e: Assignment.objects.filter(shift__version__status="published", shift__date=MON, employee=e).count()
        for e in (was, free.pk)
    }
    assert hours == {was: 0, free.pk: 1}


def test_arranging_again_leaves_shifts_that_have_started_today(api, shop, draft, monkeypatch, subscribe):
    """Someone is working this morning's shift: arranging the rest of the week again must not give it (and its hours)
    to somebody else, bring back a place the manager removed since, or undo the manager's correction of it."""
    assert api.login(shop["manager"]).post(url(draft, "/publish")).status_code == 200
    today, noon = MON + timedelta(days=2), timezone.make_aware(datetime.combine(MON + timedelta(days=2), time(12)))
    monkeypatch.setattr(timezone, "now", lambda: noon)
    subscribe(shop["company"])
    works, other = Assignment.objects.filter(shift__version=draft, shift__date=today).order_by("shift__slot_key")
    AvailabilityDay.objects.create(employee=works.employee, date=today, state="cannot")

    def arranged(**kwargs):
        run = run_generation(request_generation(_ctx(shop), [shop["period"]], **kwargs)[0].pk, **FAST)
        assert run.status == "succeeded", run.error
        version = run.versions.get()
        rows = Assignment.objects.filter(shift__version=version, shift__date=today).order_by("shift__slot_key")
        return version, [row.employee for row in rows]

    again, people = arranged(different=True)
    assert people == [works.employee, other.employee]

    free = free_person(shop, again, today)
    change = [{"shift_id": str(shift_of(again, today, other.employee).shift_id), "employee_id": str(free.pk)}]
    assert api.login(shop["manager"]).patch(url(again, "/assignments"), {"changes": change}).status_code == 200
    corrected, people = arranged()
    assert people == [works.employee, free]

    gone = shift_of(corrected, today, works.employee).shift_id
    assert api.login(shop["manager"]).client.delete(url(corrected, f"/shifts/{gone}")).status_code == 204
    assert arranged()[1] == [free]


def test_manager_can_force_a_person_who_cannot_work(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    free = free_person(shop, draft, MON)
    AvailabilityDay.objects.create(employee=free, date=MON, state="cannot")
    change = {"changes": [{"shift_id": str(taken.shift_id), "employee_id": str(free.pk)}]}

    check = api.post(url(draft, "/check"), change).json()
    assert check["ok"] is False and check["can_force"] is True and "nie mogę" in check["problems"][0]
    assert api.patch(url(draft, "/assignments"), change).status_code == 409

    forced = api.patch(url(draft, "/assignments"), {**change, "force": True})

    assert forced.status_code == 200
    taken.refresh_from_db()
    assert taken.employee_id == free.pk and taken.forced is True and taken.pinned is True
    body = api.get(url(draft)).json()
    row = next(s for s in body["shifts"] if s["id"] == str(taken.shift_id))
    assert row["forced"] is True and "nie mogę" in row["overridden"][0] and row["problems"] == []
    assert body["hard_problems"] == [] and body["scores"]["hard_violations"] == 0
    # The override never blocks publishing, and arranging again keeps it.
    assert api.post(url(draft, "/publish")).status_code == 200
    run = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST)
    assert run.status == "succeeded", run.error
    again = Assignment.objects.get(shift__version=run.versions.get(), shift__slot_key=taken.shift.slot_key)
    assert again.employee_id == free.pk and again.forced is True and again.pinned is True


def test_two_shifts_at_the_same_time_cannot_be_forced(api, shop, draft):
    """Nobody can work two shifts at once: that is a mistake, not a decision, so the override does not apply."""
    api.login(shop["manager"])
    a, b = Assignment.objects.filter(shift__version=draft, shift__date=MON).order_by("shift__slot_key")
    change = {"changes": [{"shift_id": str(a.shift_id), "employee_id": str(b.employee_id)}], "force": True}

    check = api.post(url(draft, "/check"), change).json()
    refused = api.patch(url(draft, "/assignments"), change)

    assert check["ok"] is False and check["can_force"] is False
    assert refused.status_code == 409 and "na tej samej zmianie" in refused.json()["detail"]
    a.refresh_from_db()
    assert a.employee_id != b.employee_id and a.forced is False
    explained = api.get(url(draft, f"/shifts/{a.shift_id}/explain")).json()
    blocked = next(c for c in explained["candidates"] if c["employee_id"] == str(b.employee_id))
    assert blocked["possible"] is False and blocked["can_force"] is False


def test_an_override_does_not_cover_a_later_change_silently(api, shop, draft):
    """One "Wpisz mimo to" must not switch off a "no exceptions" rule for that person's next shifts."""
    from apps.rules.models import RuleSetting

    api.login(shop["manager"])
    person = shop["people"][0]
    person.max_hours_month = 8
    person.save(update_fields=["max_hours_month"])
    RuleSetting.objects.update_or_create(
        location=shop["location"],
        rule_code="personal_max_hours",
        defaults={"enabled": True, "is_hard": True, "position": 1},
    )
    works = Assignment.objects.filter(shift__version=draft, employee=person).values_list("shift__date", flat=True)
    others = Assignment.objects.filter(shift__version=draft).exclude(shift__date__in=list(works))
    others = others.order_by("shift__date")
    first, second = others[0], others.exclude(shift__date=others[0].shift.date)[0]
    put = lambda a: {"changes": [{"shift_id": str(a.shift_id), "employee_id": str(person.pk)}]}  # noqa: E731

    # The draft already has the person over the maximum; one more shift is forced.
    assert api.patch(url(draft, "/assignments"), {**put(first), "force": True}).status_code == 200

    check = api.post(url(draft, "/check"), put(second)).json()
    assert check["ok"] is False and check["can_force"] is True and "maksimum" in " ".join(check["problems"])
    assert api.patch(url(draft, "/assignments"), put(second)).status_code == 409
    # Taking the person off a shift is never held up by the override.
    off = {"changes": [{"shift_id": str(first.shift_id), "employee_id": None}]}
    assert api.post(url(draft, "/check"), off).json()["ok"] is True


def test_shifts_come_off_someone_over_the_maximum_one_by_one(api, shop, draft):
    """The maximum went down after the schedule was arranged. Every shift less is better, though the sentence about the
    hours is a new one each time; a shift more is still refused."""
    api.login(shop["manager"])
    person = shop["people"][0]
    person.max_hours_month = 8
    person.save(update_fields=["max_hours_month"])
    RuleSetting.objects.update_or_create(
        location=shop["location"],
        rule_code="personal_max_hours",
        defaults={"enabled": True, "is_hard": True, "position": 1},
    )
    rows = Assignment.objects.filter(shift__version=draft).order_by("shift__date")
    first, second = rows.filter(employee=person)[:2]
    other = rows.exclude(shift__date__in=rows.filter(employee=person).values("shift__date"))[0]
    put = lambda a, e: {"changes": [{"shift_id": str(a.shift_id), "employee_id": e and str(e.pk)}]}  # noqa: E731

    assert api.patch(url(draft, "/assignments"), put(other, person)).status_code == 409
    for row in (first, second):
        assert api.patch(url(draft, "/assignments"), put(row, None)).status_code == 200


def someone_responsible(shop, *people):
    """ "Ktoś odpowiedzialny na zamknięciu" without exceptions, on every shift; only `people` count as responsible."""
    lead = Position.objects.create(location=shop["location"], name="Zmianowy")
    for person in people:
        person.positions.add(lead)
    ShiftType.objects.filter(pk=shop["shift_type"].pk).update(is_closing=True)
    RuleSetting.objects.create(
        location=shop["location"],
        rule_code="min_position_on_closing",
        position=1,
        is_hard=True,
        params={"position": str(lead.pk), "count": 1},
    )


def test_the_manager_may_leave_a_closing_without_anyone_responsible(api, shop, draft):
    """Somebody fell ill: the rule holds for the generator, the manager says it once and may publish."""
    someone_responsible(shop, *shop["people"])
    api.login(shop["manager"])
    first, last = Assignment.objects.filter(shift__version=draft, shift__date=MON).order_by("shift__slot_key")
    off = lambda row, **more: {"changes": [{"shift_id": str(row.shift_id), "employee_id": None}], **more}  # noqa: E731
    assert api.patch(url(draft, "/assignments"), off(first)).status_code == 200  # the other one is still there

    check = api.post(url(draft, "/check"), off(last)).json()
    refused = api.patch(url(draft, "/assignments"), off(last))
    assert (check["ok"], check["can_force"], refused.status_code) == (False, True, 409)
    assert "brakuje osoby ze stanowiska Zmianowy" in refused.json()["detail"]

    assert api.patch(url(draft, "/assignments"), off(last, force=True)).status_code == 200
    assert api.get(url(draft)).json()["hard_problems"] == []
    last.refresh_from_db()
    assert (last.employee_id, last.forced, last.pinned) == (None, True, False)
    assert api.post(url(draft, "/publish")).status_code == 200

    run = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST)
    again = Assignment.objects.filter(shift__version=run.versions.get(), shift__date=MON)
    assert not again.filter(employee__isnull=True).exists()  # arranging again looks for someone


def test_moving_the_only_responsible_person_away_can_be_forced(api, shop, draft):
    on_monday = Assignment.objects.filter(shift__version=draft, shift__date=MON).order_by("shift__slot_key")
    keeps, moves = (row.employee for row in on_monday)
    someone_responsible(shop, *(p for p in shop["people"] if p.pk != keeps.pk))
    api.login(shop["manager"])
    source = on_monday.get(employee=moves)
    free_days = Assignment.objects.filter(shift__version=draft).exclude(
        shift__date__in=Assignment.objects.filter(shift__version=draft, employee=moves).values("shift__date")
    )
    target = free_days.first()
    Assignment.objects.filter(pk=target.pk).update(employee=None)
    changes = [
        {"shift_id": str(target.shift_id), "employee_id": str(moves.pk)},
        {"shift_id": str(source.shift_id), "employee_id": None},
    ]

    check = api.post(url(draft, "/check"), {"changes": changes}).json()
    saved = api.patch(url(draft, "/assignments"), {"changes": changes, "force": True})

    assert check["ok"] is False and check["can_force"] is True
    assert saved.status_code == 200
    source.refresh_from_db()
    target.refresh_from_db()
    assert source.forced and not target.forced  # the closing is what was overruled, not the shift that gets them


def test_target_and_maximum_are_for_the_days_of_the_schedule(api, shop, draft):
    """The hours beside them are of this one week, so a whole month's numbers said nothing about it."""
    first, second, third = shop["people"]
    days = monthrange(MON.year, MON.month)[1]
    EmployeeProfile.objects.filter(pk=first.pk).update(target_fte=100)
    EmployeeProfile.objects.filter(pk=second.pk).update(target_hours_month=10 * days, max_hours_month=11 * days)
    api.login(shop["manager"])

    shown = {e["id"]: (e["target_hours"], e["max_hours"]) for e in api.get(url(draft)).json()["employees"]}
    week = full_time_hours(MON, MON + timedelta(days=6))
    assert shown == {str(first.pk): (week, None), str(second.pk): (70, 77), str(third.pk): (None, None)}
    slot = shift_of(draft, MON)
    people = api.get(url(draft, f"/shifts/{slot.shift_id}/explain")).json()["candidates"]
    assert {p["employee_id"]: (p["target_hours"], p["max_hours"]) for p in people} == shown


def test_the_sum_of_hours_and_what_is_missing_to_the_job_or_the_target(api, shop, draft):
    first, second, third = shop["people"]
    days = monthrange(MON.year, MON.month)[1]
    # Who works what is fixed here, never left to the generator: two shifts of 8 hours, three, and none.
    shifts = list(Assignment.objects.filter(shift__version=draft).order_by("shift__start_at", "pk"))
    Assignment.objects.filter(shift__version=draft).update(employee=None)
    Assignment.objects.filter(pk__in=[a.pk for a in shifts[:2]]).update(employee=first)
    Assignment.objects.filter(pk__in=[a.pk for a in shifts[2:5]]).update(employee=second)
    # The maximum lowers the target that follows the job, never the hours the job itself has.
    EmployeeProfile.objects.filter(pk=first.pk).update(target_fte=100, max_hours_month=days)
    EmployeeProfile.objects.filter(pk=second.pk).update(target_hours_month=10 * days)
    api.login(shop["manager"])

    def people():
        return {e["id"]: e for e in api.get(url(draft)).json()["employees"]}

    before = people()
    week = full_time_hours(MON, MON + timedelta(days=6))
    full, own, none = (before[str(p.pk)] for p in (first, second, third))
    assert (full["job_fte"], full["job_hours"], full["target_hours"]) == (100, week, 7)
    assert (full["hours"], full["hours_total"], full["hours_missing"]) == (16, 16, week - 16)
    assert (own["job_hours"], own["hours"], own["hours_missing"]) == (None, 24, 70 - 24)
    assert (none["hours_total"], none["hours_missing"]) == (0, 0)

    # A published shift in another location on these days counts, a draft there does not.
    other = Location.objects.create(company=shop["company"], name="Drugi")
    period = SchedulePeriod.objects.create(location=other, start=MON, end=MON + timedelta(days=6), status="published")
    version = ScheduleVersion.objects.create(period=period, number=1, status="published")
    start = datetime.combine(MON + timedelta(days=6), time(8), tzinfo=WARSAW)
    away = Shift.objects.create(
        version=version, location=other, position=Position.objects.create(location=other, name="Kasa"),
        date=start.date(), start_at=start, end_at=start + timedelta(hours=6), slot_key="away",
    )  # fmt: skip
    Assignment.objects.create(shift=away, employee=first)
    after = people()[str(first.pk)]
    assert (after["hours"], after["hours_elsewhere"]) == (16, 6)
    assert (after["hours_total"], after["hours_missing"]) == (22, week - 22)
    ScheduleVersion.objects.filter(pk=version.pk).update(status="draft")
    assert people()[str(first.pk)]["hours_total"] == 16

    # Nothing is missing for a person switched off, nor in a deleted schedule (only its started shifts are left).
    EmployeeProfile.objects.filter(pk=first.pk).update(is_active=False)
    assert people()[str(first.pk)]["hours_missing"] == 0
    ScheduleVersion.objects.filter(pk=draft.pk).update(status="published")
    assert all(e["hours_missing"] == 0 for e in people().values())


def test_the_target_and_what_is_missing_agree_in_a_week_whose_new_month_starts_with_a_holiday(api, shop):
    """Saturday, 1 May 2027: the target said 40 hours beside a shortage counted from 32."""
    person = shop["people"][0]
    EmployeeProfile.objects.filter(pk=person.pk).update(target_fte=100)
    start = datetime(2027, 4, 26).date()
    period = SchedulePeriod.objects.create(location=shop["location"], start=start, end=start + timedelta(days=6))
    empty = ScheduleVersion.objects.create(period=period, number=1)
    api.login(shop["manager"])

    row = next(e for e in api.get(url(empty)).json()["employees"] if e["id"] == str(person.pk))
    assert (row["target_hours"], row["job_hours"], row["hours_missing"]) == (32, 32, 32)


def test_the_target_of_hours_never_stops_the_manager(api, shop, draft):
    """Whoever loses a shift falls below the target, and there is no shift to put them on "anyway"."""
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    hours = 8 * Assignment.objects.filter(shift__version=draft, employee=taken.employee_id).count()
    EmployeeProfile.objects.filter(pk=taken.employee_id).update(target_hours_month=round(hours * 28 / 7))
    RuleSetting.objects.create(location=shop["location"], rule_code="target_hours", position=1, is_hard=True)
    off = {"changes": [{"shift_id": str(taken.shift_id), "employee_id": None}]}

    check = api.post(url(draft, "/check"), off).json()
    assert check["ok"] is True and "a cel to" in check["warnings"][0]
    assert api.patch(url(draft, "/assignments"), off).status_code == 200
    body = api.get(url(draft)).json()
    assert body["hard_problems"] == [] and "a cel to" in body["accepted_problems"][0]
    assert api.post(url(draft, "/publish")).status_code == 200


def test_hours_already_worked_do_not_stop_a_correction(api, shop, draft, monkeypatch, subscribe):
    """The maximum was lowered in the middle of the month, below what the person has already worked."""
    person = shop["people"][0]
    Assignment.objects.filter(shift__version=draft, employee=person, shift__date__gt=MON + timedelta(days=3)).update(
        employee=None
    )
    EmployeeProfile.objects.filter(pk=person.pk).update(max_hours_month=8)
    RuleSetting.objects.create(location=shop["location"], rule_code="personal_max_hours", position=1, is_hard=True)
    api.login(shop["manager"])
    [problem] = api.get(url(draft)).json()["hard_problems"]
    assert "maksimum" in problem

    friday = timezone.make_aware(datetime.combine(MON + timedelta(days=4), time(3)))
    monkeypatch.setattr(timezone, "now", lambda: friday)
    subscribe(shop["company"])
    api.login(shop["manager"])

    assert api.get(url(draft)).json()["hard_problems"] == []
    assert api.post(url(draft, "/publish")).status_code == 200


def test_a_rule_tightened_after_publishing_does_not_stop_a_correction(api, shop, draft):
    """People work by the published schedule already, so what it breaks since then is a warning, not a reason to hold
    back a correction about something else. Until 25.12.2026 every old break had to be fixed or forced first."""

    def tighten():
        RuleSetting.objects.create(
            location=shop["location"], rule_code="max_shifts_per_week", position=1, is_hard=True, params={"shifts": 3}
        )

    api.login(shop["manager"])
    rows = Assignment.objects.filter(shift__version=draft).order_by("shift__date", "shift__slot_key")
    for n, row in enumerate(rows):  # 12 places for 3 people: everybody has 4 shifts in the week
        Assignment.objects.filter(pk=row.pk).update(employee=shop["people"][n % 3])
    tighten()
    body = api.get(url(draft)).json()
    assert len(body["hard_problems"]) == 3 and body["accepted_problems"] == []
    assert api.post(url(draft, "/publish")).status_code == 409  # nobody works by it yet

    RuleSetting.objects.all().delete()
    assert api.post(url(draft, "/publish")).status_code == 200
    tighten()
    assert len(api.get(url(draft)).json()["hard_problems"]) == 3  # "Złamane zasady" of the published schedule
    correction = ScheduleVersion.objects.get(pk=api.post(url(draft, "/draft")).json()["id"])
    body = api.get(url(correction)).json()
    assert body["hard_problems"] == [] and len(body["accepted_problems"]) == 3

    # One more shift for somebody makes an old problem worse: still only with "Wpisz mimo to".
    taken, busier = shift_of(correction, MON), free_person(shop, correction, MON)
    more = {"changes": [{"shift_id": str(taken.shift_id), "employee_id": str(busier.pk)}]}
    assert api.patch(url(correction, "/assignments"), more).status_code == 409
    Assignment.objects.filter(pk=taken.pk).update(employee=busier)
    body = api.get(url(correction)).json()
    assert len(body["hard_problems"]) == 1 and len(body["accepted_problems"]) == 1
    refused = api.post(url(correction, "/publish"))
    assert refused.status_code == 409 and body["hard_problems"][0] in refused.json()["detail"]

    Assignment.objects.filter(pk=taken.pk).update(employee=taken.employee)
    off = {"changes": [{"shift_id": str(taken.shift_id), "employee_id": None}]}
    assert api.patch(url(correction, "/assignments"), off).status_code == 200
    assert api.post(url(correction, "/publish")).status_code == 200


def test_a_shift_moved_to_other_hours_is_not_an_old_problem(api, shop, draft):
    """The day's hours changed and the schedule was arranged again: the same person on the same place works at another
    time, so too short a rest is new, even though the published schedule has them there too."""
    api.login(shop["manager"])
    tuesday = MON + timedelta(days=1)
    monday = shift_of(draft, MON)
    if shift_of(draft, tuesday, monday.employee) is None:
        Assignment.objects.filter(pk=shift_of(draft, tuesday).pk).update(employee=monday.employee)
    RuleSetting.objects.all().delete()
    RuleSetting.objects.create(
        location=shop["location"], rule_code="min_rest_between_shifts", position=1, is_hard=True, params={"hours": 11}
    )
    assert api.post(url(draft, "/publish")).status_code == 200
    correction = ScheduleVersion.objects.get(pk=api.post(url(draft, "/draft")).json()["id"])
    moved = shift_of(correction, MON, monday.employee).shift
    Shift.objects.filter(pk=moved.pk).update(
        start_at=moved.start_at + timedelta(hours=8), end_at=moved.end_at + timedelta(hours=8)
    )

    body = api.get(url(correction)).json()
    assert len(body["hard_problems"]) == 1 and body["accepted_problems"] == []
    assert api.post(url(correction, "/publish")).status_code == 409


def test_two_shifts_at_once_stop_a_correction_even_when_published(api, shop, draft):
    """Nobody can work both, so it is a mistake to correct, also when the published schedule has it."""
    api.login(shop["manager"])
    assert api.post(url(draft, "/publish")).status_code == 200
    a, b = Assignment.objects.filter(shift__version=draft, shift__date=MON).order_by("shift__slot_key")
    Shift.objects.filter(pk=a.shift_id).update(start_at=a.shift.start_at + timedelta(hours=1))
    Assignment.objects.filter(pk=a.pk).update(employee=b.employee)
    correction = ScheduleVersion.objects.get(pk=api.post(url(draft, "/draft")).json()["id"])

    assert api.get(url(correction)).json()["hard_problems"]
    assert api.post(url(correction, "/publish")).status_code == 409


def test_override_ends_when_someone_else_takes_the_shift(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    was = taken.employee_id
    free = free_person(shop, draft, MON)
    AvailabilityDay.objects.create(employee=free, date=MON, state="cannot")
    shift = str(taken.shift_id)
    api.patch(
        url(draft, "/assignments"), {"changes": [{"shift_id": shift, "employee_id": str(free.pk)}], "force": True}
    )

    back = api.patch(url(draft, "/assignments"), {"changes": [{"shift_id": shift, "employee_id": str(was)}]})

    assert back.status_code == 200
    taken.refresh_from_db()
    assert taken.employee_id == was and taken.forced is False and taken.pinned is False


def test_fit_colours_where_a_person_wants_can_and_cannot_work(api, shop, draft):
    api.login(shop["manager"])
    mine = shift_of(draft, MON)
    person = mine.employee
    works = set(Assignment.objects.filter(shift__version=draft, employee=person).values_list("shift__date", flat=True))
    tue, wed = [d for d in (MON + timedelta(days=n) for n in range(7)) if d not in works][:2]
    AvailabilityDay.objects.filter(employee=person, date__in=[tue, wed]).delete()
    AvailabilityDay.objects.create(employee=person, date=tue, state="prefer")
    AvailabilityDay.objects.create(employee=person, date=wed, state="cannot")

    body = api.get(url(draft, f"/employees/{person.pk}/fit")).json()

    days = {str(pk): day for pk, day in Shift.objects.filter(version=draft).values_list("pk", "date")}
    held = Assignment.objects.filter(shift__version=draft, employee=person)
    own = {str(pk) for pk in held.values_list("shift_id", flat=True)}
    assert body and not own & {row["shift_id"] for row in body}  # their own shifts are not offered
    fits = {day: {r["fit"] for r in body if days[r["shift_id"]] == day} for day in (MON, tue, wed)}
    assert fits[MON] == {"cannot"}  # the other place of the morning they already work
    assert "inną zmianę" in next(r["reason"] for r in body if days[r["shift_id"]] == MON)
    assert fits[tue] == {"prefer"} and fits[wed] == {"cannot"}
    # Dragged away from the Monday shift, the person is free for the other place that morning.
    moved = api.get(url(draft, f"/employees/{person.pk}/fit?moving_shift_id={mine.shift_id}")).json()
    assert {r["fit"] for r in moved if days[r["shift_id"]] == MON} == {"can"}


def test_read_only_company_can_look_but_not_change(api, shop, draft, subscribe):
    subscribe(shop["company"], days=-1)
    api.login(shop["manager"])
    taken = shift_of(draft, MON)

    assert api.get(url(draft)).json()["editable"] is False
    assert api.patch(url(draft, "/assignments"), {"changes": [{"shift_id": str(taken.shift_id)}]}).status_code == 402
    assert api.post(url(draft, "/publish")).status_code == 402
    assert api.post(url(draft, "/restore")).status_code == 402
    assert api.post(url(draft, f"/shifts/{taken.shift_id}/pin"), {"pinned": True}).status_code == 402
    forced = {"changes": [{"shift_id": str(taken.shift_id)}], "force": True}
    assert api.patch(url(draft, "/assignments"), forced).status_code == 402
    assert api.post(url(draft, "/seats"), seat(shop, MON)).status_code == 402
    assert api.client.delete(url(draft, f"/shifts/{taken.shift_id}")).status_code == 402
    assert api.client.delete(url(draft)).status_code == 402


def test_other_company_gets_404_everywhere(api, shop, draft, make_company):
    other = make_company("Inna")
    api.login(other["manager"])
    taken = shift_of(draft, MON)
    change = {"changes": [{"shift_id": str(taken.shift_id)}]}

    assert api.get(url(draft)).status_code == 404
    assert api.get(url(draft, f"/shifts/{taken.shift_id}/explain")).status_code == 404
    assert api.post(url(draft, "/check"), change).status_code == 404
    assert api.get(url(draft, f"/employees/{taken.employee_id}/fit")).status_code == 404
    assert api.get(url(draft, f"/shifts/{taken.shift_id}/drops")).status_code == 404
    assert api.patch(url(draft, "/assignments"), change).status_code == 404
    assert api.post(url(draft, f"/shifts/{taken.shift_id}/pin"), {"pinned": True}).status_code == 404
    assert api.post(url(draft, "/draft")).status_code == 404
    assert api.post(url(draft, "/restore")).status_code == 404
    assert api.post(url(draft, "/publish")).status_code == 404
    assert api.post(url(draft, "/seats"), seat(shop, MON)).status_code == 404
    assert api.client.delete(url(draft, f"/shifts/{taken.shift_id}")).status_code == 404
    assert api.client.delete(url(draft)).status_code == 404
    assert ScheduleVersion.objects.filter(pk=draft.pk).exists()


def test_person_from_another_company_cannot_be_put_in(api, shop, draft, make_company):
    other = make_company("Inna")
    api.login(shop["manager"])
    taken = shift_of(draft, MON)

    response = api.patch(
        url(draft, "/assignments"),
        {"changes": [{"shift_id": str(taken.shift_id), "employee_id": str(other["employee"].pk)}]},
    )

    assert response.status_code == 404


def test_person_who_left_the_location_meanwhile_gets_a_sentence_not_a_server_error(api, shop, draft):
    """The editor is open in one tab, the person is switched off or removed in another."""
    api.login(shop["manager"])
    person = free_person(shop, draft, MON)
    Assignment.objects.filter(shift__version=draft, employee=person).update(employee=None)
    person.is_active = False
    person.save()
    body = {"changes": [{"shift_id": str(shift_of(draft, MON).shift_id), "employee_id": str(person.pk)}]}

    answers = [
        api.post(url(draft, "/check"), body),
        api.patch(url(draft, "/assignments"), body),
        api.patch(url(draft, "/assignments"), {**body, "force": True}),
    ]

    assert [a.status_code for a in answers] == [404] * 3
    assert {a.json()["detail"] for a in answers} == {"Tej osoby nie ma już w tym lokalu. Odśwież stronę."}


def test_employee_cannot_see_the_draft(api, shop, draft):
    api.login(shop["worker"])

    assert api.get(url(draft)).status_code == 403


def test_employee_list_counts_shifts_in_the_draft(api, shop, draft):
    api.login(shop["manager"])
    rows = api.get(f"/api/locations/{shop['location'].pk}/employees").json()
    expected = {
        str(e): n
        for e, n in Assignment.objects.filter(shift__version=draft, employee__isnull=False)
        .values_list("employee")
        .annotate(n=models.Count("pk"))
    }
    assert {r["id"]: r["draft_shifts"] for r in rows if r["draft_shifts"]} == expected
    assert sum(expected.values()) == 12  # switching someone off tells the manager about these shifts


# ----------------------------------------------------------------- one place more or fewer on a day


def seat(shop, day):
    return {"date": str(day), "shift_type_id": str(shop["shift_type"].pk), "position_id": str(shop["position"].pk)}


def test_adding_a_place_makes_a_hole_and_survives_arranging_again(api, shop, draft):
    api.login(shop["manager"])

    added = api.post(url(draft, "/seats"), seat(shop, MON))

    assert added.status_code == 201
    row = added.json()
    assert row["employee_id"] is None and (row["start_time"], row["end_time"]) == ("06:00", "14:00")
    assert row["shift_type_id"] == str(shop["shift_type"].pk)
    body = api.get(url(draft)).json()
    assert len([s for s in body["shifts"] if s["date"] == str(MON)]) == 3 and body["scores"]["holes"] == 1
    assert StaffingException.objects.get(date=MON).count == 3  # Monday usually needs 2
    setup = api.get(f"/api/locations/{shop['location'].pk}/setup").json()
    assert setup["arranged"] == [{"start": str(MON), "end": str(MON + timedelta(days=6))}]

    again = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST).versions.get()
    assert Shift.objects.filter(version=again, date=MON).count() == 3


def test_removing_a_place_keeps_the_other_person_and_the_numbering(api, shop, draft):
    api.login(shop["manager"])
    first, second = Assignment.objects.filter(shift__version=draft, shift__date=MON).order_by("shift__slot_key")
    Assignment.objects.filter(pk=second.pk).update(pinned=True)

    assert api.client.delete(url(draft, f"/shifts/{first.shift_id}")).status_code == 204

    [left] = Assignment.objects.filter(shift__version=draft, shift__date=MON).select_related("shift")
    assert left.shift.slot_key.endswith("/1") and left.employee_id == second.employee_id and left.pinned is True
    assert StaffingException.objects.get(date=MON).count == 1
    assert api.get(url(draft)).json()["scores"]["slots"] == 11
    # Back to the usual two people: the date no longer differs from other Mondays.
    assert api.post(url(draft, "/seats"), seat(shop, MON)).status_code == 201
    assert not StaffingException.objects.exists()


@pytest.mark.parametrize("removed", ["the other person", "the forced person"])
def test_the_override_goes_with_its_person_when_a_place_is_removed(api, shop, draft, removed):
    """The person from the last place moves to the number that is freed, with the manager's override (or without it)."""
    api.login(shop["manager"])
    first, last = Assignment.objects.filter(shift__version=draft, shift__date=MON).order_by("shift__slot_key")
    forced_at = last if removed == "the other person" else first
    free = free_person(shop, draft, MON)
    AvailabilityDay.objects.create(employee=free, date=MON, state="cannot")
    change = {"changes": [{"shift_id": str(forced_at.shift_id), "employee_id": str(free.pk)}], "force": True}
    assert api.patch(url(draft, "/assignments"), change).status_code == 200

    response = api.client.delete(url(draft, f"/shifts/{first.shift_id}"))

    assert response.status_code == 204, response.json()
    [left] = Assignment.objects.filter(shift__version=draft, shift__date=MON)
    stays = free if removed == "the other person" else last.employee
    assert left.employee == stays and left.forced is (stays == free)


def test_removed_place_of_a_published_schedule_is_in_the_history(api, shop, draft):
    api.login(shop["manager"])
    api.post(url(draft, "/publish"))
    correction = ScheduleVersion.objects.get(pk=api.post(url(draft, "/draft")).json()["id"])
    rows = Assignment.objects.filter(shift__version=correction, shift__date=MON).select_related("shift")
    gone = rows.order_by("-shift__slot_key").first()
    name = gone.employee.membership.user.full_name

    assert api.client.delete(url(correction, f"/shifts/{gone.shift_id}")).status_code == 204
    assert api.get(url(correction)).json()["changed_people"] == [name]
    assert api.post(url(correction, "/publish")).status_code == 200

    event = AssignmentEvent.objects.filter(slot_key=gone.shift.slot_key).order_by("-at").first()
    assert (event.from_employee_id, event.to_employee_id, event.reason) == (gone.employee_id, None, "manual")


def test_places_cannot_change_on_closed_or_past_days_or_in_a_published_schedule(api, shop, draft, monkeypatch):
    api.login(shop["manager"])
    LocationClosure.objects.create(location=shop["location"], date=MON + timedelta(days=5))
    closed = api.post(url(draft, "/seats"), seat(shop, MON + timedelta(days=5)))
    assert closed.status_code == 409 and "zamknięty" in closed.json()["detail"]
    assert api.post(url(draft, "/seats"), seat(shop, MON + timedelta(days=30))).status_code == 400

    monkeypatch.setattr(timezone, "localdate", lambda *args, **kwargs: MON + timedelta(days=2))
    taken = shift_of(draft, MON)
    assert api.post(url(draft, "/seats"), seat(shop, MON)).status_code == 409
    assert api.client.delete(url(draft, f"/shifts/{taken.shift_id}")).status_code == 409
    assert api.get(url(draft)).json()["today"] == str(MON + timedelta(days=2))

    api.post(url(draft, "/publish"))
    later = shift_of(draft, MON + timedelta(days=4))
    assert api.post(url(draft, "/seats"), seat(shop, MON + timedelta(days=4))).status_code == 409
    assert api.client.delete(url(draft, f"/shifts/{later.shift_id}")).status_code == 409
    assert not StaffingException.objects.exists()


def test_removing_a_place_is_refused_when_it_breaks_a_hard_rule(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    # The other person of that shift is the only one who may not close the location alone.
    other = Assignment.objects.filter(shift__version=draft, shift__date=MON).exclude(pk=taken.pk).get().employee
    someone_responsible(shop, *(p for p in shop["people"] if p.pk != other.pk))

    refused = api.client.delete(url(draft, f"/shifts/{taken.shift_id}"))

    assert refused.status_code == 409 and "Tego miejsca nie można usunąć" in refused.json()["detail"]
    assert Shift.objects.filter(pk=taken.shift_id).exists() and not StaffingException.objects.exists()


def test_manager_may_keep_fewer_experienced_people_than_the_staffing_asks(api, shop):
    location = shop["location"]
    StaffingRule.objects.filter(location=location, weekday=MON.weekday()).update(experienced=1)
    expert = shop["people"][0]
    EmployeeProfile.objects.filter(pk=expert.pk).update(experience=3)
    draft = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST).versions.get()
    on_monday = Assignment.objects.filter(shift__version=draft, shift__date=MON)
    assert on_monday.filter(employee=expert).exists()
    assert list(on_monday.filter(shift__needs_experienced=True).values_list("employee", flat=True)) == [expert.pk]
    api.login(shop["manager"])
    taken = on_monday.get(employee=expert)
    free = free_person(shop, draft, MON)
    change = {"changes": [{"shift_id": str(taken.shift_id), "employee_id": str(free.pk)}]}

    saved = api.patch(url(draft, "/assignments"), change)

    assert saved.status_code == 200 and saved.json()["ok"] is True
    assert "doświadczona osoba" in saved.json()["warnings"][0]
    body = api.get(url(draft)).json()
    assert body["hard_problems"] == [] and "doświadczona osoba" in body["accepted_problems"][0]
    # Pinned, the choice survives arranging again instead of making the generator fail.
    assert api.post(url(draft, f"/shifts/{taken.shift_id}/pin"), {"pinned": True}).status_code == 200
    again = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST)
    assert again.status == "succeeded", again.error
    assert (
        Assignment.objects.get(shift__version=again.versions.get(), shift__slot_key=taken.shift.slot_key).employee
        == free
    )
    assert api.post(url(again.versions.get(), "/publish")).status_code == 200
    # After a place is removed, the first place of the day still asks for experience.
    version = ScheduleVersion.objects.get(pk=api.post(url(again.versions.get(), "/draft")).json()["id"])
    first, _ = Shift.objects.filter(version=version, date=MON).order_by("slot_key")
    assert api.client.delete(url(version, f"/shifts/{first.pk}")).status_code == 204
    [left] = Shift.objects.filter(version=version, date=MON)
    assert left.slot_key.endswith("/1") and left.needs_experienced is True


@pytest.fixture
def running(api, shop):
    """A published week with today in the middle of it."""
    today = timezone.localdate()
    period = SchedulePeriod.objects.create(
        location=shop["location"], start=today - timedelta(days=3), end=today + timedelta(days=3)
    )
    run = run_generation(request_generation(_ctx(shop), [period])[0].pk, today=period.start, **FAST)
    version = run.versions.get()
    assert api.login(shop["manager"]).post(url(version, "/publish")).status_code == 200
    return version


@pytest.mark.parametrize("change", ["left", "moved to another position"])
def test_the_month_goes_on_after_someone_leaves(api, shop, running, change):
    """The shifts a person worked before leaving are facts: they stay with them (the hours!) and stop neither
    publishing a correction nor arranging the days that are left."""
    today = timezone.localdate()
    worked = shift_of(running, today - timedelta(days=2))
    person = worked.employee
    if change == "left":
        assert api.client.delete(f"/api/employees/{person.pk}").status_code == 200
    else:
        cashier = Position.objects.create(location=shop["location"], name="Kasjer")
        moved = api.patch(f"/api/employees/{person.pk}", {"position_ids": [str(cashier.pk)]})
        assert moved.status_code == 200
    draft = ScheduleVersion.objects.get(pk=api.post(url(running, "/draft")).json()["id"])
    # Today's shift is a fact too once it has started, so whether it is still ahead depends on the time of the run.
    now = timezone.now()

    def ahead(version):
        rows = Assignment.objects.filter(shift__version=version, employee=person).select_related("shift")
        return [row for row in rows if row.shift.start_at > now]

    empty = [{"shift_id": str(row.shift_id), "employee_id": None} for row in ahead(draft)]

    if empty:
        refused = api.post(url(draft, "/publish"))
        assert refused.status_code == 409 and f"{today - timedelta(days=2):%d.%m}" not in refused.json()["detail"]
        assert api.patch(url(draft, "/assignments"), {"changes": empty}).status_code == 200
    body = api.get(url(draft)).json()
    assert body["hard_problems"] == [] and all(s["problems"] == [] for s in body["shifts"])
    assert api.post(url(draft, "/publish")).status_code == 200

    again = run_generation(request_generation(_ctx(shop), [draft.period])[0].pk, **FAST)

    assert again.status == "succeeded", again.error
    for version in (draft, again.versions.get()):
        assert shift_of(version, worked.shift.date, person).shift.slot_key == worked.shift.slot_key
        assert ahead(version) == []


@pytest.mark.parametrize("change", ["left", "deleted the account", "moved to another position"])
def test_a_pin_of_someone_who_left_does_not_stop_arranging(api, shop, running, change):
    """Nobody can keep such a pin: the place goes to someone else, and the new draft says so."""
    today = timezone.localdate()
    draft = ScheduleVersion.objects.get(pk=api.post(url(running, "/draft")).json()["id"])
    ahead = shift_of(draft, today + timedelta(days=2))
    assert api.post(url(draft, f"/shifts/{ahead.shift_id}/pin"), {"pinned": True}).status_code == 200
    person = ahead.employee
    if change == "left":
        assert api.client.delete(f"/api/employees/{person.pk}").status_code == 200
        ahead.refresh_from_db()
        assert ahead.employee is None and not ahead.pinned  # "Usuń z lokalu" has emptied the place already
    elif change == "deleted the account":
        assert not removal.remove_employee(person)  # as `accounts.deletion` does: their shifts stay
    else:
        cashier = Position.objects.create(location=shop["location"], name="Kasjer")
        assert api.patch(f"/api/employees/{person.pk}", {"position_ids": [str(cashier.pk)]}).status_code == 200

    again = run_generation(request_generation(_ctx(shop), [draft.period])[0].pk, **FAST)

    assert again.status == "succeeded", again.error
    version = again.versions.get()
    assert not Assignment.objects.filter(shift__version=version, shift__date__gt=today, employee=person).exists()
    notes = version.scores["notes"]
    told = any(f"{ahead.shift.date:%d.%m}" in note and "przypięcie znika" in note for note in notes)
    assert told == (change != "left"), notes
    assert api.post(url(version, "/publish")).status_code == 200
