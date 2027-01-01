"""The person's in-app notifications in one company (also for managers)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from django.utils import timezone
from ninja import Field, Router, Schema
from ninja.errors import HttpError
from ninja.responses import Status

from apps.core.schemas import ErrorOut
from apps.notifications import push
from apps.notifications.models import Notification
from apps.notifications.services import (
    LINKS,
    first_day_set,
    month_to_open,
    notification_path,
    notification_text,
)
from apps.scheduling.models import SchedulePeriod
from apps.tenancy.context import context_for, tenant_context

router = Router(tags=["notifications"])

# The newest notifications shown on the screen.
LIMIT = 50

Link = Literal["schedule", "availability", "offers", "hours", "leaves", "changes", "none"]


class NotificationOut(Schema):
    id: UUID
    kind: str
    text: str
    # Which screen the notification is about.
    link: Link
    # The month the screen should open on ("2026-12"), for a request for availability or a manager's change of it:
    # "Kiedy mogę" shows one month, and it may be about a later one than today's.
    month: str | None = None
    # What a tap opens, as from the push: "/grafik?oferta=…", "/kierownik/lokal/…/grafik?okres=…". More exact than
    # `link` and `month`; None when there is nothing to open.
    path: str | None = None
    created_at: datetime
    read: bool


class NotificationsOut(Schema):
    notifications: list[NotificationOut]
    unread: int


class PushDeviceIn(Schema):
    platform: Literal["ios", "android"]
    # APNs device token (iOS) or Firebase registration token (Android), as the app got it.
    token: str = Field(min_length=16, max_length=512, pattern=r"^[A-Za-z0-9_:\-]+$")


class MarkReadIn(Schema):
    company_id: UUID
    # Left out: all of my notifications in this company.
    ids: list[UUID] | None = Field(default=None, max_length=200)


@router.get("/me/notifications", response={200: NotificationsOut, 404: ErrorOut})
def my_notifications(request, company_id: UUID):
    """My newest notifications, newest first, and how many I have not seen. Works in read-only mode."""
    ctx = tenant_context(request, company_id)
    mine = ctx.qs(Notification).filter(user=ctx.user)
    rows = list(mine.order_by("-created_at")[:LIMIT])
    # A request for availability of a period that is already being arranged asks for what cannot be done any more.
    asked = {str(n.payload.get("period_id")) for n in rows if n.kind == "availability_requested" and n.payload}
    statuses = {
        str(pk): status
        for pk, status in ctx.qs(SchedulePeriod).filter(pk__in=_uuids(asked)).values_list("pk", "status")
    }
    result = []
    for n in rows:
        payload, link, month = n.payload or {}, LINKS.get(n.kind, "none"), None
        if n.kind == "availability_requested":
            status = statuses.get(str(payload.get("period_id")))
            if status is not None and status != SchedulePeriod.Status.COLLECTING:
                published = status == SchedulePeriod.Status.PUBLISHED
                payload = {**payload, "closed": "published" if published else "arranging"}
                link = "schedule" if published else "none"
            else:
                month = month_to_open(payload.get("start"))
        elif n.kind in ("availability_set", "leave_approved", "leave_rejected"):
            month = month_to_open(first_day_set(payload))
        result.append(
            NotificationOut(
                id=n.pk,
                kind=n.kind,
                text=notification_text(n.kind, payload),
                link=link,
                month=month,
                path=notification_path(n.kind, payload),
                created_at=n.created_at,
                read=n.read_at is not None,
            )
        )
    # Only what the list shows: older ones could never be marked as seen, so the badge would stay for good.
    return NotificationsOut(notifications=result, unread=sum(not n.read for n in result))


def _uuids(values: set[str]) -> list[UUID]:
    result = []
    for value in values:
        try:
            result.append(UUID(value))
        except ValueError:
            continue
    return result


@router.post("/me/notifications/read", response={204: None, 404: ErrorOut})
def mark_notifications_read(request, payload: MarkReadIn):
    """Mark my notifications as seen (not company data, so allowed in read-only mode too)."""
    ctx = tenant_context(request, payload.company_id)
    rows = ctx.qs(Notification).filter(user=ctx.user, read_at__isnull=True)
    if payload.ids is not None:
        rows = rows.filter(pk__in=payload.ids)
    rows.update(read_at=timezone.now())
    return Status(204, None)


@router.delete("/me/notifications/{notification_id}", response={204: None, 404: ErrorOut})
def dismiss_notification(request, notification_id: UUID):
    """Remove one of my notifications for good (the "X" on it). Allowed in read-only mode, like marking as seen."""
    ctx, notification = context_for(request, Notification, notification_id)
    if notification.user_id != ctx.user.pk:
        raise HttpError(404, "Nie znaleziono.")
    notification.delete()
    return Status(204, None)


@router.delete("/me/notifications", response={204: None, 404: ErrorOut})
def dismiss_all_notifications(request, company_id: UUID):
    """Remove all of my notifications in this company."""
    ctx = tenant_context(request, company_id)
    ctx.qs(Notification).filter(user=ctx.user).delete()
    return Status(204, None)


@router.post("/me/push-devices", response={204: None, 400: ErrorOut})
def register_push_device(request, payload: PushDeviceIn):
    """This phone (the iOS or Android app, after login) gets my notifications as push notifications, from all my
    companies, until I log out there. Not company data, so allowed in read-only mode too."""
    session_key = request.session.session_key
    if not session_key:
        raise HttpError(400, "Zaloguj się jeszcze raz w aplikacji.")
    push.register_device(request.user, session_key, payload.platform, payload.token)
    return Status(204, None)


@router.delete("/me/push-devices", response={204: None})
def unregister_push_device(request):
    """This phone (the app's switch on "Powiadomienia") stops getting my push notifications, while I stay logged in.
    The notifications stay in the app. The app registers the phone again when the switch is turned back on."""
    push.forget_session(request.user, request.session.session_key)
    return Status(204, None)
