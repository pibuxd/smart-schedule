"""Asking for leave, deciding about it, and keeping it in step with the calendar (docs/plan.md 86).

Every change takes the person's lock first (`removal.lock_person`), the one saving the calendar takes too.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone
from ninja.errors import HttpError

from apps.leave.models import LeaveRequest
from apps.notifications.services import location_manager_ids, notify
from apps.scheduling.models import SchedulePeriod
from apps.staffing.models import EmployeeProfile
from apps.staffing.removal import lock_person

Status = LeaveRequest.Status

# How long a refused leave stays on the lists.
RECENT_DAYS = 14

ON_LEAVE = "Na te dni masz urlop. Żeby je zmienić, najpierw wycofaj urlop w „Kiedy mogę” albo powiedz kierownikowi."
NOT_MARKED = "Urlop można zgłosić tylko na dni zaznaczone jako „nie mogę”. Sprawdź kalendarz i spróbuj jeszcze raz."
PAST = "Dni, które już minęły, nie da się zgłosić jako urlop."
TAKEN = "Część tych dni jest już zgłoszona jako urlop."
DECIDED = "Ten urlop jest już rozpatrzony albo wycofany."
OVER = "Ten urlop już minął."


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


def release(profile: EmployeeProfile, opened: set[date]) -> None:
    """A manager opened these days in the person's calendar: they are no longer leave. The person learns it from
    the notification about the calendar. The caller holds the person's lock."""
    for leave in _active(profile.company_id, profile.pk).select_for_update():
        left = [day for day in leave.dates if day not in opened]
        if len(left) == len(leave.days):
            continue
        if left:
            leave.set_dates(left)
        else:
            leave.status, leave.decided_at = Status.CANCELLED, timezone.now()
        leave.save()


# ----------------------------------------------------------------------------------------------- the employee


def _payload(leave: LeaveRequest) -> dict:
    return {
        "leave_id": str(leave.pk),
        "days": leave.days,
        "employee_name": leave.employee.membership.user.full_name or "Pracownik",
        "location_name": leave.employee.home_location.name,
    }


def _tell_managers(leave: LeaveRequest, kind: str, user) -> None:
    """The managers of the person's main location decide (a manager who asks for their own leave needs no notice)."""
    managers = set(location_manager_ids(leave.employee.home_location)) - {user.pk}
    notify(leave.company_id, managers, kind, _payload(leave))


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
    """ "Tak, to urlop": the marked days wait for the manager's decision."""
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
    leave.save()
    _tell_managers(leave, "leave_requested", user)
    return leave


@transaction.atomic
def cancel(leave: LeaveRequest, user) -> LeaveRequest:
    """The employee takes the leave back, also an approved one (then the managers learn it). The days stay "nie mogę"
    until the person changes them."""
    leave = _locked(leave)
    if leave.status not in LeaveRequest.ACTIVE:
        raise HttpError(409, DECIDED)
    if leave.last_day < timezone.localdate():
        raise HttpError(409, OVER)
    approved = leave.status == Status.APPROVED
    leave.status, leave.decided_at = Status.CANCELLED, timezone.now()
    leave.save()
    if approved:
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
    if leave.last_day < timezone.localdate():
        raise HttpError(409, OVER)
    withdrawn = leave.status == Status.APPROVED
    leave.status = Status.APPROVED if approve else Status.REJECTED
    leave.decided_by, leave.decided_at = user, timezone.now()
    leave.save()
    if leave.employee.membership.user_id != user.pk:
        kind = "leave_approved" if approve else "leave_rejected"
        notify(leave.company_id, [leave.employee.membership.user_id], kind, {**_payload(leave), "withdrawn": withdrawn})
    return leave
