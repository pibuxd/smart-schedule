"""GET /companies/{id}/changes: "Historia zmian", newest first. Nothing here writes: records are added where the
change is made (`apps.history.services.record`)."""

from datetime import date, datetime, time, timedelta
from typing import Literal
from uuid import UUID

from django.utils import timezone
from ninja import Query, Router, Schema

from apps.core.schemas import ErrorOut
from apps.history import words
from apps.history.models import ChangeRecord
from apps.history.services import visible
from apps.tenancy.context import tenant_context
from apps.tenancy.models import Location

router = Router(tags=["history"])

PAGE = 50


class ChangeLineOut(Schema):
    what: str
    before: str
    after: str


class ChangeRecordOut(Schema):
    id: UUID
    at: datetime
    kind: str
    title: str
    # The location it is about; null: a group of locations or the whole company.
    location_id: UUID | None
    location_name: str
    changes: list[ChangeLineOut]
    by_name: str  # "" when the person deleted their account
    by_role: Literal["owner", "manager", "support", ""]
    via: Literal["screen", "assistant"]


class ChangesOut(Schema):
    items: list[ChangeRecordOut]
    # Send it as `before` to read the older ones; null: that was the last page.
    older_before: datetime | None


@router.get("/companies/{company_id}/changes", response={200: ChangesOut, 403: ErrorOut, 404: ErrorOut})
def company_changes(
    request,
    company_id: UUID,
    location_id: UUID | None = None,
    before: datetime | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(PAGE, ge=1, le=PAGE),
):
    """Who changed the rules, the rates and the schedules, and what they were before. The owner reads the whole
    company, a manager the locations they manage."""
    ctx = tenant_context(request, company_id)
    ctx.require_manager()
    location = None
    if location_id is not None:
        location = ctx.get(Location, pk=location_id)
        ctx.require_manager_of(location)
    rows = visible(ctx, location).select_related("by", "location", "group", "invitation", "employee__membership__user")
    if before is not None:
        rows = rows.filter(at__lt=before)
    if date_from is not None:
        rows = rows.filter(at__gte=_midnight(date_from))
    if date_to is not None:
        rows = rows.filter(at__lt=_midnight(date_to + timedelta(days=1)))
    page = list(rows.order_by("-at", "-pk")[: limit + 1])
    items = page[:limit]
    return ChangesOut(items=[_out(row) for row in items], older_before=items[-1].at if len(page) > limit else None)


def _midnight(day: date) -> datetime:
    return timezone.make_aware(datetime.combine(day, time.min))


def _out(row: ChangeRecord) -> ChangeRecordOut:
    return ChangeRecordOut(
        id=row.pk,
        at=row.at,
        kind=row.kind,
        title=words.title(row),
        location_id=row.location_id,
        location_name=row.location.name if row.location else "",
        changes=row.changes,
        by_name=row.by.shown_name if row.by else "",
        by_role=row.by_role,
        via=row.via,
    )
