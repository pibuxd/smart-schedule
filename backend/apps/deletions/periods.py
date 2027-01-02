"""A deleted schedule period ("Usuń ten okres") and bringing it back.

A period goes with its drafts, the requests employees wrote for it, who said their availability was complete, and its
agreements with the assistant. It comes back with all of that, unless the location has got another period on some of
its days since: then the new one stays.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.utils import timezone
from ninja.errors import HttpError

from apps.core.months import period_name
from apps.deletions import services
from apps.deletions.models import Deletion
from apps.deletions.schedules import SETTINGS_GONE, empty_places
from apps.deletions.snapshot import label, loaded, relink, taken
from apps.deletions.words import plural
from apps.scheduling import editing
from apps.scheduling.models import AssignmentEvent, SchedulePeriod, ScheduleVersion, Shift
from apps.staffing.models import Position
from apps.staffing.removal import lock_company
from apps.tenancy.models import Location

KIND = "period"

LOCATION_GONE = "Lokalu tego okresu już nie ma, więc okres nie wróci."
DAYS_TAKEN = (
    "Ten lokal ma już inny okres grafiku na część tych dni, więc usunięty nie wróci. "
    "Usuń nowy okres, jeśli ma wrócić stary."
)


@dataclass
class Taking:
    """A period that `scheduling.periods.delete_period` is deleting: made right before the rows go (it holds the
    period), written down by `done` right after."""

    period: SchedulePeriod
    user: object
    via: str

    def __post_init__(self) -> None:
        from apps.worktime.models import HoursChange

        period, company = self.period, self.period.company_id
        self.period_id, self.location = period.pk, period.location
        self.copied = taken(
            [
                ScheduleVersion.objects.for_company(company).filter(period=period),
                AssignmentEvent.objects.for_company(company).filter(period=period),
                HoursChange.objects.for_company(company).filter(period=period),
                [period],
            ]
        )

    def done(self) -> Deletion:
        from apps.availability.models import TextRequest

        period, copied = self.period, self.copied
        facts = {
            "start": period.start,
            "end": period.end,
            "drafts": len(copied.ids(ScheduleVersion)),
            "requests": len(copied.ids(TextRequest)),
        }
        return services.record(
            kind=KIND,
            company_id=period.company_id,
            location=self.location,
            user=self.user,
            via=self.via,
            facts=facts,
            payload={"rows": copied.rows, "nulled": copied.nulled, "state": {"period": str(self.period_id)}},
            needs=copied.needs(Position),
        )


def title(deletion: Deletion) -> str:
    facts = deletion.facts
    parts = []
    if facts.get("drafts"):
        parts.append("ze szkicem grafiku")
    if count := facts.get("requests"):
        parts.append(f"z {count} {plural(count, 'prośbą', 'prośbami', 'prośbami')} pracowników")
    extra = f" ({' i '.join(parts)})" if parts else ""
    return f"Okres grafiku: {period_name(facts['start'], facts['end'])}{extra}"


def restore(deletion: Deletion, user) -> list[str]:
    payload, facts = deletion.payload, deletion.facts
    company = deletion.company_id
    lock_company(company)
    # The same lock as adding a period, so the days cannot be taken while this one comes back.
    location = Location.objects.for_company(company).select_for_update().filter(pk=deletion.location_id).first()
    if location is None:
        raise HttpError(409, LOCATION_GONE)
    periods = SchedulePeriod.objects.for_company(company).filter(location=location)
    if periods.filter(start__lte=facts["end"], end__gte=facts["start"]).exists():
        raise HttpError(409, DAYS_TAKEN)

    now = timezone.now()
    back = loaded(payload["rows"], company, payload.get("emptied", ()))
    if back.dropped[label(Shift)] or not back.of(SchedulePeriod):
        raise HttpError(409, SETTINGS_GONE)
    period = back.of(SchedulePeriod)[0]
    drafts = [v for v in back.of(ScheduleVersion) if v.status == ScheduleVersion.Status.DRAFT]
    newest = max(drafts, key=lambda v: v.number, default=None)
    notes = empty_places(back, {newest.pk} if newest else set(), period, now)
    back.insert()
    relink(payload["nulled"])
    if newest is not None and notes:  # places came back empty: the schedule's numbers are not the saved ones
        version = ScheduleVersion.objects.select_related("period__location").get(pk=newest.pk)
        editing.save_scores(version, editing.load_version(version).scores)
    return notes
