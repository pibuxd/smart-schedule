"""The store reviewers' demo company (`manage.py review_account`, apps/core/review_data.py): sample data only, a
published schedule with the reviewer's own shifts, and a rebuild after the account was deleted in a review."""

from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from apps.accounts.deletion import delete_account
from apps.accounts.models import User
from apps.core import review_data
from apps.marketplace.models import ShiftOffer
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion
from apps.tenancy.models import Company, Membership, Role

pytestmark = pytest.mark.django_db

PHONE = "+48500900100"


@pytest.fixture
def review_login(settings):
    settings.REVIEW_LOGIN_PHONE = "500 900 100"
    settings.REVIEW_LOGIN_CODE = "246810"


def run(*args) -> str:
    out = StringIO()
    call_command("review_account", "--seconds", "3", *args, stdout=out)
    return out.getvalue()


def test_command_builds_a_demo_bakery_with_the_reviewers_shifts(review_login):
    out = run()

    reviewer = User.objects.get(phone_e164=PHONE)
    membership = Membership.objects.get(user=reviewer)
    assert membership.company_id == review_data.REVIEW_COMPANY
    assert membership.role == Role.MANAGER
    published = ScheduleVersion.objects.get(
        period__location__company_id=review_data.REVIEW_COMPANY, status=ScheduleVersion.Status.PUBLISHED
    )
    assert Assignment.objects.filter(shift__version=published, employee__membership=membership).exists()
    # Next month collects availability, and the reviewer has not answered yet.
    later = SchedulePeriod.objects.filter(location__company_id=review_data.REVIEW_COMPANY).order_by("start").last()
    assert later.status == SchedulePeriod.Status.COLLECTING
    assert later.availability_requested_at is not None
    assert ShiftOffer.objects.filter(company_id=review_data.REVIEW_COMPANY).exists()
    assert "Konto recenzenta gotowe" in out
    assert "Phone number: 500900100 (the country is already Poland, +48)" in out
    assert "enter the code 246810" in out


def test_command_refuses_twice_and_rebuilds_after_the_account_was_deleted(review_login):
    run()
    with pytest.raises(CommandError, match="--reset"):
        run()

    # A reviewer tries "Usuń konto": the number is free again and the next login would find no account.
    delete_account(User.objects.get(phone_e164=PHONE), {})
    assert not User.objects.filter(phone_e164=PHONE).exists()

    run("--reset")

    reviewer = User.objects.get(phone_e164=PHONE)
    assert Membership.objects.filter(user=reviewer, company_id=review_data.REVIEW_COMPANY).exists()
    assert Company.objects.filter(pk=review_data.REVIEW_COMPANY).count() == 1


def test_command_needs_the_review_login(settings):
    settings.REVIEW_LOGIN_PHONE = settings.REVIEW_LOGIN_CODE = ""
    with pytest.raises(CommandError, match="REVIEW_LOGIN_PHONE"):
        run()


def test_reviewer_number_of_a_real_company_is_refused(review_login, make_company):
    """A number that already works in a real company would let reviewers in there."""
    company = make_company()["company"]
    user = User.objects.create_user(PHONE)
    Membership.objects.create(company=company, user=user, role=Role.EMPLOYEE)

    with pytest.raises(CommandError, match=r"\+48500900100"):
        run()
    assert not Company.objects.filter(pk=review_data.REVIEW_COMPANY).exists()


def test_delete_removes_only_the_demo(review_login, make_company):
    company = make_company()["company"]
    run()

    out = StringIO()
    call_command("review_account", "--delete", stdout=out)

    assert not Company.objects.filter(pk=review_data.REVIEW_COMPANY).exists()
    assert not User.objects.filter(phone_e164__in=[PHONE, *review_data.PHONES.values()]).exists()
    assert Company.objects.filter(pk=company.pk).exists()
