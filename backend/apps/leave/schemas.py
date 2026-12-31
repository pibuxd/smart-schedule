"""A leave as its own person sees it (also inside "Kiedy mogę", `GET /me/calendar`)."""

from datetime import date
from typing import Literal
from uuid import UUID

from ninja import Schema

from apps.leave.models import LeaveRequest
from apps.leave.services import is_own_decision


class MyLeaveOut(Schema):
    id: UUID
    status: Literal["pending", "approved", "rejected", "cancelled"]
    # In order, not always one after another.
    days: list[date]
    # I manage my own location, so I decided it myself.
    own_decision: bool = False


def my_leave_out(leave: LeaveRequest) -> MyLeaveOut:
    return MyLeaveOut(id=leave.pk, status=leave.status, days=leave.dates, own_decision=is_own_decision(leave))
