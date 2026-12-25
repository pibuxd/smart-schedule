"""The store reviewers' demo company (`manage.py review_account`, apps/core/review_data.py): sample data only, a
published schedule with the reviewer's own shifts, and a rebuild after the account was deleted in a review."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from apps.accounts.deletion import delete_account
from apps.accounts.models import User
from apps.core import review_data
from apps.marketplace.models import ShiftOffer
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion, Shift
from apps.staffing.models import EmployeeProfile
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
    own = Assignment.objects.filter(shift__version=published, employee__membership=membership)
    today = timezone.localdate()
    assert own.filter(shift__date__gte=today).count() >= min(review_data.REVIEWER_SHIFTS, days_left(published))
    # Next month collects availability, and the reviewer has not answered yet.
    later = SchedulePeriod.objects.filter(location__company_id=review_data.REVIEW_COMPANY).order_by("start").last()
    assert later.status == SchedulePeriod.Status.COLLECTING
    assert later.availability_requested_at is not None
    assert ShiftOffer.objects.filter(company_id=review_data.REVIEW_COMPANY).exists()
    assert "Konto recenzenta gotowe" in out
    assert "Phone number: 500900100 (the country is already Poland, +48)" in out
    assert "enter the code 246810" in out


def days_left(version: ScheduleVersion) -> int:
    return (version.period.end - timezone.localdate()).days + 1


def test_the_reviewer_gets_own_shifts_when_the_generator_leaves_them_out(review_login, monkeypatch):
    # With little time (a busy server, CI) the generator may give the reviewer nothing; build() then puts them on
    # seller places from today on, through the manager's own edit, before publishing.
    original = review_data.reviewer_shifts

    def left_out(version, reviewer, **kwargs):
        Assignment.objects.filter(shift__version=version, employee__membership__user=reviewer).update(employee=None)
        return original(version, reviewer, **kwargs)

    monkeypatch.setattr(review_data, "reviewer_shifts", left_out)
    out = run()

    published = ScheduleVersion.objects.get(
        period__location__company_id=review_data.REVIEW_COMPANY, status=ScheduleVersion.Status.PUBLISHED
    )
    own = Assignment.objects.filter(shift__version=published, employee__membership__user__phone_e164=PHONE)
    expected = min(review_data.REVIEWER_SHIFTS, days_left(published))
    assert own.count() == own.filter(shift__date__gte=timezone.localdate()).count() == expected
    own = list(own.select_related("shift"))
    assert len({a.shift.date for a in own}) == expected  # one a day
    # Only a shift of today that has started is pinned: arranging again must not undo what happened.
    assert all(a.manual and a.pinned == (a.shift.start_at <= timezone.now()) for a in own)
    assert f"recenzentowi dopisano zmiany: {expected}" in out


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


def test_reviewer_number_of_the_team_is_refused(review_login):
    """The public code would open the admin panel, or every company."""
    User.objects.create_user(PHONE, is_staff=True, is_superuser=True)

    with pytest.raises(CommandError, match=r"\+48500900100"):
        run()
    assert not Company.objects.filter(pk=review_data.REVIEW_COMPANY).exists()


def test_a_refused_reset_keeps_the_demo(review_login, make_company):
    review_data.create_base(PHONE)
    reviewer = User.objects.get(phone_e164=PHONE)
    Membership.objects.create(company=make_company()["company"], user=reviewer, role=Role.OWNER)

    with pytest.raises(CommandError, match=r"\+48500900100"):
        run("--reset")

    assert Membership.objects.filter(user=reviewer, company_id=review_data.REVIEW_COMPANY).exists()


def test_delete_keeps_the_accounts_of_real_people(review_login, api):
    """The Grafikomat team looks into the demo (a hidden membership), and reviewers invite their own numbers."""
    built = review_data.create_base(PHONE)
    team = User.objects.create_user("+48601700871", is_support=True, is_staff=True, is_superuser=True)
    assert api.login(team).get(f"/api/manager/overview?company_id={review_data.REVIEW_COMPANY}").status_code == 200
    invited = User.objects.create_user("+48601700872")
    Membership.objects.create(company_id=review_data.REVIEW_COMPANY, user=invited, role=Role.EMPLOYEE)
    version = ScheduleVersion.objects.create(period=built.published, number=1)
    own = EmployeeProfile.objects.get(membership__user=built.reviewer)
    start = timezone.now()
    shift = Shift.objects.create(
        version=version,
        location=own.home_location,
        position=own.positions.get(),
        date=timezone.localdate(),
        start_at=start,
        end_at=start + timedelta(hours=8),
    )
    Assignment.objects.create(shift=shift, employee=own)
    delete_account(built.reviewer, {})  # "Usuń konto" in the demo leaves "Osoba usunięta" with its shifts
    assert User.objects.filter(deleted_at__isnull=False).exists()

    review_data.delete(PHONE)

    assert set(User.objects.all()) == {team, invited}


def test_delete_removes_only_the_demo(review_login, make_company):
    company = make_company()["company"]
    run()

    out = StringIO()
    call_command("review_account", "--delete", stdout=out)

    assert not Company.objects.filter(pk=review_data.REVIEW_COMPANY).exists()
    assert not User.objects.filter(phone_e164__in=[PHONE, *review_data.PHONES.values()]).exists()
    assert Company.objects.filter(pk=company.pk).exists()
