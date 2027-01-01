# ruff: noqa: F811  (the `shop` and `draft` fixtures are imported)
"""Hours the manager writes by hand: a shift outside the location's settings, and other hours of one place."""

from datetime import time, timedelta
from functools import partial
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone

from apps.availability.models import AvailabilityDay
from apps.marketplace.models import ShiftOffer
from apps.notifications.models import Notification
from apps.notifications.services import notification_text
from apps.rules.models import RuleSetting
from apps.scheduling.generation import request_generation, run_generation
from apps.scheduling.models import Assignment, AssignmentEvent, ScheduleVersion, Shift
from apps.staffing.models import LocationClosure, Position, ShiftType, StaffingException
from apps.worktime.models import HoursChange
from tests.test_generation import FAST, MON, _ctx, shop  # noqa: F401  (fixture)
from tests.test_schedule_editing import draft, free_person, seat, shift_of, url  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

TZ = ZoneInfo("Europe/Warsaw")


def shift_in(shop, day=MON, start="15:00", end="19:30", employee=None, **more):
    person = str(employee.pk) if employee else None
    hours = {"date": str(day), "start_time": start, "end_time": end}
    return {**hours, "position_id": str(shop["position"].id), "employee_id": person, **more}


def hours(start, end, **more):
    return {"start_time": start, "end_time": end, **more}


def put(api, path, data):
    return api.client.put(path, data, content_type="application/json")


def times(shift):
    shift.refresh_from_db()
    return tuple(f"{moment.astimezone(TZ):%H:%M}" for moment in (shift.start_at, shift.end_at))


def arrange(shop, **options):
    run = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **options, **FAST)
    assert run.status == "succeeded", run.error
    return run.versions.get()


# --------------------------------------------------------------------------- a shift outside the settings


def test_a_shift_in_any_hours_needs_no_settings_and_stays_when_arranging_again(api, shop, draft):
    api.login(shop["manager"])
    person = free_person(shop, draft, MON)
    # Nobody could be put there by the generator: the location's own shifts are untouched.
    body = shift_in(shop, employee=person)
    assert api.post(url(draft, "/shifts/check"), body).json()["ok"] is True
    assert Shift.objects.filter(version=draft).count() == 12  # checking saves nothing

    added = api.post(url(draft, "/shifts"), body)

    assert added.status_code == 201, added.json()
    row = added.json()
    assert (row["start_time"], row["end_time"], row["hours"]) == ("15:00", "19:30", 4.5)
    assert row["own_hours"] is True and row["shift_type_id"] is None and row["pinned"] is True and row["manual"] is True
    assert row["employee_id"] == str(person.pk)
    assert ShiftType.objects.count() == 1 and not StaffingException.objects.exists()
    assert api.get(url(draft)).json()["scores"]["slots"] == 13

    again = Shift.objects.get(version=arrange(shop), slot_key=Shift.objects.get(pk=row["id"]).slot_key)
    assert times(again) == ("15:00", "19:30") and again.own_hours
    assert again.assignment.employee_id == person.pk and again.assignment.pinned


def test_an_empty_shift_in_any_hours_is_filled_when_arranging_again(api, shop, draft):
    api.login(shop["manager"])
    assert api.post(url(draft, "/shifts"), shift_in(shop, start="22:00", end="02:00")).status_code == 201
    waiting = api.get(url(draft)).json()
    assert waiting["scores"]["holes"] == 1
    assert waiting["period"]["manual_changes"] == 0  # nothing to lose: the shift stays

    version = arrange(shop)
    night = Shift.objects.get(version=version, own_hours=True)
    assert night.end_at - night.start_at == timedelta(hours=4)  # past midnight
    assert night.assignment.employee_id is not None and night.assignment.pinned is False


def test_several_shifts_of_one_position_and_day(api, shop, draft):
    api.login(shop["manager"])
    person = free_person(shop, draft, MON)
    for start, end in (("15:00", "17:00"), ("18:00", "20:00"), ("15:00", "17:00")):
        employee = person if (start, end) != ("15:00", "17:00") else None
        assert api.post(url(draft, "/shifts"), shift_in(shop, MON, start, end, employee)).status_code == 201
    own = Shift.objects.filter(version=draft, own_hours=True)
    assert own.count() == 3
    assert api.client.delete(url(draft, f"/shifts/{own.first().pk}")).status_code == 204
    assert own.count() == 2 and not StaffingException.objects.exists()


def test_a_shift_outside_the_settings_asks_before_it_breaks_something(api, shop, draft):
    api.login(shop["manager"])
    person = free_person(shop, draft, MON)
    AvailabilityDay.objects.create(employee=person, date=MON, state="cannot")
    body = shift_in(shop, employee=person)

    check = api.post(url(draft, "/shifts/check"), body).json()
    assert check["ok"] is False and check["can_force"] is True and "nie mogę" in check["problems"][0]
    refused = api.post(url(draft, "/shifts"), body)
    assert refused.status_code == 409 and "nie mogę" in refused.json()["detail"]
    assert not Shift.objects.filter(version=draft, own_hours=True).exists()

    forced = api.post(url(draft, "/shifts"), {**body, "force": True})
    assert forced.status_code == 201 and forced.json()["forced"] is True
    assert api.get(url(draft)).json()["hard_problems"] == []


def test_a_shift_at_the_time_of_another_one_moves_the_person_after_a_question(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    body = shift_in(shop, start="09:00", end="13:00", employee=taken.employee)

    check = api.post(url(draft, "/shifts/check"), body).json()
    assert [c["shift_id"] for c in check["clashes"]] == [str(taken.shift_id)] and check["ok_if_removed"] is True
    assert api.post(url(draft, "/shifts"), {**body, "force": True}).status_code == 409  # never two at once
    assert api.post(url(draft, "/shifts"), {**body, "remove_clashes": True}).status_code == 201

    taken.refresh_from_db()
    assert taken.employee_id is None


def test_a_person_without_the_position_cannot_be_put_there(api, shop, draft):
    api.login(shop["manager"])
    baker = Position.objects.create(location=shop["location"], name="Piekarz")
    body = {**shift_in(shop, employee=free_person(shop, draft, MON)), "position_id": str(baker.id)}
    check = api.post(url(draft, "/shifts/check"), body).json()
    assert check["ok"] is False and check["can_force"] is False
    assert api.post(url(draft, "/shifts"), {**body, "force": True}).status_code == 409


def test_wrong_hours_and_days_get_a_sentence(api, shop, draft):
    api.login(shop["manager"])
    LocationClosure.objects.create(location=shop["location"], date=MON + timedelta(days=5))
    for body, status, word in (
        (shift_in(shop, start="08:00", end="08:00"), 400, "takie same"),
        (shift_in(shop, MON + timedelta(days=30)), 400, "poza okresem"),
        (shift_in(shop, MON + timedelta(days=5)), 409, "zamknięty"),
    ):
        for rest in ("/shifts/check", "/shifts"):
            answer = api.post(url(draft, rest), body)
            assert (answer.status_code, word in answer.json()["detail"]) == (status, True)
    api.post(url(draft, "/publish"))
    assert api.post(url(draft, "/shifts"), shift_in(shop)).status_code == 409  # "Popraw grafik" first


def test_nothing_is_written_by_hand_while_the_schedule_is_being_arranged(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    request_generation(_ctx(shop), [shop["period"]])
    assert api.post(url(draft, "/shifts"), shift_in(shop)).status_code == 409
    assert put(api, url(draft, f"/shifts/{taken.shift_id}/hours"), hours("07:00", "12:00")).status_code == 409


def test_a_shift_removed_while_arranging_does_not_come_back(api, shop, draft, monkeypatch):
    from engine import solver

    api.login(shop["manager"])
    added = api.post(url(draft, "/shifts"), shift_in(shop)).json()
    solve = solver.solve

    def meanwhile(*args, **kwargs):
        assert api.client.delete(url(draft, f"/shifts/{added['id']}")).status_code == 204
        return solve(*args, **kwargs)

    monkeypatch.setattr(solver, "solve", meanwhile)
    run = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST)
    assert run.status == "failed" and not run.versions.exists()


def test_days_that_have_passed_get_shifts_too_and_keep_them(api, shop, draft, monkeypatch):
    """Somebody helped for a few hours on Monday: the manager adds the shift later, so the hours count. A shift added by
    mistake and published can be taken away again, and arranging does not bring it back."""
    api.login(shop["manager"])
    api.post(url(draft, "/publish"))
    today = MON + timedelta(days=2)
    monkeypatch.setattr(timezone, "localdate", lambda *args, **kwargs: today)
    correction = ScheduleVersion.objects.get(pk=api.post(url(draft, "/draft")).json()["id"])
    person = free_person(shop, correction, MON)
    added = api.post(url(correction, "/shifts"), shift_in(shop, employee=person))
    assert added.status_code == 201, added.json()
    assert api.get(url(correction)).json()["changed_people"] == [person.membership.user.full_name]
    key = Shift.objects.get(pk=added.json()["id"]).slot_key

    version = arrange(shop, today=today)
    kept = Assignment.objects.get(shift__version=version, shift__slot_key=key)
    assert kept.employee_id == person.pk and times(kept.shift) == ("15:00", "19:30")
    assert api.post(url(version, "/publish")).status_code == 200
    assert AssignmentEvent.objects.filter(slot_key=key, to_employee=person).count() == 1

    version = ScheduleVersion.objects.get(pk=api.post(url(version, "/draft")).json()["id"])
    mistake = Shift.objects.get(version=version, slot_key=key)
    assert api.client.delete(url(version, f"/shifts/{mistake.pk}")).status_code == 204
    assert not Shift.objects.filter(version=arrange(shop, today=today), slot_key=key).exists()


def test_a_shift_of_a_removed_position_or_on_a_closed_day_is_not_arranged_again(api, shop, draft):
    api.login(shop["manager"])
    friday, baker = MON + timedelta(days=4), Position.objects.create(location=shop["location"], name="Piekarz")
    api.post(url(draft, "/shifts"), shift_in(shop, friday))
    api.post(url(draft, "/shifts"), {**shift_in(shop), "position_id": str(baker.id)})
    api.post(url(draft, "/shifts"), shift_in(shop, start="17:00"))
    LocationClosure.objects.create(location=shop["location"], date=friday)
    Position.objects.filter(pk=baker.pk).update(removed_at=timezone.now())

    kept = Shift.objects.filter(version=arrange(shop), own_hours=True)
    assert [(s.date, times(s)) for s in kept] == [(MON, ("17:00", "19:30"))]


def test_a_beginner_on_a_shift_of_their_own_breaks_no_rule_about_the_team(api, shop, draft):
    """Rules about kinds of shift ("Początkujący z doświadczonymi", "Ta sama pora przez cały tydzień") leave a shift
    outside the settings alone, also when they have no exceptions: the generator must still find a schedule."""
    api.login(shop["manager"])
    for place, code in enumerate(("experience_mix", "same_shift_type_in_week"), start=1):
        RuleSetting.objects.create(location=shop["location"], rule_code=code, position=place, is_hard=True)
    person = free_person(shop, draft, MON)
    person.experience = 1
    person.save(update_fields=["experience"])
    before = api.get(url(draft)).json()["accepted_problems"]
    added = api.post(url(draft, "/shifts"), shift_in(shop, employee=person))
    assert added.status_code == 201, added.json()
    assert api.get(url(draft)).json()["accepted_problems"] == before
    assert Shift.objects.filter(version=arrange(shop), own_hours=True, assignment__employee=person).exists()


# --------------------------------------------------------------------------- other hours of one place


def test_other_hours_of_one_place_change_nothing_else_and_stay(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    colleague = Assignment.objects.filter(shift__version=draft, shift__date=MON).exclude(pk=taken.pk).get()
    address = url(draft, f"/shifts/{taken.shift_id}/hours")
    assert api.post(f"{address}/check", hours("07:00", "12:30")).json()["ok"] is True
    assert times(taken.shift) == ("06:00", "14:00")  # checking saves nothing

    saved = put(api, address, hours("07:00", "12:30"))

    assert saved.status_code == 200, saved.json()
    row = saved.json()
    assert (row["start_time"], row["end_time"], row["hours"], row["own_hours"]) == ("07:00", "12:30", 5.5, True)
    assert row["employee_id"] == str(taken.employee_id) and row["pinned"] is True and row["shift_type_id"]
    assert times(colleague.shift) == ("06:00", "14:00")
    assert shop["shift_type"].start_time == time(6) and not StaffingException.objects.exists()

    # One more place that day has the usual hours, not these.
    extra = api.post(url(draft, "/seats"), seat(shop, MON)).json()
    assert (extra["start_time"], extra["end_time"], extra["own_hours"]) == ("06:00", "14:00", False)
    api.client.delete(url(draft, f"/shifts/{extra['id']}"))

    version = arrange(shop)
    again = Assignment.objects.get(shift__version=version, shift__slot_key=taken.shift.slot_key)
    assert times(again.shift) == ("07:00", "12:30") and again.employee_id == taken.employee_id
    assert Shift.objects.filter(version=version, own_hours=True).count() == 1


def test_the_usual_hours_end_the_difference(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    address = url(draft, f"/shifts/{taken.shift_id}/hours")
    put(api, address, hours("07:00", "12:30"))
    back = put(api, address, hours("06:00", "14:00")).json()
    assert (back["own_hours"], back["hours"], back["employee_id"]) == (False, 8, str(taken.employee_id))


def test_hours_go_with_their_person_when_another_place_is_removed(api, shop, draft):
    api.login(shop["manager"])
    first, last = Assignment.objects.filter(shift__version=draft, shift__date=MON).order_by("shift__slot_key")
    put(api, url(draft, f"/shifts/{last.shift_id}/hours"), hours("08:00", "16:00"))
    assert api.client.delete(url(draft, f"/shifts/{first.shift_id}")).status_code == 204
    only = Assignment.objects.get(shift__version=draft, shift__date=MON)
    assert only.employee_id == last.employee_id and times(only.shift) == ("08:00", "16:00") and only.shift.own_hours


def test_hours_that_do_not_fit_the_person_need_the_managers_word(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    AvailabilityDay.objects.create(
        employee=taken.employee, date=MON, state="neutral", from_time=time(6), to_time=time(15)
    )
    address = url(draft, f"/shifts/{taken.shift_id}/hours")

    check = api.post(f"{address}/check", hours("06:00", "17:00")).json()
    assert check["ok"] is False and check["can_force"] is True
    assert put(api, address, hours("06:00", "17:00")).status_code == 409
    assert times(taken.shift) == ("06:00", "14:00")
    taken.refresh_from_db()
    assert taken.employee_id is not None  # nothing of the refused change is left

    assert put(api, address, hours("06:00", "17:00", force=True)).json()["forced"] is True
    # Hours the person can work again need no override any more.
    assert put(api, address, hours("06:00", "15:00")).json()["forced"] is False


def test_longer_hours_that_run_into_another_shift_of_the_person_ask_first(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    evening = api.post(url(draft, "/shifts"), shift_in(shop, employee=taken.employee, force=True)).json()
    address = url(draft, f"/shifts/{taken.shift_id}/hours")

    check = api.post(f"{address}/check", hours("06:00", "16:00", force=True)).json()
    assert [c["shift_id"] for c in check["clashes"]] == [evening["id"]]
    assert put(api, address, hours("06:00", "16:00", force=True)).status_code == 409
    moved = put(api, address, hours("06:00", "16:00", force=True, remove_clashes=True))
    assert moved.status_code == 200, moved.json()
    assert Assignment.objects.get(shift=evening["id"]).employee_id is None


def test_a_long_day_is_asked_about_also_when_the_rule_is_an_ordinary_one(api, shop, draft):
    """Only a question of the screen: the rule is no ban, so the shift gets no mark of an exception."""
    RuleSetting.objects.create(
        location=shop["location"], rule_code="max_hours_per_day", position=1, params={"max_hours": 8}
    )
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    address = url(draft, f"/shifts/{taken.shift_id}/hours")

    check = api.post(f"{address}/check", hours("06:00", "21:30")).json()
    assert check["ok"] is False and check["can_force"] is True
    assert len(check["problems"]) == 1 and "najwyżej 8 h w ciągu dnia" in check["problems"][0]
    assert check["problems"][0] not in check["warnings"]  # said once
    saved = put(api, address, hours("06:00", "21:30", force=True)).json()
    assert (saved["end_time"], saved["forced"]) == ("21:30", False)
    assert api.post(f"{address}/check", hours("06:00", "20:00")).json()["ok"] is True  # shorter than it was

    another = {**shift_in(shop, start="05:00", end="14:30", employee=free_person(shop, draft, MON))}
    new = api.post(url(draft, "/shifts/check"), another).json()
    assert new["ok"] is False and new["can_force"] is True and len(new["problems"]) == 1
    # Putting a person on a shift of the usual hours asks nothing: the question is about hours written by hand.
    evening = api.post(url(draft, "/shifts"), {**another, "employee_id": None}).json()
    change = {"changes": [{"shift_id": evening["id"], "employee_id": another["employee_id"]}]}
    assert api.post(url(draft, "/check"), change).json()["ok"] is True


def test_the_question_about_a_long_day_comes_with_the_one_about_another_shift(api, shop, draft):
    RuleSetting.objects.create(
        location=shop["location"], rule_code="max_hours_per_day", position=1, params={"max_hours": 8}
    )
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    api.post(url(draft, "/shifts"), shift_in(shop, employee=taken.employee, force=True))
    address = url(draft, f"/shifts/{taken.shift_id}/hours")

    check = api.post(f"{address}/check", hours("06:00", "16:00")).json()
    assert len(check["clashes"]) == 1 and check["can_force_if_removed"] is True
    assert ["10 h" in text for text in check["problems_if_removed"]] == [True]  # without the shift that goes away
    moved = put(api, address, hours("06:00", "16:00", force=True, remove_clashes=True))
    assert moved.status_code == 200 and moved.json()["forced"] is False


def test_an_empty_place_takes_other_hours_too(api, shop, draft):
    api.login(shop["manager"])
    empty = api.post(url(draft, "/seats"), seat(shop, MON)).json()
    changed = put(api, url(draft, f"/shifts/{empty['id']}/hours"), hours("10:00", "12:00")).json()
    assert (changed["start_time"], changed["employee_id"], changed["pinned"]) == ("10:00", None, False)


def test_published_hours_are_corrected_through_a_draft(api, shop, draft):
    """Whoever wanted a given-away shift agreed to its old hours, and approved overtime was about the old plan: both end
    when the schedule gets other hours. The screen says whose shifts change."""
    api.login(shop["manager"])
    api.post(url(draft, "/publish"))
    tuesday = MON + timedelta(days=1)
    given, longer = shift_of(draft, MON), shift_of(draft, tuesday)
    offer = ShiftOffer.objects.create(assignment=given, offered_by=given.employee)
    change = HoursChange.objects.create(
        location=shop["location"],
        period=shop["period"],
        slot_key=longer.shift.slot_key,
        employee=longer.employee,
        date=tuesday,
        planned_start_at=longer.shift.start_at,
        planned_end_at=longer.shift.end_at,
        start_at=longer.shift.start_at,
        end_at=longer.shift.end_at + timedelta(hours=1),
        status="approved",
    )
    correction = ScheduleVersion.objects.get(pk=api.post(url(draft, "/draft")).json()["id"])
    assert api.get(url(correction)).json()["changed_people"] == []
    for row in (given, longer):
        copy = Shift.objects.get(version=correction, slot_key=row.shift.slot_key)
        saved = put(api, url(correction, f"/shifts/{copy.pk}/hours"), hours("08:00", "13:00"))
        assert saved.status_code == 200, saved.json()
    names = {row.employee.membership.user.full_name for row in (given, longer)}
    assert set(api.get(url(correction)).json()["changed_people"]) == names

    assert api.post(url(correction, "/publish")).status_code == 200

    offer.refresh_from_db()
    change.refresh_from_db()
    assert (offer.status, change.status) == ("expired", "expired")
    told = Notification.objects.get(kind="hours_lost", user=longer.employee.membership.user)
    assert "Kierownik zmienił w grafiku godziny tej zmiany" in notification_text(told.kind, told.payload)


def test_an_older_draft_comes_back_with_its_hours(api, shop, draft):
    api.login(shop["manager"])
    taken = shift_of(draft, MON)
    put(api, url(draft, f"/shifts/{taken.shift_id}/hours"), hours("07:00", "12:30"))
    api.post(url(draft, "/shifts"), shift_in(shop))
    arrange(shop)
    copy = ScheduleVersion.objects.get(pk=api.post(url(draft, "/restore")).json()["id"])
    assert sorted(times(s) for s in Shift.objects.filter(version=copy, own_hours=True)) == [
        ("07:00", "12:30"),
        ("15:00", "19:30"),
    ]


# --------------------------------------------------------------------------- who may do it


def test_only_the_locations_manager_of_this_company_writes_hours(api, shop, draft, make_company, subscribe):
    other = make_company("Kawiarnia")
    subscribe(other["company"])
    taken = shift_of(draft, MON)
    addresses = [
        (api.post, "/shifts/check", shift_in(shop)),
        (api.post, "/shifts", shift_in(shop)),
        (api.post, f"/shifts/{taken.shift_id}/hours/check", hours("07:00", "12:00")),
        (partial(put, api), f"/shifts/{taken.shift_id}/hours", hours("07:00", "12:00")),
    ]
    api.login(shop["employee"].membership.user)
    assert {how(url(draft, rest), body).status_code for how, rest, body in addresses} == {403}
    api.login(other["manager"])
    assert {how(url(draft, rest), body).status_code for how, rest, body in addresses} == {404}

    api.login(shop["manager"])
    foreign = {**shift_in(shop), "position_id": str(other["position"].id)}
    assert api.post(url(draft, "/shifts"), foreign).status_code == 404
    stranger = {**shift_in(shop), "employee_id": str(other["employee"].pk)}
    assert api.post(url(draft, "/shifts"), stranger).status_code == 404
    subscribe(shop["company"], days=-1)
    assert api.post(url(draft, "/shifts"), shift_in(shop)).status_code == 402
    assert put(api, url(draft, f"/shifts/{taken.shift_id}/hours"), hours("07:00", "12:00")).status_code == 402
