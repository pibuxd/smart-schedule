"""Asking for leave, deciding about it, and keeping it in step with the calendar (docs/plan.md 86).

Every change takes the person's lock first (`removal.lock_person`), the one saving the calendar takes too.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from ninja.errors import HttpError

from apps.leave.models import LeaveRequest
from apps.notifications.services import location_manager_ids, notify
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion
from apps.staffing.models import EmployeeProfile
from apps.staffing.removal import lock_person
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location, Role

Status = LeaveRequest.Status

# How long a refused leave stays on the lists.
RECENT_DAYS = 14

ON_LEAVE = "Na te dni masz urlop. Żeby je zmienić, najpierw wycofaj urlop w „Kiedy mogę” albo powiedz kierownikowi."
NOT_YOURS = (
    "Część tych dni to urlop, o którym nie decydujesz. Zmieni je ta osoba, gdy wycofa urlop, albo kierownik, który "
    "o nim decyduje."
)
NOT_MARKED = "Urlop można zgłosić tylko na dni zaznaczone jako „nie mogę”. Sprawdź kalendarz i spróbuj jeszcze raz."
PAST = "Dni, które już minęły, nie da się zgłosić jako urlop."
TAKEN = "Część tych dni jest już zgłoszona jako urlop."
DECIDED = "Ten urlop jest już rozpatrzony albo wycofany."
OVER = "Ten urlop już minął."
OWN = "To urlop kierownika, o którym decyduje on sam. Wycofać go może tylko w „Kiedy mogę”."

# Why a leave waits for the manager although the location approves them by itself (`why_it_waits`).
ON_SHIFT, REFUSED_BEFORE = "shift", "refused"


def _active(company_id, employee_id):
    return LeaveRequest.objects.for_company(company_id).filter(
        employee_id=employee_id, status__in=LeaveRequest.ACTIVE, last_day__gte=timezone.localdate()
    )


def leave_days(profile: EmployeeProfile) -> set[date]:
    """Days of the person's waiting and approved leaves."""
    return {day for leave in _active(profile.company_id, profile.pk) for day in leave.dates}


def shown_to_employee(profile: EmployeeProfile) -> list[LeaveRequest]:
    """The person's leaves that are not over: waiting, approved, and refused lately."""
    rows = LeaveRequest.objects.for_company(profile.company_id).filter(
        employee=profile, last_day__gte=timezone.localdate()
    )
    since = timezone.now() - timedelta(days=RECENT_DAYS)
    return list(rows.exclude(status=Status.CANCELLED).exclude(status=Status.REJECTED, decided_at__lt=since))


def askable_days(profile: EmployeeProfile, start: date, end: date, closed: set[date]) -> list[date]:
    """Days on which "nie mogę" brings the question "czy to urlop?": the ones no location of the person has asked
    availability for yet ("Poproś o dyspozycje"), open in the calendar (`closed`: the ones that are not) and not
    already leave. A period that is only opened, with nobody asked, does not count as a request."""
    asked = SchedulePeriod.objects.for_company(profile.company_id).filter(
        location__in=profile.location_ids(), availability_requested_at__isnull=False, start__lte=end, end__gte=start
    )
    spans = list(asked.values_list("start", "end"))
    off = closed | leave_days(profile)
    days = (start + timedelta(days=i) for i in range((end - start).days + 1))
    return [day for day in days if day not in off and not any(first <= day <= last for first, last in spans)]


# --------------------------------------------------------------------------------- in step with the calendar


def guard(profile: EmployeeProfile, changed: Iterable[date]) -> None:
    """The employee opens days (anything else than "nie mogę"): not the ones of a leave, which they withdraw first.
    A stray finger must not take back what the manager agreed to. The caller holds the person's lock."""
    if leave_days(profile).intersection(changed):
        raise HttpError(409, ON_LEAVE)


def days_not_mine(ctx: TenantContext, profile: EmployeeProfile) -> set[date]:
    """Leave days this manager cannot open in the person's calendar, because they do not decide about the leave: they
    manage only another location of the person, or it is a manager's own leave (`is_own_decision`)."""
    if profile.membership.user_id == ctx.user.pk and needs_no_approval(profile):
        return set()
    decides = ctx.managed_locations().filter(pk=profile.home_location_id).exists()
    rows = _active(profile.company_id, profile.pk).select_related("employee__membership")
    return {day for leave in rows if not decides or is_own_decision(leave) for day in leave.dates}


def release(profile: EmployeeProfile, opened: set[date], user) -> None:
    """A manager who decides about the person's leave (`days_not_mine` stops the others) opened these days in their
    calendar: they are no longer leave. The person learns it from the notification about the calendar, and a manager
    who had approved the leave from one of their own. The caller holds the person's lock."""
    for leave in _active(profile.company_id, profile.pk).select_for_update():
        left = [day for day in leave.dates if day not in opened]
        if len(left) == len(leave.days):
            continue
        if leave.status == Status.APPROVED and leave.decided_by_id not in (user.pk, profile.membership.user_id):
            deciders = {leave.decided_by_id} & set(location_manager_ids(profile.home_location))
            gone = [day.isoformat() for day in leave.dates if day in opened]
            notify(leave.company_id, deciders, "leave_cancelled", {**_payload(leave), "days": gone, "opened": True})
        if left:
            leave.set_dates(left)
        else:
            leave.status, leave.decided_at = Status.CANCELLED, timezone.now()
        leave.save()


# ------------------------------------------------------------------------------------------- a manager's own leave


def needs_no_approval(profile: EmployeeProfile) -> bool:
    """The person manages their own main location (an owner manages all), so their leave is approved at once. A manager
    of another location only asks like anybody else."""
    membership = profile.membership
    if membership.role == Role.OWNER:
        return True
    return membership.role == Role.MANAGER and membership.locations.filter(pk=profile.home_location_id).exists()


def is_own_decision(leave: LeaveRequest) -> bool:
    """Approved by the very person, who still manages the location: nobody else takes it back."""
    if leave.status != Status.APPROVED or leave.decided_by_id != leave.employee.membership.user_id:
        return False
    return needs_no_approval(leave.employee)


# ---------------------------------------------------------------------- "Automatyczne zatwierdzanie urlopów"


def why_it_waits(profile: EmployeeProfile, days: Iterable[date]) -> str:
    """What a manager has to look at before this leave, also in a location that approves leaves by itself; "" when
    there is nothing:
    - the person has a shift on one of the days, in a published schedule or a draft of any location (no schedule
      changes by a leave, so somebody has to find a replacement),
    - a manager has refused the person a leave on one of the days, or taken an approval back."""
    days = set(days)
    if not days:
        return ""
    shifts = Assignment.objects.for_company(profile.company_id).filter(
        Q(shift__version__status=ScheduleVersion.Status.PUBLISHED) | Q(shift__version__published_at=None),
        employee=profile,
        shift__date__in=days,
    )
    if shifts.exists():
        return ON_SHIFT
    refused = LeaveRequest.objects.for_company(profile.company_id).filter(
        employee=profile, status=Status.REJECTED, first_day__lte=max(days), last_day__gte=min(days)
    )
    return REFUSED_BEFORE if any(days.intersection(leave.dates) for leave in refused) else ""


def needs_approval(profile: EmployeeProfile, days: Iterable[date]) -> bool:
    """Whether a leave on these days would wait for a manager: what the screens say before the person asks."""
    if needs_no_approval(profile):
        return False
    return not profile.home_location.leave_without_approval or bool(why_it_waits(profile, days))


# ----------------------------------------------------------------------------------------------- the employee


def _payload(leave: LeaveRequest) -> dict:
    return {
        "leave_id": str(leave.pk),
        "days": leave.days,
        "employee_name": leave.employee.membership.user.full_name or "Pracownik",
        "location_name": leave.employee.home_location.name,
    }


def _tell_managers(leave: LeaveRequest, kind: str, user, **more) -> None:
    """The managers of the person's main location decide (a manager who asks for their own leave needs no notice)."""
    managers = set(location_manager_ids(leave.employee.home_location)) - {user.pk}
    notify(leave.company_id, managers, kind, {**_payload(leave), **more})


def tell_new_managers(profile: EmployeeProfile, before: Location) -> None:
    """The person's main location changed from `before`: whoever decides now, and did not until now, learns about the
    leaves that wait. The caller holds the person's lock."""
    managers = set(location_manager_ids(profile.home_location)) - set(location_manager_ids(before))
    for leave in _active(profile.company_id, profile.pk).filter(status=Status.PENDING):
        leave.employee = profile
        notify(leave.company_id, managers - {profile.membership.user_id}, "leave_requested", _payload(leave))


def _locked(leave: LeaveRequest) -> LeaveRequest:
    """The leave as it is now, with the person locked before it."""
    lock_person(leave.employee)
    return (
        LeaveRequest.objects.for_company(leave.company_id)
        .select_for_update(of=("self",))
        .select_related("employee__membership__user", "employee__home_location")
        .get(pk=leave.pk)
    )


@transaction.atomic
def request_leave(profile: EmployeeProfile, days: Iterable[date], user) -> LeaveRequest:
    """ "Tak, to urlop": the marked days wait for the manager's decision. Two leaves are approved at once: a manager's
    own, which only shows in "Urlopy", and one in a location with "Automatyczne zatwierdzanie urlopów", which its
    managers hear of (when `why_it_waits` finds something, it waits for them like any other)."""
    from apps.availability.models import AvailabilityDay, AvailabilityState

    lock_person(profile)
    wanted = set(days)
    if min(wanted) < timezone.localdate():
        raise HttpError(409, PAST)
    marked = AvailabilityDay.objects.for_company(profile.company_id).filter(
        employee=profile, date__in=wanted, state=AvailabilityState.CANNOT
    )
    if set(marked.values_list("date", flat=True)) != wanted:
        raise HttpError(409, NOT_MARKED)
    if leave_days(profile) & wanted:
        raise HttpError(409, TAKEN)
    leave = LeaveRequest(company_id=profile.company_id, employee=profile)
    leave.set_dates(wanted)
    if needs_no_approval(profile):
        leave.status, leave.decided_by, leave.decided_at = Status.APPROVED, user, timezone.now()
        leave.save()
        return leave
    automatic = profile.home_location.leave_without_approval
    waits = why_it_waits(profile, wanted) if automatic else ""
    if automatic and not waits:
        leave.status, leave.auto_approved, leave.decided_at = Status.APPROVED, True, timezone.now()
        leave.save()
        _tell_managers(leave, "leave_auto_approved", user)
        return leave
    leave.save()
    _tell_managers(leave, "leave_requested", user, waits=waits)
    return leave


@transaction.atomic
def cancel(leave: LeaveRequest, user) -> LeaveRequest:
    """The employee takes the leave back, also an approved one (then the managers learn it, unless the person
    decided alone). The days stay "nie mogę" until the person changes them."""
    leave = _locked(leave)
    if leave.status not in LeaveRequest.ACTIVE:
        raise HttpError(409, DECIDED)
    if leave.last_day < timezone.localdate():
        raise HttpError(409, OVER)
    tell = leave.status == Status.APPROVED and not is_own_decision(leave)
    leave.status, leave.decided_at = Status.CANCELLED, timezone.now()
    leave.save()
    if tell:
        _tell_managers(leave, "leave_cancelled", user)
    return leave


# ------------------------------------------------------------------------------------------------ the manager


@transaction.atomic
def decide(leave: LeaveRequest, user, *, approve: bool) -> LeaveRequest:
    """Approve or refuse a waiting leave, or take back an approval. No schedule and no calendar changes by it: the
    days are "nie mogę" either way, and only the person (or the manager, by hand) opens them."""
    leave = _locked(leave)
    if leave.status != Status.PENDING and (approve or leave.status != Status.APPROVED):
        raise HttpError(409, DECIDED)
    if is_own_decision(leave):
        raise HttpError(409, OWN)
    if leave.last_day < timezone.localdate():
        raise HttpError(409, OVER)
    withdrawn = leave.status == Status.APPROVED
    leave.status = Status.APPROVED if approve else Status.REJECTED
    leave.decided_by, leave.decided_at, leave.auto_approved = user, timezone.now(), False
    leave.save()
    if leave.employee.membership.user_id != user.pk:
        kind = "leave_approved" if approve else "leave_rejected"
        notify(leave.company_id, [leave.employee.membership.user_id], kind, {**_payload(leave), "withdrawn": withdrawn})
    return leave
