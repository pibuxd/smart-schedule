# ruff: noqa: F811  (fixtures are imported from the other test modules)
""" "Usunięte": what is deleted can be restored for 24 hours (docs/plan.md section 87)."""

from datetime import datetime, time, timedelta
from decimal import Decimal

import pytest
from django.apps import apps
from django.core import serializers
from django.utils import timezone

from apps.accounts import deletion as accounts
from apps.assistant.models import AssistantCommand, AssistantRuleSet, ManagerInstruction
from apps.availability.models import AvailabilitySubmission, TextRequest
from apps.core.months import period_name
from apps.deletions import services
from apps.deletions.models import Deletion
from apps.marketplace import services as offers
from apps.marketplace.models import ShiftClaim, ShiftOffer
from apps.notifications.models import Notification
from apps.notifications.services import notification_text, push_path
from apps.pay.models import PaySupplement, PersonalRate, PositionRate
from apps.scheduling.models import Assignment, AssignmentEvent, SchedulePeriod, ScheduleVersion, Shift
from apps.staffing.models import EmployeeProfile, Position
from apps.staffing.removal import remove_from_location
from apps.tenancy.models import Location, Membership, Role
from apps.worktime.models import HoursChange
from tests.conftest import at_once
from tests.test_delete_published import (  # noqa: F401  (fixtures)
    WED,
    arrange,
    delete,
    my_schedule,
    published,
    status,
    versions,
)
from tests.test_generation import MON, add_employee, shop  # noqa: F401  (fixture)
from tests.test_marketplace import market, user_of  # noqa: F401  (fixture)
from tests.test_schedule_editing import draft, shift_of, url  # noqa: F401  (fixture)
from tests.test_worktime import bakery  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

# Everything the apps keep about a company, except what only tells people about changes.
KEPT = {
    "accounts",
    "tenancy",
    "staffing",
    "scheduling",
    "availability",
    "assistant",
    "marketplace",
    "worktime",
    "pay",
    "rules",
    "leave",
}


def everything() -> dict:
    """Every saved row, to compare the database before a deletion with the one after "Przywróć"."""
    state = {}
    for model in apps.get_models(include_auto_created=True):
        if model._meta.app_label in KEPT:
            for row in serializers.serialize("python", model._base_manager.order_by("pk")):
                state[(row["model"], str(row["pk"]))] = row["fields"]
    return state


def changed(before: dict) -> dict:
    """What differs from `before` now: per row "gone", "new", or the fields with (before, now)."""
    now, result = everything(), {}
    for key in before.keys() | now.keys():
        was, there = before.get(key), now.get(key)
        if was is None or there is None:
            result[key] = "new" if was is None else "gone"
        elif was != there:
            result[key] = {name: (was[name], there.get(name)) for name in was if was[name] != there.get(name)}
    return result


def restore(api, deleted):
    """ "Cofnij" after a deletion (its answer), or "Przywróć" on the list (an id)."""
    deletion_id = deleted if isinstance(deleted, str) else deleted.json()["deletion_id"]
    return api.post(f"/api/deletions/{deletion_id}/restore")


def listed(api, company):
    return api.get(f"/api/companies/{company.id}/deletions").json()


def at_time(monkeypatch, moment):
    monkeypatch.setattr(timezone, "now", lambda: moment)


def hour(day, hours):
    return timezone.make_aware(datetime.combine(day, time(hours)))


def period_days(period):
    return period_name(period.start, period.end)  # the words themselves: tests/test_months.py


# ------------------------------------------------------------------------------------------------------- drafts


def test_a_deleted_draft_comes_back_as_it_was(api, shop, draft):
    api.login(shop["manager"])
    before = everything()

    deleted = api.client.delete(url(draft))

    assert deleted.status_code == 200 and status(shop["period"]) == "collecting" and not Shift.objects.exists()
    (waiting,) = listed(api, shop["company"])["waiting"]
    assert waiting["id"] == deleted.json()["deletion_id"] and waiting["can_restore"]
    assert (waiting["kind"], waiting["via"]) == ("schedule", "screen")
    assert waiting["title"] == f"Szkic grafiku na {period_days(shop['period'])} (wersja 1)"
    assert waiting["location_name"] == shop["location"].name and waiting["deleted_by_name"] == "Menedżer"
    assert parse(waiting["expires_at"]) - parse(waiting["deleted_at"]) == timedelta(hours=24)

    back = restore(api, deleted)

    assert back.status_code == 200 and back.json()["notes"] == []
    assert changed(before) == {}
    assert back.json()["deletion"]["restored_by_name"] == "Menedżer"
    lists = listed(api, shop["company"])
    assert lists["waiting"] == [] and [row["can_restore"] for row in lists["earlier"]] == [False]
    assert Deletion.objects.get().payload is None  # the copy is not kept once it is back


def parse(value):
    return datetime.fromisoformat(value)


def test_the_draft_that_replaced_another_comes_back_and_the_older_one_steps_aside_again(api, shop, draft):
    newer = arrange(shop)
    api.login(shop["manager"])
    before = everything()

    deleted = api.client.delete(url(newer))
    assert versions(shop["period"]) == {1: "draft"}

    assert restore(api, deleted).status_code == 200
    assert versions(shop["period"]) == {1: "superseded", 2: "draft"} and changed(before) == {}


def test_an_older_version_comes_back_to_the_history(api, shop, draft):
    newer = arrange(shop)
    api.login(shop["manager"])
    before = everything()

    deleted = api.client.delete(url(draft))
    assert versions(shop["period"]) == {2: "draft"}
    assert "Starsza wersja grafiku" in listed(api, shop["company"])["waiting"][0]["title"]

    assert restore(api, deleted).status_code == 200
    assert changed(before) == {} and newer.pk


def test_an_older_version_waits_for_the_newer_one_deleted_after_it(api, shop, draft):
    newer = arrange(shop)
    api.login(shop["manager"])
    before = everything()
    older_gone = api.client.delete(url(draft))
    newer_gone = api.client.delete(url(newer))
    assert status(shop["period"]) == "collecting"

    refused = restore(api, older_gone)
    assert refused.status_code == 409 and "Najpierw przywróć tamten szkic" in refused.json()["detail"]
    assert not ScheduleVersion.objects.exists()

    assert restore(api, newer_gone).status_code == 200 and restore(api, older_gone).status_code == 200
    assert changed(before) == {}


def test_a_schedule_arranged_since_stays_and_the_deleted_one_does_not_come_back(api, shop, draft):
    api.login(shop["manager"])
    before = everything()
    deleted = api.client.delete(url(draft))
    new = arrange(shop)

    refused = restore(api, deleted)

    assert refused.status_code == 409 and "Nowszy zostaje" in refused.json()["detail"]
    assert versions(shop["period"]) == {1: "draft"} and ScheduleVersion.objects.get().pk == new.pk
    assert listed(api, shop["company"])["waiting"][0]["can_restore"]  # still there, e.g. once the new one is deleted

    # Deleting the new one leaves the period as the first deletion left it.
    second = api.client.delete(url(new))
    assert restore(api, deleted).status_code == 200
    assert ScheduleVersion.objects.get().pk == draft.pk
    # The run that made the newer draft is new, everything else is as before.
    now = everything()
    assert {key: value for key, value in now.items() if key in before} == before
    refused = restore(api, second)
    assert refused.status_code == 409 and "Nowszy zostaje" in refused.json()["detail"]


def test_a_schedule_being_arranged_is_not_disturbed(api, shop, draft):
    from apps.scheduling.generation import request_generation
    from tests.test_generation import _ctx

    api.login(shop["manager"])
    deleted = api.client.delete(url(draft))
    request_generation(_ctx(shop), [shop["period"]])

    refused = restore(api, deleted)

    assert refused.status_code == 409 and "właśnie się układa" in refused.json()["detail"]


# ---------------------------------------------------------------------------------------- people who changed since


def test_a_person_removed_since_does_not_get_shifts_back(api, shop, draft):
    """Jan worked last week too, so his profile stays hidden; his places in the restored draft come back empty."""
    jan = shop["people"][2]
    earlier = SchedulePeriod.objects.create(
        location=shop["location"], start=MON - timedelta(days=7), end=MON - timedelta(days=1), status="published"
    )
    old = ScheduleVersion.objects.create(period=earlier, number=1, status="published", published_at=timezone.now())
    worked = Shift.objects.create(
        version=old,
        location=shop["location"],
        date=earlier.start,
        shift_type=shop["shift_type"],
        position=shop["position"],
        start_at=hour(earlier.start, 6),
        end_at=hour(earlier.start, 14),
        slot_key="old",
    )
    Assignment.objects.create(shift=worked, employee=jan)
    had = Assignment.objects.filter(shift__version=draft, employee=jan).count()
    assert had
    api.login(shop["manager"])
    deleted = api.client.delete(url(draft))
    remove_from_location(jan, shop["location"])
    assert EmployeeProfile.objects.get(pk=jan.pk).removed_at is not None

    back = restore(api, deleted)

    assert back.status_code == 200
    assert back.json()["notes"] == [note(had, "bez osoby: kto je miał, nie pracuje już w firmie.")]
    assert not Assignment.objects.filter(shift__version=draft, employee=jan).exists()
    assert Assignment.objects.filter(shift__version=draft, employee__isnull=True).count() >= had


def note(count, rest):
    places = "miejsce wróciło" if count == 1 else "miejsca wróciły" if count < 5 else "miejsc wróciło"
    return f"{count} {places} {rest}"


def test_a_person_deleted_for_good_since_leaves_empty_places(api, shop, draft):
    """Jan had shifts only in the deleted draft, so removing him deletes him: nothing of his is left to come back to."""
    jan = shop["people"][2]
    had = Assignment.objects.filter(shift__version=draft, employee=jan).count()
    api.login(shop["manager"])
    deleted = api.client.delete(url(draft))
    remove_from_location(jan, shop["location"])
    assert not EmployeeProfile.objects.filter(pk=jan.pk).exists()

    back = restore(api, deleted)

    assert back.json()["notes"] == [note(had, "bez osoby: kto je miał, nie pracuje już w firmie.")]
    assert Assignment.objects.filter(shift__version=draft, employee__isnull=True).count() >= had
    assert api.get(url(draft)).status_code == 200


def test_a_person_with_another_shift_at_that_time_by_now_does_not_get_two(api, shop, draft):
    """While the draft was deleted, Ewa got Monday morning in another location's schedule."""
    row = shift_of(draft, MON)
    other = Location.objects.create(company=shop["company"], name="Rynek")
    seller = Position.objects.create(location=other, name="Sprzedawca")
    api.login(shop["manager"])
    deleted = api.client.delete(url(draft))
    period = SchedulePeriod.objects.create(location=other, start=MON, end=MON + timedelta(days=6), status="draft")
    version = ScheduleVersion.objects.create(period=period, number=1, status="draft")
    shift = Shift.objects.create(
        version=version, location=other, date=MON, position=seller, start_at=hour(MON, 8), end_at=hour(MON, 12),
        slot_key="rynek",
    )  # fmt: skip
    Assignment.objects.create(shift=shift, employee=row.employee, borrowed=True)

    back = restore(api, deleted)

    assert back.status_code == 200
    assert back.json()["notes"] == ["1 miejsce wróciło bez osoby: kto je miał, ma już w tym czasie inną zmianę."]
    assert Assignment.objects.get(pk=row.pk).employee is None
    assert Assignment.objects.filter(shift__version=draft, employee=row.employee).exists()  # her other days are back


# ------------------------------------------------------------------------------------------ published schedules


def test_a_deleted_published_schedule_comes_back_published_and_everyone_is_told(api, shop, published):
    person = shift_of(published, MON).employee
    api.login(shop["manager"])
    before = everything()
    history = AssignmentEvent.objects.count()
    deleted = delete(api, published)
    # The history of each place says "from this person to nobody".
    assert status(shop["period"]) == "collecting" and AssignmentEvent.objects.count() > history
    assert listed(api, shop["company"])["waiting"][0]["title"] == (
        f"Opublikowany grafik na {period_days(shop['period'])}"
    )
    Notification.objects.all().delete()

    back = restore(api, deleted)

    assert back.status_code == 200 and back.json()["notes"] == []
    assert changed(before) == {}
    told = Notification.objects.filter(kind="schedule_restored")
    assert set(told.values_list("user", flat=True)) == {user_of(p).pk for p in shop["people"]}
    text = notification_text("schedule_restored", told.first().payload)
    assert "przywrócił usunięty grafik" in text and shop["location"].name in text
    assert push_path("schedule_restored", told.first().payload) == "/grafik"
    assert my_schedule(api, shop, person)["published"]


def test_given_away_shifts_and_other_hours_come_back_with_the_schedule(api, market):
    m = market
    offer, *_ = offers.offer_shift(m["row"], m["giver"])
    offers.claim_offer(offer, m["elsewhere"])
    other_day = Assignment.objects.filter(shift__version=m["version"], shift__date=MON + timedelta(days=1)).first()
    HoursChange.objects.create(
        location=m["location"],
        period=m["period"],
        slot_key=other_day.shift.slot_key,
        employee=other_day.employee,
        date=other_day.shift.date,
        planned_start_at=other_day.shift.start_at,
        planned_end_at=other_day.shift.end_at,
        start_at=other_day.shift.start_at,
        end_at=other_day.shift.end_at + timedelta(hours=1),
        status=HoursChange.Status.APPROVED,
    )
    longer = Shift.objects.filter(pk=other_day.shift_id)
    longer.update(end_at=other_day.shift.end_at + timedelta(hours=1), own_hours=True)
    api.login(m["manager"])
    before = everything()
    deleted = delete(api, m["version"])
    assert not ShiftOffer.objects.exists() and HoursChange.objects.get().status == "expired"
    Notification.objects.all().delete()

    assert restore(api, deleted).status_code == 200

    assert changed(before) == {}
    assert ShiftOffer.objects.get().status == "claimed" and ShiftClaim.objects.get().status == "pending"
    assert HoursChange.objects.get().status == "approved"
    told = set(Notification.objects.filter(kind="schedule_restored").values_list("user", flat=True))
    assert user_of(m["elsewhere"]).pk in told  # the volunteer from another location was told it was deleted


def test_hours_approved_before_they_were_written_into_the_schedule(api, market):
    """A schedule deleted by the version before section 98 has the planned hours in its copy: the approved ones are
    written into it when it comes back, so nothing is lost."""
    m = market
    row = Assignment.objects.filter(shift__version=m["version"], shift__date=MON + timedelta(days=1)).first()
    longer = row.shift.end_at + timedelta(hours=1)
    HoursChange.objects.create(
        location=m["location"],
        period=m["period"],
        slot_key=row.shift.slot_key,
        employee=row.employee,
        date=row.shift.date,
        planned_start_at=row.shift.start_at,
        planned_end_at=row.shift.end_at,
        start_at=row.shift.start_at,
        end_at=longer,
        status=HoursChange.Status.APPROVED,
    )
    api.login(m["manager"])
    deleted = delete(api, m["version"])

    assert restore(api, deleted).status_code == 200

    assert HoursChange.objects.get().status == "approved"
    assert Shift.objects.get(pk=row.shift_id).end_at == longer


def test_only_the_shifts_that_had_not_started_go_and_come_back(api, shop, published, monkeypatch, subscribe):
    at_time(monkeypatch, hour(WED, 12))
    subscribe(shop["company"])
    api.login(shop["manager"])
    before = everything()

    deleted = delete(api, published)

    assert Shift.objects.count() == 6 and versions(shop["period"]) == {1: "published"}
    title = listed(api, shop["company"])["waiting"][0]["title"]
    assert title.endswith("(zmiany, które się jeszcze nie zaczęły)")

    back = restore(api, deleted)

    assert back.status_code == 200 and back.json()["notes"] == []
    assert changed(before) == {} and status(shop["period"]) == "published"


def test_shifts_that_started_while_the_schedule_was_deleted_are_pointed_out(
    api, shop, published, monkeypatch, subscribe
):
    at_time(monkeypatch, hour(MON - timedelta(days=1), 20))
    subscribe(shop["company"])
    api.login(shop["manager"])
    deleted = delete(api, published)
    at_time(monkeypatch, hour(MON, 12))  # 16 hours later: Monday morning's two shifts have started

    back = restore(api, deleted)

    assert back.status_code == 200
    assert back.json()["notes"] == [
        "2 zmiany zaczęły się, kiedy grafiku nie było. Sprawdź, kto wtedy naprawdę pracował, i popraw grafik."
    ]
    assert status(shop["period"]) == "published"


def test_agreements_changed_since_stay_for_the_next_arranging(api, shop, published):
    """The published schedule used the period's agreements; deleting it opens them again. A new instruction added then
    is not part of the schedule that comes back."""
    rules = AssistantRuleSet.objects.create(
        location=shop["location"], period=shop["period"], consumed_at=timezone.now()
    )
    api.login(shop["manager"])
    deleted = delete(api, published)
    assert AssistantRuleSet.objects.get().consumed_at is None
    ManagerInstruction.objects.create(
        rule_set=rules, employee=shop["employee"], location=shop["location"], position=1, data={"type": "wolne_dni"}
    )

    assert restore(api, deleted).status_code == 200

    assert AssistantRuleSet.objects.get().consumed_at is None and status(shop["period"]) == "published"


# ------------------------------------------------------------------------------------------------------ periods


def with_requests(shop):
    person = shop["people"][1]
    asked = TextRequest.objects.create(employee=person, period=shop["period"], text="Wolę rano", status="interpreted")
    AvailabilitySubmission.objects.create(employee=person, period=shop["period"])
    rules = AssistantRuleSet.objects.create(location=shop["location"], period=shop["period"])
    ManagerInstruction.objects.create(
        rule_set=rules,
        employee=person,
        location=shop["location"],
        position=1,
        data={"type": "wolne_dni", "weekdays": [4], "dates": []},
        source_text="Ewa nie pracuje w piątki",
        created_by=shop["manager"],
    )
    AssistantCommand.objects.create(
        location=shop["location"], rule_set=rules, text="Ewa nie pracuje w piątki", created_by=shop["manager"]
    )
    return person, asked


def test_a_deleted_period_comes_back_with_its_draft_requests_and_agreements(api, shop, draft):
    with_requests(shop)
    api.login(shop["manager"])
    before = everything()

    deleted = api.client.delete(f"/api/periods/{shop['period'].pk}")

    assert deleted.status_code == 200 and not SchedulePeriod.objects.exists() and not TextRequest.objects.exists()
    assert listed(api, shop["company"])["waiting"][0]["title"] == (
        f"Okres grafiku: {period_days(shop['period'])} (ze szkicem grafiku i z 1 prośbą pracowników)"
    )

    assert restore(api, deleted).status_code == 200
    assert changed(before) == {}


def test_a_period_does_not_come_back_onto_days_another_one_has_taken(api, shop):
    api.login(shop["manager"])
    before = everything()
    deleted = api.client.delete(f"/api/periods/{shop['period'].pk}")
    new = SchedulePeriod.objects.create(
        location=shop["location"], start=MON + timedelta(days=3), end=MON + timedelta(days=9)
    )

    refused = restore(api, deleted)

    assert refused.status_code == 409 and "ma już inny okres grafiku na część tych dni" in refused.json()["detail"]
    assert list(SchedulePeriod.objects.values_list("pk", flat=True)) == [new.pk]

    new.delete()
    assert restore(api, deleted).status_code == 200 and changed(before) == {}


def test_a_schedule_deleted_before_its_period_waits_for_the_period(api, shop, draft):
    api.login(shop["manager"])
    before = everything()
    schedule_gone = api.client.delete(url(draft))
    period_gone = api.client.delete(f"/api/periods/{shop['period'].pk}")

    refused = restore(api, schedule_gone)
    assert refused.status_code == 409 and "Najpierw przywróć okres" in refused.json()["detail"]

    assert restore(api, period_gone).status_code == 200 and restore(api, schedule_gone).status_code == 200
    assert changed(before) == {}


# -------------------------------------------------------------------------------------------------------- rates


def test_a_deleted_rate_of_a_position_comes_back(api, bakery):
    b = bakery
    PositionRate.objects.create(position=b["position"], hourly_rate=Decimal("30"))
    step = PositionRate.objects.create(position=b["position"], valid_from=b["today"], hourly_rate=Decimal("32.50"))
    api.login(b["manager"])
    before = everything()

    deleted = api.client.delete(f"/api/position-rates/{step.pk}")

    assert deleted.status_code == 200 and PositionRate.objects.count() == 1
    day = b["today"]
    assert listed(api, b["company"])["waiting"][0]["title"] == (
        f"Stawka stanowiska: Sprzedawca, 32,50 zł od {day.day}.{day:%m.%Y}"
    )
    assert restore(api, deleted).status_code == 200 and changed(before) == {}


def test_a_rate_does_not_come_back_over_another_one_from_the_same_day(api, bakery):
    b = bakery
    step = PositionRate.objects.create(position=b["position"], valid_from=b["today"], hourly_rate=Decimal("32.50"))
    api.login(b["manager"])
    deleted = api.client.delete(f"/api/position-rates/{step.pk}")
    PositionRate.objects.create(position=b["position"], valid_from=b["today"], hourly_rate=Decimal("40"))

    refused = restore(api, deleted)

    assert refused.status_code == 409 and "jest już ustawiona inna stawka" in refused.json()["detail"]
    assert PositionRate.objects.get().hourly_rate == Decimal("40")


def test_a_persons_own_rate_comes_back_unless_the_person_left_the_position(api, bakery):
    b = bakery
    own = PersonalRate.objects.create(employee=b["ola"], position=b["position"], hourly_rate=Decimal("35"))
    api.login(b["manager"])
    before = everything()

    deleted = api.client.delete(f"/api/personal-rates/{own.pk}")

    title = listed(api, b["company"])["waiting"][0]["title"]
    assert title == "Własna stawka: Pracownik, Sprzedawca, 35,00 zł od początku"
    assert restore(api, deleted).status_code == 200 and changed(before) == {}

    again = api.client.delete(f"/api/personal-rates/{own.pk}")
    b["ola"].positions.clear()
    refused = restore(api, again)
    assert refused.status_code == 409 and "nie pracuje już na tym stanowisku" in refused.json()["detail"]
    assert not PersonalRate.objects.exists()


def test_a_deleted_supplement_and_an_ended_one_come_back(api, bakery):
    b = bakery
    night = PaySupplement.objects.create(
        location=b["location"], name="Noc", start_time="22:00", end_time="06:00", value=Decimal("6")
    )
    night.positions.set([b["position"]])
    api.login(b["manager"])
    before = everything()

    ended = api.client.delete(f"/api/supplements/{night.pk}?end_from={b['today']}")

    assert ended.status_code == 200 and PaySupplement.objects.get().valid_until == b["today"] - timedelta(days=1)
    assert "Zakończenie dodatku „Noc”" in listed(api, b["company"])["waiting"][0]["title"]
    assert restore(api, ended).status_code == 200 and changed(before) == {}

    deleted = api.client.delete(f"/api/supplements/{night.pk}")
    assert deleted.status_code == 200 and not PaySupplement.objects.exists()
    assert listed(api, b["company"])["waiting"][0]["title"] == "Dodatek „Noc”"
    assert restore(api, deleted).status_code == 200 and changed(before) == {}

    # Ending it earlier than it had ended already changes nothing, so there is nothing to undo.
    api.client.delete(f"/api/supplements/{night.pk}?end_from={b['today']}")
    nothing = api.client.delete(f"/api/supplements/{night.pk}?end_from={b['today'] + timedelta(days=5)}")
    assert nothing.status_code == 200 and nothing.json()["deletion_id"] is None


def test_an_ending_is_not_undone_once_the_supplement_changed_again(api, bakery):
    b = bakery
    night = PaySupplement.objects.create(
        location=b["location"], name="Noc", start_time="22:00", end_time="06:00", value=Decimal("6")
    )
    api.login(b["manager"])
    ended = api.client.delete(f"/api/supplements/{night.pk}?end_from={b['today']}")
    PaySupplement.objects.update(valid_until=b["today"] + timedelta(days=30))

    refused = restore(api, ended)

    assert refused.status_code == 409 and "zmienił się od tamtej pory" in refused.json()["detail"]


# ------------------------------------------------------------------------------------- who, how long, how often


def test_only_the_owner_and_the_locations_managers_see_and_restore(api, shop, draft, make_company):
    company = shop["company"]
    other = Location.objects.create(company=company, name="Rynek")

    def manager_of(location, name):
        user = add_employee(company, location, [], name).membership.user
        membership = Membership.objects.get(user=user)
        membership.role = Role.MANAGER
        membership.save()
        membership.locations.set([location])
        return user

    here, elsewhere = manager_of(shop["location"], "Hanna"), manager_of(other, "Igor")
    api.login(here)
    deleted = api.client.delete(url(draft))
    address = f"/api/companies/{company.id}/deletions"

    assert [row["deleted_by_name"] for row in api.login(shop["manager"]).get(address).json()["waiting"]] == [
        "Hanna Nowak"
    ]
    assert api.login(elsewhere).get(address).json() == {"waiting": [], "earlier": []}
    refused = restore(api, deleted)
    assert refused.status_code == 403 and "tylko kierownik tego lokalu albo właściciel" in refused.json()["detail"]
    api.login(shop["worker"])
    assert api.get(address).status_code == 403 and restore(api, deleted).status_code == 403
    stranger = make_company("Inna")
    api.login(stranger["manager"])
    assert api.get(address).status_code == 404 and restore(api, deleted).status_code == 404
    assert api.get(f"/api/companies/{stranger['company'].id}/deletions").json() == {"waiting": [], "earlier": []}
    api.logout()
    assert api.get(address).status_code == 401 and restore(api, deleted).status_code == 401
    assert not ScheduleVersion.objects.exists()

    assert restore(api.login(here), deleted).status_code == 200


def test_restoring_needs_paid_access(api, shop, draft, subscribe):
    api.login(shop["manager"])
    deleted = api.client.delete(url(draft))
    subscribe(shop["company"], days=-1)

    assert restore(api, deleted).status_code == 402


def test_after_24_hours_the_copy_is_erased_and_only_the_entry_stays(api, shop, draft, monkeypatch):
    api.login(shop["manager"])
    deleted = api.client.delete(url(draft))
    start = timezone.now()

    at_time(monkeypatch, start + timedelta(hours=23, minutes=59))
    assert services.empty_old() == 0 and listed(api, shop["company"])["waiting"][0]["can_restore"]

    at_time(monkeypatch, start + timedelta(hours=24, minutes=1))
    refused = restore(api, deleted)
    assert refused.status_code == 409 and refused.json()["detail"] == services.TOO_LATE
    lists = listed(api, shop["company"])
    assert lists["waiting"] == [] and [row["title"] for row in lists["earlier"]] == [
        f"Szkic grafiku na {period_days(shop['period'])} (wersja 1)"
    ]

    assert services.empty_old() == 1
    entry = Deletion.objects.get()
    assert entry.payload is None and entry.needs == [] and entry.deleted_by == shop["manager"]
    assert restore(api, deleted).status_code == 409

    at_time(monkeypatch, start + timedelta(days=366))
    services.empty_old()
    assert not Deletion.objects.exists()


def test_the_cleaning_job_is_registered():
    from apps.deletions.tasks import empty_old_deletions

    assert empty_old_deletions.queue == "default"


def test_a_thing_comes_back_once(api, shop, draft):
    api.login(shop["manager"])
    deleted = api.client.delete(url(draft))

    assert restore(api, deleted).status_code == 200
    again = restore(api, deleted)
    assert again.status_code == 409 and again.json()["detail"] == services.ALREADY_BACK


@pytest.mark.django_db(transaction=True)
def test_two_people_restoring_at_once_bring_it_back_once(shop, draft):
    from tests.test_generation import _ctx

    ctx = _ctx(shop)
    deletion = _delete(draft, shop["manager"])

    def call():
        services.restore(ctx, deletion.pk)
        return 200

    assert sorted(at_once(call, call)) == [200, 409]
    assert ScheduleVersion.objects.count() == 1 and Assignment.objects.filter(shift__version=draft).exists()


def _delete(version, user, **how):
    from apps.scheduling.editing import delete_version

    return delete_version(version, user, **how)


def test_a_position_of_a_deleted_schedule_is_hidden_instead_of_deleted(api, shop, draft):
    """A deleted draft that can still come back uses the position like a saved one."""
    api.login(shop["manager"])
    deleted = api.client.delete(url(draft))
    assert services.holds(shop["company"].pk, shop["position"].pk)

    assert api.client.delete(f"/api/positions/{shop['position'].pk}").status_code == 200

    assert Position.objects.get().removed_at is not None
    assert restore(api, deleted).status_code == 200 and Shift.objects.exists()


def test_the_assistant_says_how_it_deleted(shop, draft):
    from apps.scheduling.editing import delete_version

    deletion = delete_version(draft, shop["manager"], via=services.ASSISTANT)

    assert deletion.via == "assistant" and deletion.restorable()


# ------------------------------------------------------------------------------------------ deleting an account


def test_a_person_who_deletes_their_account_is_gone_from_what_waits_too(api, shop, draft):
    """Ewa's requests went with a deleted period. She deletes her account: her words are erased from the copy at once
    and do not come back with the period; the manager's instruction about her goes as well."""
    person, _ = with_requests(shop)
    kept = TextRequest.objects.create(employee=shop["people"][2], period=shop["period"], text="Chcę soboty")
    api.login(shop["manager"])
    deleted = api.client.delete(f"/api/periods/{shop['period'].pk}")
    copy = str(Deletion.objects.get().payload)
    assert "Wolę rano" in copy and "Ewa nie pracuje w piątki" in copy

    accounts.delete_account(user_of(person), {})

    copy = str(Deletion.objects.get().payload)
    assert "Wolę rano" not in copy and str(person.pk) not in copy
    assert "Chcę soboty" in copy
    assert restore(api, deleted).status_code == 200
    assert list(TextRequest.objects.values_list("pk", flat=True)) == [kept.pk]
    assert not AvailabilitySubmission.objects.exists() and not ManagerInstruction.objects.exists()
    assert Assignment.objects.filter(shift__version=draft, employee__isnull=True).exists()
    assert not EmployeeProfile.objects.filter(pk=person.pk).exists()


def test_a_manager_who_deletes_their_account_takes_their_messages_to_the_assistant(api, shop, draft):
    company = shop["company"]
    second = add_employee(company, shop["location"], [], "Hanna").membership.user
    Membership.objects.filter(user=second).update(role=Role.OWNER)
    person, _ = with_requests(shop)
    api.login(second)
    deleted = api.client.delete(f"/api/periods/{shop['period'].pk}")

    accounts.delete_account(shop["manager"], {})

    copy = str(Deletion.objects.get().payload)
    assert "Ewa nie pracuje w piątki" not in copy
    assert restore(api, deleted).status_code == 200
    assert not AssistantCommand.objects.exists()
    assert ManagerInstruction.objects.get().source_text == "" and ManagerInstruction.objects.get().created_by is None
    assert TextRequest.objects.get().employee == person


# ------------------------------------------------------------------------------- what a deletion would take


def test_what_deleting_a_schedule_would_take_is_known_before(shop, published, monkeypatch):
    from apps.deletions import effects

    whole = effects.of_version(published)
    assert (whole.what, whole.refusal, whole.shifts, whole.shifts_with_people) == ("published", None, 12, 12)
    assert (whole.people_told, whole.shifts_that_stay, whole.restorable) == (3, 0, True)

    at_time(monkeypatch, hour(WED, 12))
    partly = effects.of_version(published)
    assert (partly.shifts, partly.shifts_that_stay, partly.refusal) == (6, 6, None)

    at_time(monkeypatch, hour(MON + timedelta(days=8), 12))
    nothing = effects.of_version(published)
    assert nothing.shifts == 0 and "już się zaczęły" in nothing.refusal


def test_what_deleting_a_period_would_take_is_known_before(shop, draft, published):
    from apps.deletions import effects

    assert "Najpierw usuń ten grafik" in effects.of_period(shop["period"]).refusal

    _delete(published, shop["manager"], published=True)
    with_requests(shop)
    arrange(shop)
    taken = effects.of_period(SchedulePeriod.objects.get())

    assert (taken.what, taken.refusal, taken.versions, taken.requests, taken.shifts) == ("period", None, 1, 1, 12)


def test_a_draft_and_an_older_version_are_told_apart(shop, draft):
    from apps.deletions import effects

    arrange(shop)

    assert effects.of_version(draft).what == "version"
    assert effects.of_version(ScheduleVersion.objects.get(number=2)).what == "draft"


# ----------------------------------------------------------------- an account deleted at the very same moment


def test_what_is_written_down_never_holds_the_words_of_a_deleted_account(shop):
    """A period deleted at the very moment a person deletes their account: its copy is made after the rows are gone,
    so what that person wrote is left out even if it was read a moment before."""
    person, asked = with_requests(shop)
    other = TextRequest.objects.create(employee=shop["people"][2], period=shop["period"], text="Chcę soboty")
    rows = [
        {
            "model": "availability.textrequest",
            "pk": str(row.pk),
            "fields": {"employee": str(row.employee_id), "text": row.text},
        }
        for row in (asked, other)
    ]
    user = user_of(person)
    user.deleted_at = timezone.now()
    user.save(update_fields=["deleted_at"])

    assert [row["fields"]["text"] for row in services.without_deleted_accounts(rows)] == ["Chcę soboty"]


@pytest.mark.django_db(transaction=True)
def test_restoring_and_deleting_an_account_at_once_never_bring_the_persons_words_back(shop, draft):
    from tests.conftest import behind
    from tests.test_generation import _ctx

    person, _ = with_requests(shop)
    ctx = _ctx(shop)
    from apps.scheduling.periods import delete_period

    deletion = delete_period(shop["period"], shop["manager"])

    def bring_back():
        services.restore(ctx, deletion.pk)
        return 200

    def forget():
        accounts.delete_account(user_of(person), {})
        return 200

    assert behind(bring_back, forget) == (200, 200)

    assert not TextRequest.objects.filter(employee=person).exists()
    assert not ManagerInstruction.objects.filter(employee=person).exists()
    assert SchedulePeriod.objects.exists()
