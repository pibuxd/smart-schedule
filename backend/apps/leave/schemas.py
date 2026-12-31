"""A leave as its own person sees it (also inside "Kiedy mogę", `GET /me/calendar`)."""

from datetime import date
from typing import Literal
from uuid import UUID

from ninja import Schema

from apps.leave.models import LeaveRequest


class MyLeaveOut(Schema):
    id: UUID
    status: Literal["pending", "approved", "rejected", "cancelled"]
    # In order, not always one after another.
    days: list[date]


def my_leave_out(leave: LeaveRequest) -> MyLeaveOut:
    return MyLeaveOut(id=leave.pk, status=leave.status, days=leave.dates)
