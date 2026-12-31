"""Shifts of a person who leaves a location ("Usuń z lokalu"): whatever has not started yet becomes an empty place.

It covers the published schedules, changed in place with a history row like any change there, and every draft, also an
older one the manager may still go back to. Shifts that have started are facts and stay with the person, and so does
a published version that another one has replaced: it is only history.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from django.db.models import Q
from django.utils import timezone

from apps.scheduling.editing import latest_version, load_version, save_scores
from apps.scheduling.models import Assignment, AssignmentEvent, SchedulePeriod, ScheduleVersion


@dataclass
class Freed:
    """What `free_shifts` emptied. `published`: the shifts people could see, by start."""

    published: list[Assignment] = field(default_factory=list)
    versions: list[ScheduleVersion] = field(default_factory=list)
    anything: bool = False


def lock_schedules(company_id) -> None:
    """Every period that is not over, before the person is locked (docs/plan.md, section 61). All of them, not only
    those with the person's shifts: a schedule being arranged right now may be about to give them one. The caller holds
    the company."""
    periods = SchedulePeriod.objects.for_company(company_id).filter(end__gte=timezone.localdate())
    for period_id in sorted(periods.values_list("pk", flat=True)):
        SchedulePeriod.objects.select_for_update(no_key=True).filter(pk=period_id).first()


def free_shifts(profile, by, location=None) -> Freed:
    """Take the person off all their shifts still ahead (`location`: only there). Open offers of those shifts and other
    hours agreed for them end. Call with the schedules locked (`lock_schedules`), and `rescore` once the person has
    left."""
    from apps.marketplace.services import ACTIVE, expire_offer, offer_query
    from apps.worktime.services import person_left_shift

    rows = (
        Assignment.objects.for_company(profile.company_id)
        .filter(employee=profile, shift__start_at__gt=timezone.now())
        .filter(Q(shift__version__status=ScheduleVersion.Status.PUBLISHED) | Q(shift__version__published_at=None))
        .select_related("shift__location", "shift__position", "shift__version__period__location")
        .order_by("shift__start_at")
    )
    if location is not None:
        rows = rows.filter(shift__location=location)
    freed = Freed()
    versions = {}
    for row in rows:
        shift = row.shift
        published = shift.version.status == ScheduleVersion.Status.PUBLISHED
        if published:
            for offer in offer_query(profile.company_id).filter(assignment=row, status__in=ACTIVE):
                expire_offer(offer)
        row.employee = None
        row.manual = True
        row.borrowed = row.pinned = row.forced = False
        row.save(update_fields=["employee", "manual", "borrowed", "pinned", "forced"])
        versions[shift.version_id] = shift.version
        if published:
            AssignmentEvent.objects.create(
                company_id=profile.company_id,
                location_id=shift.location_id,
                period_id=shift.version.period_id,
                slot_key=shift.slot_key,
                from_employee=profile,
                to_employee=None,
                reason=AssignmentEvent.Reason.MANUAL,
                by=by,
            )
            person_left_shift(row, profile.pk)
            freed.published.append(row)
    freed.versions = list(versions.values())
    freed.anything = bool(versions)
    return freed


def rescore(freed: Freed) -> None:
    """The scores of the schedules on screen (published and the newest one) without the person."""
    for version in freed.versions:
        if version.status == ScheduleVersion.Status.PUBLISHED or latest_version(version.period) == version:
            save_scores(version, load_version(version).scores)


def tell_managers(freed: Freed, name: str, by, told=None) -> None:
    """The other managers of each location with new empty places in a published schedule, once per period. `told`: the
    location whose managers hear about it in another notification."""
    from apps.notifications.services import location_manager_ids, notify

    periods: dict = {}
    for row in freed.published:
        periods.setdefault(row.shift.version.period_id, []).append(row.shift)
    for period_id, shifts in periods.items():
        location = shifts[0].location
        if location == told:
            continue
        payload = {
            "name": name,
            "count": len(shifts),
            "date": shifts[0].date.isoformat(),
            "location_name": location.name,
            "location_id": str(location.pk),
            "period_id": str(period_id),
        }
        others = set(location_manager_ids(location)) - {getattr(by, "pk", None)}
        notify(location.company_id, others, "shifts_freed", payload)
