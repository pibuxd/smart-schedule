# ruff: noqa: F811  (fixtures are imported from the other test modules)
"""Two people (or a person and the worker) changing one schedule in the same second: whoever comes second waits and
then gets a clear answer. Nothing is lost, and nothing ends in a deadlock (a 500 for the user)."""

import threading
import time as clock
from datetime import time

import pytest
from django.db import connection
from ninja.errors import HttpError

from apps.marketplace import services
from apps.notifications.models import Notification
from apps.scheduling import editing, generation
from apps.scheduling.generation import request_generation, run_generation
from apps.scheduling.models import AssignmentEvent, ScheduleVersion
from apps.staffing import removal
from apps.staffing.models import EmployeeProfile
from apps.worktime import services as worktime
from apps.worktime.models import HoursChange
from tests.conftest import behind
from tests.test_generation import FAST, MON, _ctx, shop  # noqa: F401  (fixture)
from tests.test_marketplace import market  # noqa: F401  (fixture)
from tests.test_schedule_editing import draft, free_person, shift_of  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db(transaction=True)

# How long the first one waits inside its transaction, so that the second one gets in its way.
HOLD_S = 0.3


def at_once(first, second) -> tuple:
    """Run both in threads; what each returned, or the status of its HttpError. Any other error fails the test."""
    results: dict = {}

    def run(name, job):
        try:
            results[name] = job()
        except HttpError as error:
            results[name] = error.status_code
        except Exception as error:
            results[name] = error
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=item) for item in (("first", first), ("second", second))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    for result in results.values():
        if isinstance(result, Exception):
            raise result
    return results["first"], results["second"]


def hold(monkeypatch, where, name, *, before=False) -> threading.Event:
    """The first call of `where.name` keeps its transaction open for a moment (after the call, or `before` it).
    The event tells the other person that this is happening now."""
    reached, real = threading.Event(), getattr(where, name)

    def held(*args, **kwargs):
        if reached.is_set():
            return real(*args, **kwargs)
        result = None if before else real(*args, **kwargs)
        reached.set()
        clock.sleep(HOLD_S)
        return real(*args, **kwargs) if before else result

    monkeypatch.setattr(where, name, held)
    return reached


def test_an_edit_does_not_slip_into_a_version_that_is_being_published(shop, draft, monkeypatch):
    recorded = hold(monkeypatch, editing, "_record_history")
    row, free = shift_of(draft, MON), free_person(shop, draft, MON)

    def edit():
        assert recorded.wait(20)
        return editing.apply_changes(draft, {str(row.shift_id): str(free.pk)}, shop["manager"])

    published, refused = at_once(lambda: editing.publish(draft, shop["manager"]).status, edit)

    assert (published, refused) == ("published", 409)
    row.refresh_from_db()
    event = AssignmentEvent.objects.get(slot_key=row.shift.slot_key)
    assert row.employee_id == event.to_employee_id != free.pk


def test_the_managers_change_never_lands_in_the_version_just_replaced(shop, draft, monkeypatch):
    old = editing.publish(draft, shop["manager"])
    correction = editing.start_draft(old, shop["manager"])
    late = hold(monkeypatch, editing, "_notify_published")
    row, free = shift_of(old, MON), free_person(shop, old, MON)

    def reassign():
        assert late.wait(20)
        return services.manager_reassign(row, free, shop["manager"])

    published, refused = at_once(lambda: editing.publish(correction, shop["manager"]).status, reassign)

    # "Ta osoba ma zmianę" while the schedule everyone sees still has somebody else would be a lie.
    assert (published, refused) == ("published", 409)
    assert not Notification.objects.filter(kind="shift_assigned").exists()


def test_cancelling_an_offer_while_the_manager_approves_it(market, monkeypatch):
    offer, *_ = services.offer_shift(market["row"], market["giver"])
    claim = services.claim_offer(offer, market["free"])
    approving = hold(monkeypatch, services, "offer_query", before=True)

    def cancel():
        assert approving.wait(20)
        return services.cancel_offer(offer, market["giver"])

    approved, refused = at_once(lambda: services.approve_claim(claim, market["manager"]).status, cancel)

    assert (approved, refused) == ("approved", 409)


def test_a_volunteer_while_the_schedule_is_published_again(market, monkeypatch):
    offer, *_ = services.offer_shift(market["row"], market["giver"])
    correction = editing.start_draft(market["version"], market["manager"])
    publishing = hold(monkeypatch, editing, "_record_history")
    hold(monkeypatch, services, "check_people")

    def claim():
        assert publishing.wait(20)
        return services.claim_offer(offer, market["free"]).status

    published, claimed = at_once(lambda: editing.publish(correction, market["manager"]).status, claim)

    assert (published, claimed) == ("published", "pending")
    offer.refresh_from_db()
    assert offer.assignment.shift.version_id == correction.pk  # the volunteer waits in the new version


def test_publishing_while_the_result_of_arranging_is_saved(shop, draft, monkeypatch):
    run = request_generation(_ctx(shop), [shop["period"]])[0]
    saving = hold(monkeypatch, generation.ScheduleVersion.objects, "create")

    def publish():
        assert saving.wait(30)
        return editing.publish(draft, shop["manager"])

    arranged, refused = at_once(lambda: run_generation(run.pk, **FAST).status, publish)

    assert (arranged, refused) == ("succeeded", 409)  # the draft on the screen is no longer the newest one
    assert list(ScheduleVersion.objects.order_by("number").values_list("status", flat=True)) == ["superseded", "draft"]


def test_a_shift_handed_over_while_the_month_is_arranged_again_is_not_lost(market):
    slot, taken = market["row"].shift.slot_key, []

    def handed_over_meanwhile() -> bool:  # asked when the problem is built and the search begins
        if not taken:
            taken.append(services.manager_reassign(market["row"], market["free"], market["manager"]))
        return False

    first = request_generation(_ctx(market), [market["period"]])[0]
    first = run_generation(first.pk, **FAST, should_stop=handed_over_meanwhile)

    assert (first.status, first.error) == ("failed", generation.CHANGED_MEANWHILE)
    assert ScheduleVersion.objects.get() == market["version"]  # no draft that would give the shift back

    again = run_generation(request_generation(_ctx(market), [market["period"]])[0].pk, **FAST)

    assert again.status == "succeeded", again.error
    assert again.versions.get().shifts.get(slot_key=slot).assignment.employee == market["free"]


def test_deleting_a_draft_twice_is_not_a_crash(api, shop, draft, monkeypatch):
    real = editing.lock_period

    def deleted_meanwhile(version):  # the first click finished while the second one waited for the lock
        ScheduleVersion.objects.filter(pk=version.pk).delete()
        real(version)

    monkeypatch.setattr(editing, "lock_period", deleted_meanwhile)
    api.login(shop["manager"])

    again = api.client.delete(f"/api/versions/{draft.pk}")

    assert again.status_code == 404 and again.json()["detail"] == "Tej wersji grafiku już nie ma."


def test_the_managers_hours_while_the_shift_goes_to_someone_else(market, monkeypatch):
    moving = hold(monkeypatch, services, "_lock_period")

    def hours():
        assert moving.wait(20)
        giver = market["giver"].pk
        return worktime.set_hours(market["row"], time(6), time(12), "", market["manager"], employee_id=giver)

    def reassign():
        return services.manager_reassign(market["row"], market["free"], market["manager"]).employee_id

    taker, refused = at_once(reassign, hours)

    assert taker == market["free"].pk
    # The hours were for the person who had the shift when the manager opened it.
    assert refused == 409 and not HoursChange.objects.exists()


def leaves_main_location(market):
    """The free seller also works in the other location, which becomes their main one once they leave this one."""
    person = market["free"]
    person.extra_locations.add(market["other"])
    return lambda: removal.remove_from_location(EmployeeProfile.objects.get(pk=person.pk), market["location"])


def test_approving_someone_who_is_leaving_the_location(market):
    offer, *_ = services.offer_shift(market["row"], market["giver"])
    claim = services.claim_offer(offer, market["free"])

    _, refused = behind(leaves_main_location(market), lambda: services.approve_claim(claim, market["manager"]))

    assert refused == 409  # they no longer have the position; the person still exists, so no crash


def test_the_managers_choice_of_someone_who_is_leaving_the_location(market):
    def reassign():
        return services.manager_reassign(market["row"], market["free"], market["manager"], force=True).employee_id

    _, taker = behind(leaves_main_location(market), reassign)

    assert taker == market["free"].pk  # still in the company, and the manager may overrule the position
