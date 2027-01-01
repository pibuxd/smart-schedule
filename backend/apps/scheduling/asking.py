"""Asking people for their availability: "Poproś o dyspozycje" for everyone of a location, or a reminder for those who
have not finished ("Przypomnij", and the same asked for in the manager's chat, docs/plan.md 77)."""

from __future__ import annotations

from collections.abc import Iterable

from django.db import transaction
from django.utils import timezone
from ninja.errors import HttpError

from apps.notifications.services import notify
from apps.scheduling.models import SchedulePeriod
from apps.staffing.models import EmployeeProfile, works_in_q
from apps.tenancy.context import TenantContext

ARRANGED = "Grafik na ten okres jest już ułożony, więc nie można już prosić o dyspozycje."


def people_asked(ctx: TenantContext, period: SchedulePeriod, *, only_missing: bool = False):
    """The active people of the period's location, or only those who have not sent their availability for it."""
    from apps.availability.models import AvailabilitySubmission

    people = ctx.qs(EmployeeProfile).filter(works_in_q(period.location), is_active=True)
    if only_missing:
        done = ctx.qs(AvailabilitySubmission).filter(period=period).values_list("employee_id", flat=True)
        people = people.exclude(pk__in=list(done))
    return people


def ask(
    ctx: TenantContext, period: SchedulePeriod, *, only_missing: bool = False, among: Iterable | None = None
) -> int:
    """An in-app notice with the period and the deadline; how many people it went to (nobody who has not accepted their
    invitation yet: they have nowhere to read it). `among`: only these of them. Nothing is arranged automatically: the
    manager arranges the schedule when the deadline has passed or everyone has answered."""
    from apps.assistant import agreements
    from apps.availability.api import lasting_cannot_left

    with transaction.atomic():
        agreements.lock_location(period.location)
        period = ctx.qs(SchedulePeriod).select_for_update(of=("self",)).select_related("location").get(pk=period.pk)
        if period.status != SchedulePeriod.Status.COLLECTING:
            raise HttpError(409, ARRANGED)
        rows = people_asked(ctx, period, only_missing=only_missing)
        if among is not None:
            rows = rows.filter(pk__in=list(among))
        people = list(rows.values_list("pk", "membership__user_id"))
        agreements.bind_pending(period)
        # A lasting "nie mogę" from an earlier month is not in this period's calendar until the person marks it:
        # those people get a reminder in the same notice (`lasting_cannot`).
        remind = lasting_cannot_left(ctx, period, [pk for pk, _ in people])
        note = {
            "period_id": str(period.pk),
            "location_name": period.location.name,
            "start": period.start.isoformat(),
            "end": period.end.isoformat(),
            "deadline": period.deadline.isoformat(),
        }
        notified = 0
        for flag, payload in ((False, note), (True, {**note, "lasting_cannot": True})):
            users = [user_id for pk, user_id in people if (pk in remind) == flag]
            if users:
                notified += notify(ctx.company.pk, users, "availability_requested", payload)
        period.availability_requested_at = timezone.now()
        period.save(update_fields=["availability_requested_at"])
    return notified
