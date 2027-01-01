"""The list "Usunięte" and "Przywróć" (docs/plan.md, section 87): what was deleted in the company during the last
24 hours and can come back, and who deleted and restored what before."""

from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from django.utils import timezone
from ninja import Router, Schema

from apps.core.schemas import ErrorOut
from apps.deletions import services
from apps.deletions.kinds import KINDS
from apps.deletions.models import Deletion
from apps.tenancy.context import context_for, tenant_context

router = Router(tags=["deletions"])

# How far back the list shows what was restored or can no longer be.
EARLIER_DAYS = 30
EARLIER_ROWS = 50


class DeletionOut(Schema):
    id: UUID
    # What it is, e.g. "schedule", "period", "position_rate".
    kind: str
    # One line in Polish, e.g. "Szkic grafiku na 1.01.2027 – 31.01.2027 (wersja 2)".
    title: str
    location_id: UUID | None
    location_name: str
    # Deleted on a screen, or by the assistant's plan that the person approved.
    via: Literal["screen", "assistant"]
    deleted_by_name: str
    deleted_at: datetime
    # Until when it can be restored.
    expires_at: datetime
    can_restore: bool
    restored_at: datetime | None
    restored_by_name: str


class DeletionsOut(Schema):
    # What can still be restored, newest first.
    waiting: list[DeletionOut]
    # Restored, or deleted more than 24 hours ago: the last 30 days, newest first.
    earlier: list[DeletionOut]


class RestoredOut(Schema):
    deletion: DeletionOut
    # What did not come back, in sentences for the person (a place that somebody else has taken since).
    notes: list[str]


def _deletion_out(row: Deletion, now: datetime) -> DeletionOut:
    return DeletionOut(
        id=row.pk,
        kind=row.kind,
        title=KINDS[row.kind].title(row),
        location_id=row.location_id,
        location_name=row.location.name if row.location else "",
        via=row.via,
        deleted_by_name=row.deleted_by.shown_name if row.deleted_by else "",
        deleted_at=row.deleted_at,
        expires_at=row.expires_at,
        can_restore=row.restorable(now),
        restored_at=row.restored_at,
        restored_by_name=row.restored_by.shown_name if row.restored_by else "",
    )


@router.get("/companies/{company_id}/deletions", response={200: DeletionsOut, 403: ErrorOut, 404: ErrorOut})
def deletions(request, company_id: UUID):
    """What I may restore: everything in the company for the owner, the things of their locations for a manager."""
    ctx = tenant_context(request, company_id)
    ctx.require_manager()
    now = timezone.now()
    recent = services.visible(ctx).filter(deleted_at__gte=now - timedelta(days=EARLIER_DAYS))
    rows = [_deletion_out(row, now) for row in recent]
    return DeletionsOut(
        waiting=[row for row in rows if row.can_restore],
        earlier=[row for row in rows if not row.can_restore][:EARLIER_ROWS],
    )


@router.post(
    "/deletions/{deletion_id}/restore",
    response={200: RestoredOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def restore_deletion(request, deletion_id: UUID):
    """ "Cofnij" / "Przywróć": the deleted thing comes back as it was, with everything that went with it. Refused (409)
    after 24 hours, and when something newer is in its place: a new schedule of the period, a period on the same days,
    another rate from the same day. Nothing ever comes back half."""
    ctx, row = context_for(request, Deletion, deletion_id)
    ctx.require_manager()
    ctx.require_writable()
    restored, notes = services.restore(ctx, row.pk)
    restored = services.visible(ctx).get(pk=restored.pk)
    return RestoredOut(deletion=_deletion_out(restored, timezone.now()), notes=notes)
