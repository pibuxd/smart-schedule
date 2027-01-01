"""Shapes other apps add to their shifts: the hours from before a change and a report waiting for the manager."""

from __future__ import annotations

from uuid import UUID
from zoneinfo import ZoneInfo

from ninja import Schema

from apps.scheduling.models import Shift
from apps.worktime.models import HoursChange
from apps.worktime.services import Worked, difference_minutes, hours_between, local_time


class ChangedFromOut(Schema):
    """What the schedule said before the hours of this shift were changed (approved overtime, a shorter shift)."""

    start_time: str  # local wall-clock time, e.g. "06:00"
    end_time: str
    # Minutes more (+) or less (−) than that.
    difference_minutes: int
    by_manager: bool


class WaitingHoursOut(Schema):
    """A report of other hours waiting for the manager."""

    id: UUID
    start_time: str
    end_time: str
    hours: float
    difference_minutes: int
    reason: str


def changed_from(worked: Worked | None, shift: Shift) -> ChangedFromOut | None:
    """None when the shift has its planned hours."""
    change = worked.change if worked else None
    if change is None or (change.planned_start_at, change.planned_end_at) == (change.start_at, change.end_at):
        return None
    tz = ZoneInfo(shift.location.timezone)
    return ChangedFromOut(
        start_time=local_time(change.planned_start_at, tz),
        end_time=local_time(change.planned_end_at, tz),
        difference_minutes=difference_minutes(change),
        by_manager=change.by_manager,
    )


def report_out(change: HoursChange | None, shift: Shift) -> WaitingHoursOut | None:
    if change is None:
        return None
    tz = ZoneInfo(shift.location.timezone)
    return WaitingHoursOut(
        id=change.pk,
        start_time=local_time(change.start_at, tz),
        end_time=local_time(change.end_at, tz),
        hours=hours_between(change.start_at, change.end_at),
        difference_minutes=difference_minutes(change),
        reason=change.reason,
    )
