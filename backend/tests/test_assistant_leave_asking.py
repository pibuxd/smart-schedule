"""An employee's "chcę urlop od 10 do 14 lutego": the assistant reads the days, the person asks for the leave with a
button that uses the endpoints of "Kiedy mogę" (docs/plan.md 103). No saved leave reaches the model."""

import json
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from apps.assistant import calendars, leave_asking, llm
from apps.assistant.context import without_leave
from apps.assistant.tools import employee_toolbox
from apps.availability.models import AvailabilityDay, TextRequest
from apps.leave.models import LeaveRequest
from apps.notifications.models import Notification
from apps.scheduling.models import SchedulePeriod
from apps.tenancy.models import Membership, Role
from tests.test_assistant import reading, shop  # noqa: F401  (fixture)
from tests.test_assistant import with_key as with_key
from tests.test_assistant_hours import write

pytestmark = pytest.mark.django_db


@pytest.fixture
def b(shop):  # noqa: F811
    """Anna works in a location that collects availability for the next month; nobody asked about the one after."""
    today = timezone.localdate()
    free = shop["period"].end + timedelta(days=10)  # a day no location has asked about yet
    return {**shop, "today": today, "ola": shop["employee"], "free": free, "asked": shop["period"].start}


def reply(*days, answer="", **fields) -> llm.EmployeeReply:
    values = {"preferences": [], "leave_to_manager": False, "replaces_request": None, "hours_changes": []}
    return llm.EmployeeReply(topic="app", answer=answer, leave_days=[str(day) for day in days], **{**values, **fields})


def send(api, b, monkeypatch, answer, text="Chcę urlop."):
    row, _ = write(api, b, monkeypatch, answer, text=text)
    return row


def read_again(api, b, row, client=None) -> dict:
    month = b["today"].replace(day=1)
    listed = (client or api).get(f"/api/me/requests?company_id={b['company'].pk}&month={month}").json()
    return next(r for r in listed if r["id"] == row["id"])


def press(api, b, card):
    """What "Poproś o urlop" does: the calendar's own save, then the leave's own request."""
    company = str(b["company"].pk)
    if card["mark"]:
        marked = api.client.put(
            "/api/me/calendar", {"company_id": company, "days": card["mark"]}, content_type="application/json"
        )
        assert marked.status_code == 204, marked.content
    return api.post("/api/me/leaves", {"company_id": company, "days": card["days"]})


def span(first, count):
    return [first + timedelta(days=n) for n in range(count)]


def words(days) -> str:
    return calendars.days_words(sorted(days))


def test_a_leave_is_asked_for_only_with_the_button(api, b, with_key, monkeypatch):
    days = span(b["free"], 5)
    said = "Jasne, zgłosiłem urlop kierownikowi. Miłego wypoczynku!"
    row = send(api, b, monkeypatch, reply(f"{days[0]}..{days[-1]}", answer=said))

    assert not LeaveRequest.objects.exists() and not AvailabilityDay.objects.exists()
    assert row["status"] == "answered" and row["reply"] == f"Miłego wypoczynku! {leave_asking.READY}"
    card = row["leave_ask"]
    assert card["days"] == [str(day) for day in days] and card["status"] is None and card["needs_approval"]
    assert [(day["date"], day["state"]) for day in card["mark"]] == [(str(day), "cannot") for day in days]
    # Nothing but the days is kept: no reason, no words of the message.
    assert TextRequest.objects.get(pk=row["id"]).cards == [{"kind": "leave", "days": [str(day) for day in days]}]

    assert press(api, b, card).status_code == 201
    leave = LeaveRequest.objects.get()
    assert leave.status == "pending" and leave.dates == days and leave.employee == b["employee"]
    assert set(AvailabilityDay.objects.values_list("date", "state")) == {(day, "cannot") for day in days}
    assert Notification.objects.filter(user=b["manager"], kind="leave_requested").count() == 1
    after = read_again(api, b, row)
    assert after["leave_ask"]["status"] == "done" and after["leave_ask"]["days"] == card["days"]
    assert after["reply"] == "Miłego wypoczynku!"  # nothing left to press


def test_days_that_are_nie_moge_already_need_no_marking(api, b, with_key, monkeypatch):
    days = span(b["free"], 3)
    AvailabilityDay.objects.create(employee=b["employee"], date=days[0], state="cannot")
    AvailabilityDay.objects.create(employee=b["employee"], date=days[1], state="prefer")
    card = send(api, b, monkeypatch, reply(*days))["leave_ask"]
    assert [day["date"] for day in card["mark"]] == [str(days[1]), str(days[2])]
    assert press(api, b, card).status_code == 201 and LeaveRequest.objects.get().dates == days


def test_only_the_ends_of_a_written_range(api, b, with_key, monkeypatch):
    """ "Od 10 do 14" of which the model kept the two ends is the five days the person wrote."""
    first = b["free"].replace(day=10)
    text = f"Chcę urlop od 10 do 14.{first:%m}."
    card = send(api, b, monkeypatch, reply(first, first + timedelta(days=4)), text=text)["leave_ask"]
    assert card["days"] == [str(day) for day in span(first, 5)]


def test_days_the_manager_already_asked_about_stay_with_the_manager(api, b, with_key, monkeypatch):
    """As in "Kiedy mogę": "czy to urlop?" is only about days nobody has asked about yet."""
    asked = span(b["asked"], 3)
    row = send(api, b, monkeypatch, reply(f"{asked[0]}..{asked[-1]}", answer="Przygotowałem prośbę o urlop."))
    assert row["leave_ask"] is None and row["status"] == "needs_manager"
    assert row["reply"] == f"{leave_asking.ASKED.format(days=words(asked))} {leave_asking.TO_MANAGER}"
    assert not Notification.objects.filter(kind="request_for_manager").exists()  # it waits in "Dyspozycje"


def test_days_asked_about_next_to_days_that_can_be_asked_for(api, b, with_key, monkeypatch):
    last = b["period"].end
    days = span(last - timedelta(days=1), 4)  # two days of the collected month, two after it
    row = send(api, b, monkeypatch, reply(f"{days[0]}..{days[-1]}"))
    assert row["leave_ask"]["days"] == [str(day) for day in days[2:]]
    assert row["status"] == "needs_manager"
    said = f"{leave_asking.ASKED.format(days=words(days[:2]))} {leave_asking.TO_MANAGER} {leave_asking.READY}"
    assert row["reply"] == said


def test_days_of_an_arranged_schedule_go_to_the_manager_with_a_notification(api, b, with_key, monkeypatch):
    SchedulePeriod.objects.filter(pk=b["period"].pk).update(status="draft")
    day = b["asked"] + timedelta(days=2)
    row = send(api, b, monkeypatch, reply(day))
    assert row["leave_ask"] is None and row["status"] == "needs_manager"
    assert row["reply"] == f"{leave_asking.LOCKED.format(days=words([day]))} {leave_asking.TO_MANAGER}"
    assert Notification.objects.filter(user=b["manager"], kind="request_for_manager").count() == 1


def test_days_that_passed_are_too_far_or_are_a_leave_already(api, b, with_key, monkeypatch):
    past, far = b["today"] - timedelta(days=1), b["today"] + timedelta(days=400)
    mine, free = b["free"], b["free"] + timedelta(days=1)
    AvailabilityDay.objects.create(employee=b["employee"], date=mine, state="cannot")
    LeaveRequest.objects.create(
        company=b["company"], employee=b["employee"], days=[str(mine)], first_day=mine, last_day=mine
    )
    row = send(api, b, monkeypatch, reply(past, far, mine, free))
    assert row["leave_ask"]["days"] == [str(free)] and row["status"] == "answered"
    for note, day in ((leave_asking.PAST, past), (leave_asking.ON_LEAVE, mine)):
        assert note.format(days=words([day])) in row["reply"]
    assert leave_asking.FAR.format(day=b["today"] + timedelta(days=366)) in row["reply"]

    # The sentence about the leave the person has never reaches the model: not as history, not through the tool.
    stored = TextRequest.objects.get(pk=row["id"]).reply
    assert f"{mine:%d.%m}" in stored and f"{mine:%d.%m}" not in without_leave(stored)
    text, error = employee_toolbox(b["worker"], b["company"].pk).run(
        "my_requests", {"month": str(b["today"].replace(day=1))}
    )
    [seen] = [item for item in json.loads(text) if item["text"] == "Chcę urlop."]
    assert not error and "leave_ask" not in seen and "masz już urlop" not in seen["reply"]
    assert f"{mine:%d.%m}" not in seen["reply"] and "Poproś o urlop" not in seen["reply"]


def test_nothing_but_days_that_cannot_be_asked_for(api, b, with_key, monkeypatch):
    past = b["today"] - timedelta(days=3)
    row = send(api, b, monkeypatch, reply(past, answer="Przygotowałem prośbę o urlop."))
    assert row["leave_ask"] is None and row["status"] == "answered"
    assert row["reply"] == leave_asking.PAST.format(days=words([past]))


def test_days_that_cannot_be_read_bring_a_question(api, b, with_key, monkeypatch):
    row = send(api, b, monkeypatch, reply("w lutym"), text="Chcę urlop w lutym.")
    assert row["question"] == leave_asking.WHICH_DAYS and row["waiting"] and row["leave_ask"] is None
    assert row["status"] == "answered" and not LeaveRequest.objects.exists()


def test_at_most_as_many_days_as_one_save_of_the_calendar(api, b, with_key, monkeypatch):
    days = span(b["free"], leave_asking.MAX_DAYS + 8)
    row = send(api, b, monkeypatch, reply(f"{days[0]}..{days[-1]}"))
    assert row["leave_ask"]["days"] == [str(day) for day in days[: leave_asking.MAX_DAYS]]
    assert leave_asking.TOO_MANY in row["reply"]


def test_a_wish_in_the_same_message_is_saved_as_before(api, b, with_key, monkeypatch):
    answer = reading(type="wolne_dni", weekdays=[5]).model_copy(update={"leave_days": [str(b["free"])]})
    row = send(api, b, monkeypatch, answer, text="Chcę urlop, a w piątki wolę wolne.")
    assert row["status"] == "interpreted" and row["leave_ask"]["days"] == [str(b["free"])]


def test_somebody_who_manages_their_own_location_needs_nobody(api, b, with_key, monkeypatch):
    membership = b["employee"].membership
    Membership.objects.filter(pk=membership.pk).update(role=Role.MANAGER)
    membership.locations.add(b["location"])
    row = send(api, b, monkeypatch, reply(b["free"]))
    assert not row["leave_ask"]["needs_approval"] and row["reply"] == leave_asking.READY_OWN
    assert press(api, b, row["leave_ask"]).status_code == 201
    assert LeaveRequest.objects.get().status == "approved"
    assert not Notification.objects.filter(kind="leave_requested").exists()


def test_the_card_is_done_whatever_became_of_the_leave(api, b, with_key, monkeypatch):
    row = send(api, b, monkeypatch, reply(b["free"], b["free"] + timedelta(days=1)))
    assert press(api, b, row["leave_ask"]).status_code == 201
    LeaveRequest.objects.update(status="rejected", decided_at=timezone.now())
    assert read_again(api, b, row)["leave_ask"]["status"] == "done"  # not a second request with one tap


def test_the_card_closes_when_the_days_can_no_longer_be_asked_for(api, b, with_key, monkeypatch):
    days = span(b["free"], 2)
    row = send(api, b, monkeypatch, reply(*days))
    SchedulePeriod.objects.create(
        location=b["location"], start=days[0], end=days[0], availability_requested_at=timezone.now()
    )
    now = read_again(api, b, row)
    assert now["leave_ask"]["days"] == [str(days[1])] and now["leave_ask"]["status"] is None
    SchedulePeriod.objects.create(
        location=b["location"], start=days[1], end=days[1], availability_requested_at=timezone.now()
    )
    now = read_again(api, b, row)
    assert now["leave_ask"]["status"] == "closed" and now["leave_ask"]["days"] == [str(day) for day in days]
    assert now["leave_ask"]["mark"] == [] and now["reply"] is None


def test_the_card_expires_after_a_day(api, b, with_key, monkeypatch):
    row = send(api, b, monkeypatch, reply(b["free"]))
    TextRequest.objects.filter(pk=row["id"]).update(created_at=timezone.now() - leave_asking.MAX_AGE)
    now = read_again(api, b, row)["leave_ask"]
    assert now["status"] == "expired" and now["mark"] == []


def test_an_app_without_the_card_is_told_where_to_ask(api, b, with_key, monkeypatch):
    row = send(api, b, monkeypatch, reply(b["free"]))
    session = Client()
    session.force_login(b["worker"])
    headers = {"X-Grafikomat-Client": "android", "X-Grafikomat-Session": session.session.session_key}
    older = Client(headers=headers | {"X-Grafikomat-Shows": "confirm"})
    newer = Client(headers=headers | {"X-Grafikomat-Shows": "confirm leave"})
    assert read_again(api, b, row, older)["reply"] == leave_asking.NO_CARD
    assert read_again(api, b, row, newer)["reply"] == leave_asking.READY

    # Asked for on the website meanwhile: the older app has no card to say so, the newer one has.
    assert press(api, b, row["leave_ask"]).status_code == 201
    assert read_again(api, b, row, older)["reply"] == leave_asking.NO_CARD_DONE
    assert read_again(api, b, row, newer)["reply"] is None
    assert without_leave(f"Dobrze. {leave_asking.NO_CARD_DONE}") == "Dobrze."


def test_an_app_without_the_card_is_told_when_it_is_too_late(api, b, with_key, monkeypatch):
    row = send(api, b, monkeypatch, reply(b["free"]))
    TextRequest.objects.filter(pk=row["id"]).update(created_at=timezone.now() - leave_asking.MAX_AGE)
    session = Client()
    session.force_login(b["worker"])
    headers = {"X-Grafikomat-Client": "android", "X-Grafikomat-Session": session.session.session_key}
    assert read_again(api, b, row, Client(headers=headers))["reply"] == leave_asking.NO_CARD_OVER


def test_a_message_without_a_leave_is_read_as_before(api, b, with_key, monkeypatch):
    row = send(api, b, monkeypatch, reading(type="wolne_dni", weekdays=[5]), text="W piątki wolę wolne.")
    assert row["leave_ask"] is None and row["status"] == "interpreted"


def test_a_location_that_approves_leaves_by_itself(api, b, with_key, monkeypatch):
    """The card says what the button will do: save the leave, or ask, when a manager refused these days before."""
    b["location"].leave_without_approval = True
    b["location"].save()
    row = send(api, b, monkeypatch, reply(b["free"]))
    assert not row["leave_ask"]["needs_approval"] and row["reply"] == leave_asking.READY_OWN
    assert press(api, b, row["leave_ask"]).json()["status"] == "approved"
    assert [n.kind for n in Notification.objects.filter(user=b["manager"])] == ["leave_auto_approved"]

    LeaveRequest.objects.update(status=LeaveRequest.Status.REJECTED)
    again = send(api, b, monkeypatch, reply(b["free"]))
    assert again["leave_ask"]["needs_approval"] and again["reply"] == leave_asking.READY
