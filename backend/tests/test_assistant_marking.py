# ruff: noqa: F811  (the `bakery` fixture is imported from test_worktime)
"""An employee's "zaznacz, że w piątki mogę tylko rano": the assistant prepares the days, the person saves them in
their calendar with a button (docs/plan.md 80)."""

from datetime import time, timedelta

import pytest
from django.utils import timezone

from apps.assistant import calendars, llm, marking, readings
from apps.availability.models import AvailabilityDay
from apps.leave.models import LeaveRequest
from apps.scheduling.models import SchedulePeriod
from tests.test_assistant import reading, shop  # noqa: F401  (fixture)
from tests.test_assistant import with_key as with_key
from tests.test_assistant_hours import write

pytestmark = pytest.mark.django_db


@pytest.fixture
def b(shop):
    """Anna writes about the next month, for which availability is collected."""
    return {**shop, "today": timezone.localdate(), "ola": shop["employee"], "start": shop["period"].start}


def mark(*days, state="neutral", weekdays=(), hours=(), one_shift=False) -> llm.CalendarMark:
    windows = [llm.DayHours(from_time=a, to_time=z) for a, z in hours]
    dates = [str(day) for day in days]
    return llm.CalendarMark(state=state, dates=dates, weekdays=list(weekdays), hours=windows, one_shift=one_shift)


def reply(*marks, answer="", **fields) -> llm.EmployeeReply:
    values = {"preferences": [], "leave_to_manager": False, "replaces_request": None, "hours_changes": []}
    return llm.EmployeeReply(topic="app", answer=answer, calendar_changes=list(marks), **{**values, **fields})


def send(api, b, monkeypatch, answer, text="Zaznacz to w kalendarzu."):
    row, _ = write(api, {**b, "today": b["start"]}, monkeypatch, answer, text=text)  # in the chat of that month
    return row


def read_again(api, b, row) -> dict:
    month = b["start"]
    listed = api.get(f"/api/me/requests?company_id={b['company'].pk}&month={month}").json()
    return next(r for r in listed if r["id"] == row["id"])


def save(api, b, card):
    payload = {"company_id": str(b["company"].pk), "days": card["days"]}
    return api.client.put("/api/me/calendar", payload, content_type="application/json")


def saved(b) -> dict:
    return {day.date: (day.state, day.from_time, day.to_time) for day in AvailabilityDay.objects.all()}


def test_days_are_saved_only_with_the_button(api, b, with_key, monkeypatch):
    first = b["start"] + timedelta(days=3)
    days = [first + timedelta(days=n) for n in range(7)]
    said = "Jasne. Zaznaczyłem te dni jako „Nie mogę”."
    row = send(api, b, monkeypatch, reply(mark(f"{first}..{days[-1]}", state="cannot"), answer=said))

    assert not AvailabilityDay.objects.exists()
    assert row["status"] == "answered" and row["reply"] == f"Jasne. {marking.READY}"
    card = row["calendar_marks"]
    assert [day["date"] for day in card["days"]] == [str(day) for day in days] and card["status"] is None
    assert card["lines"] == [f"{calendars.days_words(days)}: „nie mogę”"]

    assert save(api, b, card).status_code == 204
    assert saved(b) == {day: ("cannot", None, None) for day in days}
    after = read_again(api, b, row)["calendar_marks"]
    assert after["status"] == "done" and after["days"] == [] and after["lines"] == card["lines"]


def test_hours_glad_days_and_taking_a_mark_back(api, b, with_key, monkeypatch):
    early, glad, back = (b["start"] + timedelta(days=n) for n in (1, 2, 3))
    AvailabilityDay.objects.create(employee=b["employee"], date=back, state="cannot")
    row = send(
        api,
        b,
        monkeypatch,
        reply(mark(early, hours=[("06:00", "14:00")]), mark(glad, state="prefer"), mark(back)),
        text="Chętnie 3, a 2 mogę tylko od 6 do 14. Czwartego jednak mogę.",
    )
    card = row["calendar_marks"]
    assert card["lines"] == [
        f"{calendars.days_words([early])}: „mogę” tylko 6:00–14:00",
        f"{calendars.days_words([glad])}: „chętnie”",
        f"{calendars.days_words([back])}: „mogę”",
    ]
    assert save(api, b, card).status_code == 204
    assert saved(b)[early] == ("neutral", time(6), time(14)) and saved(b)[back][0] == "neutral"


def test_hours_somebody_cannot_work_leave_the_rest_of_the_day(api, b, with_key, monkeypatch):
    """ "Nie mogę" is always a whole day (docs/plan.md 12): hours of it become "mogę" outside them."""
    day = b["start"] + timedelta(days=1)
    card = send(api, b, monkeypatch, reply(mark(day, state="cannot", hours=[("09:00", "11:00")])))["calendar_marks"]
    assert card["lines"] == [
        f"{calendars.days_words([day])}: „mogę” tylko {readings.can_words([('00:00', '09:00'), ('11:00', '00:00')])}"
    ]
    assert save(api, b, card).status_code == 204


def test_weekdays_of_the_month_of_the_chat(api, b, with_key, monkeypatch):
    """ "Zaznacz, że w piątki nie mogę" names no dates: the month the person writes about, and the card says which."""
    row = send(api, b, monkeypatch, reply(mark(state="cannot", weekdays=[5])), text="Zaznacz, że w piątki nie mogę.")
    days = [day["date"] for day in row["calendar_marks"]["days"]]
    assert days and all(timezone.datetime.fromisoformat(day).weekday() == 4 for day in days)
    assert {day[:7] for day in days} == {str(b["start"])[:7]}


def test_days_that_cannot_be_changed_are_left_out_with_a_reason(api, b, with_key, monkeypatch):
    past, locked, free = b["today"] - timedelta(days=1), b["start"], b["period"].end + timedelta(days=1)
    SchedulePeriod.objects.filter(pk=b["period"].pk).update(status="draft")
    row = send(api, b, monkeypatch, reply(mark(past, locked, free, state="cannot")))
    assert [day["date"] for day in row["calendar_marks"]["days"]] == [str(free)]
    assert marking.PAST.format(days=calendars.days_words([past])) in row["reply"]
    assert marking.LOCKED.format(days=calendars.days_words([locked])) in row["reply"]
    none = send(api, b, monkeypatch, reply(mark(locked, state="cannot"), answer="Zaznaczyłem."))
    assert none["calendar_marks"] is None and none["reply"] == marking.LOCKED.format(
        days=calendars.days_words([locked])
    )


def test_what_is_already_marked_so(api, b, with_key, monkeypatch):
    day = b["start"]
    AvailabilityDay.objects.create(employee=b["employee"], date=day, state="cannot")
    row = send(api, b, monkeypatch, reply(mark(day, state="cannot")))
    assert row["calendar_marks"] is None
    assert row["reply"] == marking.ALREADY.format(days=f"{calendars.days_words([day])}: „nie mogę”")


def test_no_days_at_all(api, b, with_key, monkeypatch):
    row = send(api, b, monkeypatch, reply(mark(state="cannot")), text="Zaznacz, że nie mogę.")
    assert row["calendar_marks"] is None and row["reply"] == marking.WHICH_DAYS


def test_a_wish_with_its_own_button_has_no_second_one(api, b, with_key, monkeypatch):
    """ "Nie mogę 5 i 6" is saved as a request whose button marks the same days."""
    day = b["start"] + timedelta(days=4)
    wish = reading(type="wolne_dni", cannot=True, dates=[str(day)], weekdays=[]).preferences
    row = send(api, b, monkeypatch, reply(mark(day, state="cannot"), preferences=wish), text="Nie mogę piątego.")
    assert row["calendar_marks"] is None and row["status"] == "interpreted"


def test_arranged_or_old_meanwhile(api, b, with_key, monkeypatch):
    day = b["start"] + timedelta(days=1)
    row = send(api, b, monkeypatch, reply(mark(day, state="cannot")))
    later = timezone.now() + marking.MAX_AGE
    with monkeypatch.context() as patch:
        patch.setattr(timezone, "now", lambda: later)
        assert read_again(api, b, row)["calendar_marks"]["status"] == "expired"
    SchedulePeriod.objects.filter(pk=b["period"].pk).update(status="draft")
    card = read_again(api, b, row)["calendar_marks"]
    assert card["status"] == "closed" and card["days"] == []


def test_more_days_than_one_save_takes(api, b, with_key, monkeypatch):
    first, last = b["start"], b["start"] + timedelta(days=marking.MAX_DAYS + 5)
    row = send(api, b, monkeypatch, reply(mark(f"{first}..{last}", state="cannot")))
    assert len(row["calendar_marks"]["days"]) == marking.MAX_DAYS and marking.TOO_MANY in row["reply"]
    assert save(api, b, row["calendar_marks"]).status_code == 204


def leave_on(b, day) -> LeaveRequest:
    AvailabilityDay.objects.create(employee=b["ola"], date=day, state="cannot")
    leave = LeaveRequest(company=b["company"], employee=b["ola"])
    leave.set_dates([day])
    leave.save()
    return leave


def test_days_of_a_leave_are_left_out_so_the_others_can_be_saved(api, b, with_key, monkeypatch):
    first = b["start"] + timedelta(days=3)
    leave = leave_on(b, first)
    row = send(api, b, monkeypatch, reply(mark(f"{first}..{first + timedelta(days=2)}", state="prefer")))
    card = row["calendar_marks"]
    assert [day["date"] for day in card["days"]] == [str(first + timedelta(days=n)) for n in (1, 2)]
    assert "masz urlop" in row["reply"] and "Wycofaj urlop" in row["reply"]
    # Asked for after the card was made.
    leave.set_dates([first, first + timedelta(days=1)])
    leave.save()
    AvailabilityDay.objects.create(employee=b["ola"], date=first + timedelta(days=1), state="cannot")
    card = read_again(api, b, row)["calendar_marks"]
    assert [day["date"] for day in card["days"]] == [str(first + timedelta(days=2))]
    assert save(api, b, card).status_code == 204


def test_only_days_of_a_leave_bring_no_card(api, b, with_key, monkeypatch):
    first = b["start"] + timedelta(days=3)
    leave_on(b, first)
    row = send(api, b, monkeypatch, reply(mark(first, state="prefer")))
    assert row["calendar_marks"] is None and "masz urlop" in row["reply"]
