"""Writing and reading "Historia zmian" (docs/plan.md 91).

`record` is called in the transaction that makes the change, so there is no change without a record and no record of a
change that was rolled back. Where the change came from is not the caller's business: while an accepted plan of the
assistant is being saved (`through_assistant`), every record says so and points at the message.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from django.db.models import Q, QuerySet

from apps.history.models import ChangeRecord
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location, Membership, Role

_plan: ContextVar = ContextVar("history_plan", default=None)


@contextmanager
def through_assistant(command) -> Iterator[None]:
    """Changes made inside come from the accepted plan of this `AssistantCommand`."""
    token = _plan.set(command)
    try:
        yield
    finally:
        _plan.reset(token)


def change(what: str, before: str = "", after: str = "") -> dict[str, str]:
    return {"what": what, "before": before, "after": after}


def _role_of(user, company_id) -> str:
    if user is None:
        return ""
    if user.is_support:
        return ChangeRecord.ByRole.SUPPORT
    role = Membership.objects.for_company(company_id).filter(user=user).values_list("role", flat=True).first()
    return role if role in (Role.OWNER, Role.MANAGER) else ""


def record(
    kind: str,
    *,
    company_id,
    user,
    location: Location | None = None,
    group=None,
    employee=None,
    invitation=None,
    facts: dict | None = None,
    changes: Iterable[dict[str, str]] = (),
) -> ChangeRecord:
    command = _plan.get()
    return ChangeRecord.objects.create(
        company_id=company_id,
        kind=kind,
        by=user,
        by_role=_role_of(user, company_id),
        via=ChangeRecord.Via.ASSISTANT if command else ChangeRecord.Via.SCREEN,
        command=command,
        location=location,
        group=group,
        employee=employee,
        invitation=invitation,
        facts=facts or {},
        changes=list(changes),
    )


def visible(ctx: TenantContext, location: Location | None = None) -> QuerySet[ChangeRecord]:
    """What this person may read: the owner the whole company, a manager their locations and those locations' groups;
    with `location` only what is about it."""
    rows = ctx.qs(ChangeRecord)
    if location is not None:
        about = Q(location=location)
        return rows.filter(about | Q(group=location.group_id)) if location.group_id else rows.filter(about)
    if ctx.role == Role.OWNER:
        return rows
    if not ctx.is_manager:
        return rows.none()
    managed = ctx.managed_locations()
    groups = managed.filter(group__isnull=False).values("group_id")
    return rows.filter(Q(location__in=managed.values("pk")) | Q(group__in=groups))
