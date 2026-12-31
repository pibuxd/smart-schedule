"""Deleting a group of locations and a location added by mistake. Each can be restored for a day (docs/plan.md,
section 88); the screens and the assistant call the same function, and it returns the `Deletion` that the list
"Usunięte" shows. Only the owner does either, so the caller checks that (`ctx.role`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.db import transaction
from django.db.models import RestrictedError
from ninja.errors import HttpError

from apps.staffing.removal import lock_company
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location, LocationGroup

if TYPE_CHECKING:
    from apps.deletions.models import Deletion

SCREEN = "screen"
HAS_SCHEDULES = "Ten lokal ma już grafiki, więc nie można go usunąć. Przenieś go do archiwum."
HAS_PEOPLE = "Najpierw usuń pracowników tego lokalu (zakładka „Pracownicy”)."
HAS_HISTORY = "Ludzie z tego lokalu mają zmiany w dawnych grafikach. Przenieś lokal do archiwum."


def leave_group(ctx: TenantContext, location: Location, group: LocationGroup) -> list:
    """Without the group the location keeps working as before: the group's rules and weights it was using become its
    own. Returns the rows made for that."""
    from apps.rules.models import RuleSetting, WeightProfile

    made = []
    own = ctx.qs(RuleSetting).filter(location=location).values("rule_code")
    for rule in ctx.qs(RuleSetting).filter(group=group).exclude(rule_code__in=own):
        copy = RuleSetting(
            company=ctx.company,
            location=location,
            rule_code=rule.rule_code,
            enabled=rule.enabled,
            is_hard=rule.is_hard,
            position=rule.position,
            # An inherited rule came after the location's own rules on the same place; keep that order.
            position_tiebreak=1000,
            params=rule.params,
        )
        copy.save()
        made.append(copy)
    weights = ctx.qs(WeightProfile).filter(group=group).first()
    if weights is not None and not ctx.qs(WeightProfile).filter(location=location).exists():
        copy = WeightProfile(
            company=ctx.company,
            location=location,
            manager_share=weights.manager_share,
            level_weights=weights.level_weights,
            rank_decay=weights.rank_decay,
            stability_penalty=weights.stability_penalty,
        )
        copy.save()
        made.append(copy)
    return made


@transaction.atomic
def delete_group(ctx: TenantContext, group: LocationGroup, *, via: str = SCREEN) -> Deletion:
    """Its locations stay, without a group, and keep working as before: each one gets the group's rules and weights
    it was using as its own."""
    from apps.deletions import company as kept
    from apps.deletions import services
    from apps.deletions.snapshot import Taking

    # The company first, like everything that holds several locations at once (the assistant's plan for them).
    lock_company(ctx.company.pk)
    group = ctx.qs(LocationGroup).filter(pk=group.pk).first()
    if group is None:
        raise HttpError(404, "Nie znaleziono.")
    taking = Taking()
    locations = list(ctx.qs(Location).select_for_update(no_key=True).filter(group=group).order_by("pk"))
    for location in locations:
        taking.making(leave_group(ctx, location, group))
    taking.take([group])
    pk, name = group.pk, group.name
    group.delete()  # locations: group -> NULL; the group's own rules and weights go with it
    return services.record(
        kind=kept.GROUP,
        company_id=ctx.company.pk,
        location=None,
        user=ctx.user,
        via=via,
        facts={"name": name, "locations": len(locations)},
        payload=taking.payload(group=pk),
    )


@transaction.atomic
def delete_location(ctx: TenantContext, location: Location, *, via: str = SCREEN) -> Deletion:
    """A location added by mistake: one without employees and without any schedule period. A location that has
    worked is archived instead, so its schedules and hours stay."""
    from apps.deletions import company as kept
    from apps.deletions import services
    from apps.deletions.snapshot import Taking
    from apps.scheduling.models import SchedulePeriod
    from apps.staffing.models import EmployeeProfile, works_in_q

    lock_company(ctx.company.pk)
    location = ctx.qs(Location).select_for_update().filter(pk=location.pk).first()
    if location is None:
        raise HttpError(404, "Nie znaleziono.")
    if ctx.qs(SchedulePeriod).filter(location=location).exists():
        raise HttpError(409, HAS_SCHEDULES)
    if ctx.qs(EmployeeProfile).filter(works_in_q(location), removed_at__isnull=True).exists():
        raise HttpError(409, HAS_PEOPLE)
    taking = Taking()
    pk, name = location.pk, location.name
    try:
        with transaction.atomic():
            taking.take([location])
            location.delete()
    except RestrictedError as exc:
        raise HttpError(409, HAS_HISTORY) from exc
    return services.record(
        kind=kept.LOCATION,
        company_id=ctx.company.pk,
        location=None,
        user=ctx.user,
        via=via,
        facts={"name": name},
        payload=taking.payload(location=pk),
    )
