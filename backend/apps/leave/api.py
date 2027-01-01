"""Leave: the employee's answer to "czy to urlop?" in "Kiedy mogę", and the manager's tab "Urlopy" (services.py)."""

from datetime import date, datetime, timedelta
from typing import Literal
from uuid import UUID

from django.db.models import Q
from django.utils import timezone
from ninja import Field, Router, Schema
from ninja.errors import HttpError
from ninja.responses import Status

from apps.core.schemas import ErrorOut
from apps.leave import services
from apps.leave.models import LeaveRequest
from apps.leave.schemas import MyLeaveOut, my_leave_out
from apps.staffing.me import employee_context
from apps.tenancy.context import TenantContext, context_for, tenant_context

router = Router(tags=["leave"])

ERRORS = {400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut}


class LeaveIn(Schema):
    company_id: UUID
    # Days already marked "nie mogę" in the calendar; at most a year of them, like the calendar itself.
    days: list[date] = Field(min_length=1, max_length=366)


class ManagerLeaveOut(Schema):
    id: UUID
    status: Literal["pending", "approved", "rejected"]
    employee_id: UUID
    employee_name: str
    # The person's main location, whose managers decide.
    location_name: str
    days: list[date]
    created_at: datetime
    decided_at: datetime | None
    decided_by_name: str
    # A leave of somebody who manages this location: approved without asking, and only they withdraw it.
    own_decision: bool
    # Approved by the location's setting "Automatyczne zatwierdzanie urlopów": nobody decided, `decided_by_name` is "".
    # Not required, like `locations` below: a newer app still reads an older server put back in an emergency.
    auto_approved: bool = False


class AutoLeaveLocationOut(Schema):
    """A location this manager runs and its setting "Automatyczne zatwierdzanie urlopów" (`PATCH /locations/{id}`)."""

    id: UUID
    name: str
    leave_without_approval: bool


class ManagerLeavesOut(Schema):
    # Waiting for a decision, the nearest first.
    pending: list[ManagerLeaveOut]
    # Approved and not over yet, the nearest first.
    approved: list[ManagerLeaveOut]
    # Refused in the last two weeks, newest first.
    rejected: list[ManagerLeaveOut]
    # How many wait (for the badge in the menu).
    waiting: int
    # The locations whose managers these are, by name, for the setting on the same screen.
    locations: list[AutoLeaveLocationOut] = Field(default_factory=list)


def _query(ctx: TenantContext):
    return ctx.qs(LeaveRequest).select_related("employee__membership__user", "employee__home_location", "decided_by")


def _leave_out(leave: LeaveRequest) -> ManagerLeaveOut:
    return ManagerLeaveOut(
        id=leave.pk,
        status=leave.status,
        employee_id=leave.employee_id,
        employee_name=leave.employee.membership.user.full_name or "Pracownik bez imienia",
        location_name=leave.employee.home_location.name,
        days=leave.dates,
        created_at=leave.created_at,
        decided_at=leave.decided_at,
        decided_by_name=leave.decided_by.shown_name if leave.decided_by else "",
        own_decision=services.is_own_decision(leave),
        auto_approved=leave.auto_approved,
    )


@router.post("/me/leaves", response={201: MyLeaveOut, **ERRORS})
def request_my_leave(request, payload: LeaveIn):
    """My "nie mogę" days are leave: they go to the manager's tab "Urlopy" and wait for a decision. In a location I
    manage myself, or one that approves leaves automatically, they are approved at once (`status`)."""
    ctx, profile = employee_context(request, payload.company_id)
    ctx.require_writable()
    return Status(201, my_leave_out(services.request_leave(profile, payload.days, ctx.user)))


@router.post("/leaves/{leave_id}/cancel", response={200: MyLeaveOut, **ERRORS})
def cancel_my_leave(request, leave_id: UUID):
    """Take back my leave, waiting or approved. The days stay "nie mogę" until I change them."""
    ctx, leave = context_for(request, LeaveRequest, leave_id)
    ctx, profile = employee_context(request, ctx.company.pk)
    if leave.employee_id != profile.pk:
        raise HttpError(404, "Nie znaleziono tego urlopu.")
    ctx.require_writable()
    return my_leave_out(services.cancel(leave, ctx.user))


@router.get("/manager/leaves", response={200: ManagerLeavesOut, 403: ErrorOut, 404: ErrorOut})
def manager_leaves(request, company_id: UUID):
    """Leaves of the people whose main location I manage: waiting, approved ahead, and refused in the last two weeks."""
    ctx = tenant_context(request, company_id)
    ctx.require_manager()
    today = timezone.localdate()
    since = timezone.now() - timedelta(days=services.RECENT_DAYS)
    rows = (
        _query(ctx)
        .filter(employee__is_active=True, employee__home_location__in=ctx.managed_locations())
        .filter(
            Q(status__in=LeaveRequest.ACTIVE, last_day__gte=today)
            | Q(status=LeaveRequest.Status.REJECTED, decided_at__gte=since)
        )
        .order_by("first_day", "created_at")
    )
    by_status = {status: [] for status in ("pending", "approved", "rejected")}
    for leave in rows:
        by_status[leave.status].append(_leave_out(leave))
    by_status["rejected"].sort(key=lambda leave: leave.decided_at, reverse=True)
    locations = [
        AutoLeaveLocationOut(id=row.pk, name=row.name, leave_without_approval=row.leave_without_approval)
        for row in ctx.managed_locations().filter(archived_at__isnull=True).order_by("name")
    ]
    return ManagerLeavesOut(**by_status, waiting=len(by_status["pending"]), locations=locations)


def _decide(request, leave_id: UUID, approve: bool) -> ManagerLeaveOut:
    ctx, leave = context_for(request, LeaveRequest, leave_id)
    ctx.require_manager_of(leave.employee.home_location)
    ctx.require_writable()
    services.decide(leave, ctx.user, approve=approve)
    return _leave_out(_query(ctx).get(pk=leave.pk))


@router.post("/leaves/{leave_id}/approve", response={200: ManagerLeaveOut, **ERRORS})
def approve_leave(request, leave_id: UUID):
    """Agree to the leave; the person is told."""
    return _decide(request, leave_id, approve=True)


@router.post("/leaves/{leave_id}/reject", response={200: ManagerLeaveOut, **ERRORS})
def reject_leave(request, leave_id: UUID):
    """Refuse a waiting leave, or take back the approval; the person is told and the days stay "nie mogę"."""
    return _decide(request, leave_id, approve=False)
