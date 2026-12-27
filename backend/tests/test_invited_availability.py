"""The manager enters availability for a person who has not accepted the invitation yet (docs/plan.md, 68 and 69)."""

import pytest

from apps.accounts.models import User
from apps.availability.models import AvailabilityDay, AvailabilitySubmission
from apps.notifications.models import Notification
from tests.test_availability_by_manager import bakery, day, put  # noqa: F401  (fixture)
from tests.test_invited_people import PHONE, answer, invite, remove

pytestmark = pytest.mark.django_db


def entered(api, bakery, **fields):  # noqa: F811
    invited = invite(api, bakery, first_name="Ewa", last_name="Lis")
    where = f"/api/periods/{bakery['period'].pk}/availability/{invited['id']}"
    saved = put(api, where, {"days": [day(bakery["start"])], **fields})
    assert saved.status_code == 200, saved.content
    return invited, saved.json()


def test_availability_entered_before_accepting_stays_with_the_person(api, bakery):  # noqa: F811
    invited, saved = entered(api, bakery, complete=True)
    grid = api.get(f"/api/periods/{bakery['period'].pk}/availability").json()["employees"]
    assert next(e for e in grid if e["id"] == invited["id"])["submitted_by_manager"] is True
    assert saved["submitted_at"] and not Notification.objects.filter(kind="availability_set").exists()

    ewa = User.objects.create_user(PHONE)
    assert answer(api, ewa).status_code == 200
    where = f"company_id={bakery['company'].pk}&start={bakery['start']}&end={bakery['end']}"
    calendar = api.get(f"/api/me/calendar?{where}").json()
    assert [d["state"] for d in calendar["days"]] == ["cannot"]
    assert calendar["submitted_by_manager"] is True


def test_it_goes_with_the_invitation(api, bakery):  # noqa: F811
    invited, _ = entered(api, bakery, complete=True)
    assert remove(api, invited, bakery["location"]).status_code in (200, 204)
    assert not AvailabilityDay.objects.filter(employee_id=invited["id"]).exists()
    assert not AvailabilitySubmission.objects.filter(employee_id=invited["id"]).exists()
