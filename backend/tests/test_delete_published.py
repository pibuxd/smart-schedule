# ruff: noqa: F811  (fixtures are imported from the other test modules)
""" "Usuń grafik": the manager deletes a published schedule and arranges a new one (docs/plan.md section 33)."""

from datetime import datetime, time, timedelta

import pytest
from django.utils import timezone

from apps.assistant.models import AssistantRuleSet
from apps.marketplace import services as offers
from apps.marketplace.models import ShiftClaim, ShiftOffer
from apps.notifications.models import Notification
from apps.notifications.services import notification_text, push_path
from apps.scheduling import editing
from apps.scheduling.generation import request_generation, run_generation
from apps.scheduling.models import Assignment, AssignmentEvent, SchedulePeriod, ScheduleVersion, Shift
from apps.worktime.models import HoursChange
from tests.conftest import behind
from tests.test_generation import FAST, MON, _ctx, shop  # noqa: F401  (fixture)
from tests.test_marketplace import market, user_of  # noqa: F401  (fixture)
from tests.test_schedule_editing import draft, shift_of, url  # noqa: F401  (fixture)
from tests.test_worktime import bakery, hours_of  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

WED = MON + timedelta(days=2)


def delete(api, version, **query):
    rest = "?published=true" if query.get("published", True) else ""
    return api.client.delete(url(version, rest))


def versions(period):
    return dict(ScheduleVersion.objects.filter(period=period).values_list("number", "status"))


def status(period):
    return SchedulePeriod.objects.get(pk=period.pk).status


def period_out(api, shop):
    return api.get(f"/api/locations/{shop['location'].id}/periods").json()[0]


def my_schedule(api, shop, person):
    return api.login(user_of(person)).get(f"/api/me/schedule?company_id={shop['company'].id}").json()


def arrange(shop):
    run = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST)
    assert run.status == "succeeded", run.error
    return run.versions.get()


@pytest.fixture
def published(api, shop, draft):
    api.login(shop["manager"])
    assert api.post(url(draft, "/publish")).status_code == 200
    draft.refresh_from_db()
    return draft


@pytest.fixture
def wednesday_noon(shop, monkeypatch, subscribe):
    """Monday, Tuesday and this morning's shifts have started; Thursday to Sunday are ahead."""

    def go():
        noon = timezone.make_aware(datetime.combine(WED, time(12)))
        monkeypatch.setattr(timezone, "now", lambda: noon)
        subscribe(shop["company"])

    return go


# ---------------------------------------------------------------------------------- a schedule that is all ahead


def test_a_deleted_schedule_is_gone_for_everyone_and_a_new_one_can_be_arranged(api, shop, published):
    person = shift_of(published, MON).employee
    assert my_schedule(api, shop, person)["published"]
    api.login(shop["manager"])
    assert api.get(url(published)).json()["deletes"] == "everything"

    assert delete(api, published).status_code == 200

    assert not ScheduleVersion.objects.exists() and not Shift.objects.exists()
    period = period_out(api, shop)
    assert (period["status"], period["latest_version_id"], period["published_version_id"]) == ("collecting", None, None)
    # The person sees no shifts and no days off either: the schedule is simply not out.
    mine = my_schedule(api, shop, person)
    assert mine["shifts"] == [] and mine["published"] == [] and mine["preparing"] == []
    # ... and may change the availability again.
    calendar = api.get(f"/api/me/calendar?company_id={shop['company'].id}&start={MON}&end={MON + timedelta(days=6)}")
    assert calendar.json()["locked"] == []

    new = arrange(shop)

    assert (new.number, new.status, status(shop["period"])) == (1, "draft", "draft")
    api.login(shop["manager"])
    assert api.post(url(new, "/publish")).status_code == 200
    # It is a new schedule for them, not a correction of the one that is gone.
    last = Notification.objects.filter(kind="schedule_published").order_by("-created_at").first()
    assert last.payload["changed"] is False


def test_everyone_who_saw_the_schedule_is_told_once(api, shop, published):
    Notification.objects.all().delete()

    assert delete(api, published).status_code == 200

    rows = Notification.objects.all()
    assert {r.kind for r in rows} == {"schedule_deleted"}
    assert sorted(r.user_id for r in rows) == sorted(user_of(p).pk for p in shop["people"])
    text = notification_text("schedule_deleted", rows[0].payload)
    assert text.startswith("Kierownik usunął grafik na okres ") and "Te zmiany są nieaktualne" in text
    assert push_path("schedule_deleted", rows[0].payload) == "/grafik"


def test_the_history_says_who_lost_which_shift(api, shop, published):
    held = set(Assignment.objects.values_list("shift__slot_key", "employee"))
    AssignmentEvent.objects.all().delete()

    delete(api, published)

    events = AssignmentEvent.objects.filter(to_employee=None, reason="manual", by=shop["manager"])
    assert set(events.values_list("slot_key", "from_employee")) == held


def test_the_draft_from_before_the_publication_comes_back(api, shop, draft):
    api.login(shop["manager"])
    newer = arrange(shop)
    assert api.post(url(newer, "/publish")).status_code == 200

    assert delete(api, newer).status_code == 200

    assert versions(shop["period"]) == {1: "draft"} and status(shop["period"]) == "draft"
    assert api.get(url(draft)).json()["editable"] is True


def test_an_earlier_publication_comes_back_only_as_a_draft(api, shop, published):
    """The correction is deleted: the version it replaced must not become what people see by itself."""
    correction = ScheduleVersion.objects.get(pk=api.post(url(published, "/draft")).json()["id"])
    assert api.post(url(correction, "/publish")).status_code == 200

    assert delete(api, correction).status_code == 200

    back = ScheduleVersion.objects.get(period=shop["period"])
    assert (back.pk, back.status, back.published_at) == (published.pk, "draft", None)
    assert status(shop["period"]) == "draft"
    assert my_schedule(api, shop, shop["people"][0])["shifts"] == []
    api.login(shop["manager"])
    assert delete(api, back, published=False).status_code == 200  # the bin again: now nothing is left
    assert status(shop["period"]) == "collecting"


def test_a_correction_being_prepared_stays(api, shop, published):
    correction = ScheduleVersion.objects.get(pk=api.post(url(published, "/draft")).json()["id"])

    assert delete(api, published).status_code == 200

    assert versions(shop["period"]) == {2: "draft"} and status(shop["period"]) == "draft"
    body = api.get(url(correction)).json()
    assert body["editable"] is True and body["changed_people"] == []
    assert delete(api, correction, published=False).status_code == 200
    assert status(shop["period"]) == "collecting"


def test_an_older_published_version_just_leaves_the_history(api, shop, published):
    correction = ScheduleVersion.objects.get(pk=api.post(url(published, "/draft")).json()["id"])
    api.post(url(correction, "/publish"))
    Notification.objects.all().delete()

    assert delete(api, published, published=False).status_code == 200

    assert versions(shop["period"]) == {2: "published"} and status(shop["period"]) == "published"
    assert not Notification.objects.exists()


def test_a_screen_that_is_out_of_date_deletes_nothing(api, shop, draft):
    api.login(shop["manager"])
    assert delete(api, draft, published=True).status_code == 409  # it is still a draft
    api.post(url(draft, "/publish"))

    refused = delete(api, draft, published=False)  # "Usuń szkic" on a screen from before the publication

    assert refused.status_code == 409 and "opublikowany" in refused.json()["detail"]
    assert versions(shop["period"]) == {1: "published"}


def test_not_while_a_schedule_is_being_arranged(api, shop, published):
    request_generation(_ctx(shop), [shop["period"]])

    refused = delete(api, published)

    assert refused.status_code == 409 and "układa" in refused.json()["detail"]


def test_who_may_delete_it(api, shop, published, make_company, subscribe):
    other = make_company("Inna")
    subscribe(other["company"])
    api.login(shop["worker"])
    assert delete(api, published).status_code == 403
    api.login(other["manager"])
    assert delete(api, published).status_code == 404
    subscribe(shop["company"], days=-1)
    api.login(shop["manager"])
    assert delete(api, published).status_code == 402
    assert versions(shop["period"]) == {1: "published"}


def test_the_agreements_of_the_chat_count_for_the_new_schedule(api, shop, draft):
    rules = AssistantRuleSet.objects.create(
        company=shop["company"], location=shop["location"], period=shop["period"], rules=[], changed_codes=[]
    )
    api.login(shop["manager"])
    api.post(url(draft, "/publish"))
    rules.refresh_from_db()
    assert rules.consumed_at is not None

    delete(api, draft)

    rules.refresh_from_db()
    assert rules.consumed_at is None


def test_the_period_can_go_too(api, shop, published):
    """Published for the wrong dates: first the schedule, then its period."""
    address = f"/api/periods/{shop['period'].pk}"
    refused = api.client.delete(address)
    assert refused.status_code == 409 and "Najpierw usuń" in refused.json()["detail"]

    delete(api, published)

    assert api.client.delete(address).status_code == 200
    assert not SchedulePeriod.objects.filter(pk=shop["period"].pk).exists()


# --------------------------------------------------------------------------------------- shifts that have started


def test_shifts_that_have_started_stay_and_the_rest_is_arranged_anew(api, shop, published, wednesday_noon):
    wednesday_noon()
    api.login(shop["manager"])
    begun = Assignment.objects.filter(shift__version=published, shift__date__lte=WED)
    worked = dict(begun.values_list("shift__slot_key", "employee"))
    Notification.objects.all().delete()
    assert api.get(url(published)).json()["deletes"] == "not_started"

    assert delete(api, published).status_code == 200

    left = Assignment.objects.filter(shift__version__period=shop["period"])
    assert dict(left.values_list("shift__slot_key", "employee")) == worked
    period = period_out(api, shop)
    assert (period["status"], period["published_version_id"]) == ("collecting", str(published.pk))
    text = notification_text("schedule_deleted", Notification.objects.first().payload)
    assert "Zostały tylko zmiany, które już się zaczęły" in text

    mine = my_schedule(api, shop, shop["people"][0])
    assert mine["published"] == []  # Thursday is not a day off: its schedule is not out
    end = MON + timedelta(days=6)
    calendar = api.get(f"/api/me/calendar?company_id={shop['company'].id}&start={MON}&end={end}").json()
    assert str(MON + timedelta(days=3)) not in calendar["locked"]

    # A second time there is nothing more to delete.
    api.login(shop["manager"])
    assert api.get(url(published)).json()["deletes"] == "nothing"
    refused = delete(api, published)
    assert refused.status_code == 409 and "już się zaczęły" in refused.json()["detail"]
    refused = api.client.delete(f"/api/periods/{shop['period'].pk}")
    assert refused.status_code == 409 and "ktoś już pracował" in refused.json()["detail"]

    new = arrange(shop)

    again = Assignment.objects.filter(shift__version=new)
    assert dict(again.filter(shift__date__lte=WED).values_list("shift__slot_key", "employee")) == worked
    assert again.filter(shift__date__gt=WED, employee__isnull=False).count() == 6
    assert status(shop["period"]) == "draft" and api.get(url(new)).json()["changed_people"] == []
    assert api.post(url(new, "/publish")).status_code == 200
    assert status(shop["period"]) == "published"
    last = Notification.objects.filter(kind="schedule_published").first()
    assert last.payload["changed"] is False


def test_a_new_draft_deleted_after_that_leaves_the_period_collecting(api, shop, published, wednesday_noon):
    wednesday_noon()
    api.login(shop["manager"])
    delete(api, published)
    # "Popraw grafik" on what is left: a draft to fill by hand.
    by_hand = api.post(url(published, "/draft"))
    assert by_hand.status_code == 201 and status(shop["period"]) == "draft"

    assert api.client.delete(f"/api/versions/{by_hand.json()['id']}").status_code == 200

    assert status(shop["period"]) == "collecting" and versions(shop["period"]) == {1: "published"}


def test_started_shifts_nobody_had_do_not_keep_the_schedule(api, shop, published, wednesday_noon):
    wednesday_noon()
    api.login(shop["manager"])
    Assignment.objects.filter(shift__date__lte=WED).update(employee=None)
    assert api.get(url(published)).json()["deletes"] == "everything"

    assert delete(api, published).status_code == 200

    assert not Shift.objects.exists()


def test_hours_already_worked_still_count_and_reports_of_deleted_shifts_end(api, bakery):
    b = bakery
    past = b["shift"](b["ola"], b["today"] - timedelta(days=1))
    ahead = b["shift"](b["ola"], b["today"] + timedelta(days=2))
    for row in (past, ahead):
        HoursChange.objects.create(
            location=b["location"],
            period=b["period"],
            slot_key=row.shift.slot_key,
            employee=b["ola"],
            date=row.shift.date,
            planned_start_at=row.shift.start_at,
            planned_end_at=row.shift.end_at,
            start_at=row.shift.start_at,
            end_at=row.shift.end_at + timedelta(hours=1),
            status=HoursChange.Status.APPROVED,
        )
        Shift.objects.filter(pk=row.shift_id).update(end_at=row.shift.end_at + timedelta(hours=1))
    api.login(b["manager"])

    assert delete(api, b["version"]).status_code == 200

    states = dict(HoursChange.objects.values_list("slot_key", "status"))
    assert states == {past.shift.slot_key: "approved", ahead.shift.slot_key: "expired"}
    assert list(Notification.objects.filter(kind="hours_lost").values_list("user", flat=True)) == [user_of(b["ola"]).pk]
    assert hours_of(api, b, past.shift.date, "Pracownik")["total"] == 9


def test_a_schedule_with_only_started_shifts_stays(api, bakery):
    b = bakery
    b["shift"](b["ola"], b["today"] - timedelta(days=1))
    api.login(b["manager"])

    refused = delete(api, b["version"])

    assert refused.status_code == 409 and "Popraw grafik" in refused.json()["detail"]
    assert status(b["period"]) == "published" and Shift.objects.count() == 1


# --------------------------------------------------------------------------------------------- given-away shifts


def test_given_away_shifts_go_with_the_schedule_and_the_volunteer_is_told(api, market):
    m = market
    offer, *_ = offers.offer_shift(m["row"], m["giver"])
    offers.claim_offer(offer, m["elsewhere"])  # works in another location, so not one of this schedule's people
    Notification.objects.all().delete()
    api.login(m["manager"])

    assert delete(api, m["version"]).status_code == 200

    assert not ShiftOffer.objects.exists() and not ShiftClaim.objects.exists()
    told = set(Notification.objects.filter(kind="schedule_deleted").values_list("user", flat=True))
    assert {user_of(m["giver"]).pk, user_of(m["elsewhere"]).pk} <= told
    assert user_of(m["baker"]).pk not in told


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("action", ["offer", "cancel", "claim", "withdraw", "approve", "reject", "close", "reassign"])
def test_a_change_of_a_shift_whose_schedule_is_being_deleted_is_refused(market, action):
    m = market
    actions = {"offer": lambda: offers.offer_shift(m["row"], m["giver"])}
    if action != "offer":
        offer, *_ = offers.offer_shift(m["row"], m["giver"])
        claim = offers.claim_offer(offer, m["free"]) if action in ("withdraw", "approve", "reject") else None
        actions |= {
            "cancel": lambda: offers.cancel_offer(offer, m["giver"]),
            "claim": lambda: offers.claim_offer(offer, m["free"]),
            "withdraw": lambda: offers.withdraw_claim(claim, m["free"]),
            "approve": lambda: offers.approve_claim(claim, m["manager"]),
            "reject": lambda: offers.reject_claim(claim, m["manager"]),
            "close": lambda: offers.manager_close_offer(offer, m["manager"]),
            "reassign": lambda: offers.manager_reassign(m["row"], m["free"], m["manager"]),
        }

    _, refused = behind(lambda: editing.delete_version(m["version"], m["manager"], published=True), actions[action])

    assert refused == (404 if action == "reassign" else 409)
    assert not ShiftOffer.objects.exists() and not Shift.objects.exists()
