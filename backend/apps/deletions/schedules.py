"""Deleted schedule versions (the bin in "Grafik") and bringing them back.

Three things go through `editing.delete_version`, and each is one `Deletion` of kind `schedule`:

- `draft`: the newest draft ("Usuń szkic"). The version before it became current again; restoring undoes that.
- `version`: an older version from the history. It comes back to the history.
- `published`: the published schedule ("Usuń grafik"), whole or only its shifts that had not started. It comes back
  published, with its given-away shifts and other hours, and everyone who was told it was deleted is told it is back.

A `draft` or `published` one comes back only while the period's schedule is as the deletion left it: when a new
schedule has been arranged or published since, the newer one stays and restoring is refused. People who got another
shift at the same time meanwhile, or left the company, do not get their shifts back: the place comes back empty.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from django.utils import timezone
from ninja.errors import HttpError

from apps.deletions import services
from apps.deletions.models import Deletion
from apps.deletions.snapshot import Back, Watch, label, loaded, relink, set_back, taken
from apps.deletions.words import plural, span
from apps.scheduling import editing
from apps.scheduling.models import (
    Assignment,
    AssignmentEvent,
    GenerationRun,
    SchedulePeriod,
    ScheduleVersion,
    Shift,
)
from apps.scheduling.periods import ARRANGING
from apps.staffing.models import EmployeeProfile, Position
from apps.staffing.removal import lock_company

KIND = "schedule"
What = Literal["draft", "version", "published"]

PERIOD_GONE = "Okres tego grafiku został usunięty. Najpierw przywróć okres."
CHANGED = (
    "Od usunięcia grafik tego okresu się zmienił: ktoś ułożył go od nowa, opublikował albo usunął kolejną wersję. "
    "Nowszy zostaje. Żeby wrócić do usuniętego, najpierw usuń albo przywróć to, co zmieniło się później."
)
NUMBER_TAKEN = "W tym okresie jest już inna wersja grafiku z tym numerem, więc usunięta nie wróci do historii."
NEWER_FIRST = "Ta wersja była starsza od usuniętego później szkicu. Najpierw przywróć tamten szkic."
SETTINGS_GONE = (
    "Nie da się przywrócić tego grafiku, bo w tym czasie usunięto stanowisko albo lokal, których dotyczą jego zmiany."
)


def mark(period: SchedulePeriod) -> dict:
    """What the period's schedule looks like: restoring fits only what the deletion left."""
    versions = ScheduleVersion.objects.for_company(period.company_id).filter(period=period)
    periods = SchedulePeriod.objects.for_company(period.company_id)
    return {
        "status": periods.values_list("status", flat=True).get(pk=period.pk),
        "versions": sorted([str(pk), status] for pk, status in versions.values_list("pk", "status")),
    }


def _instructions(period: SchedulePeriod) -> list[str]:
    from apps.assistant.models import ManagerInstruction

    rows = ManagerInstruction.objects.for_company(period.company_id).filter(rule_set__period=period)
    return sorted(str(pk) for pk in rows.values_list("pk", flat=True))


class Taking:
    """One deletion of a version, from before the first row goes (`__init__`) until everything is settled (`done`).
    The caller holds the company and the period."""

    def __init__(self, version: ScheduleVersion, user, via: str, what: What, now: datetime) -> None:
        from apps.assistant.models import AssistantRuleSet
        from apps.worktime.models import HoursChange

        self.version, self.period, self.what = version, version.period, what
        self.version_id = version.pk  # the row loses it when it is deleted
        self.user, self.via = user, via
        self.events: list[AssignmentEvent] = []
        company = version.company_id
        shifts = Shift.objects.for_company(company).filter(version=version)
        self.partly = what == "published" and editing.what_goes(version, now) == "not_started"
        if self.partly:
            shifts = shifts.filter(start_at__gt=now)
            self.taken = taken([shifts])
        else:
            self.taken = taken([[version]])
        self.shifts = shifts.count()
        self.watch = Watch()
        self.watch.add([self.period], "status")
        versions = ScheduleVersion.objects.for_company(company).filter(period=self.period)
        self.watch.add(versions, "status", "published_at", "scores", "is_complete")
        if what == "published":
            sets = AssistantRuleSet.objects.for_company(company).filter(period=self.period)
            self.watch.add(sets, "consumed_at", "rules", "changed_codes")
            open_hours = HoursChange.objects.for_company(company).filter(
                period=self.period,
                slot_key__in=shifts.values("slot_key"),
                status__in=[HoursChange.Status.PENDING, HoursChange.Status.APPROVED],
            )
            self.watch.add(open_hours, "status", "decided_at")

    def done(self) -> Deletion:
        period = self.period
        payload = {
            "rows": self.taken.rows,
            "nulled": self.taken.nulled,
            "changed": self.watch.changes(),
            "made": [str(event.pk) for event in self.events],
            "state": {"period": str(period.pk), "after": mark(period), "instructions": _instructions(period)},
        }
        facts = {
            "what": self.what,
            "version": str(self.version_id),
            "number": self.version.number,
            "start": period.start,
            "end": period.end,
            "shifts": self.shifts,
            "partly": self.partly,
        }
        return services.record(
            kind=KIND,
            company_id=self.version.company_id,
            location=period.location,
            user=self.user,
            via=self.via,
            facts=facts,
            payload=payload,
            needs=self.taken.needs(Position),
        )


def title(deletion: Deletion) -> str:
    facts = deletion.facts
    days = span(facts["start"], facts["end"])
    if facts["what"] == "published":
        if facts.get("partly"):
            return f"Opublikowany grafik na {days} (zmiany, które się jeszcze nie zaczęły)"
        return f"Opublikowany grafik na {days}"
    if facts["what"] == "draft":
        return f"Szkic grafiku na {days} (wersja {facts['number']})"
    return f"Starsza wersja grafiku na {days} (wersja {facts['number']})"


# ---------------------------------------------------------------------------------------------------- restoring


def empty_places(back: Back, version_ids: set, period: SchedulePeriod, now: datetime) -> list[str]:
    """People who cannot get their shifts back: gone from the company, or with another shift at that time by now (only
    in `version_ids`, the schedules that are current again, and only shifts ahead). Their places come back empty.
    Returns the sentences that say so."""
    from apps.marketplace.models import ShiftClaim, ShiftOffer

    notes = []
    gone = [obj for obj, name in back.emptied if isinstance(obj, Assignment) and name == "employee_id"]
    shifts = {shift.pk: shift for shift in back.of(Shift)}
    rows = [
        row
        for row in back.of(Assignment)
        if row.employee_id and shifts[row.shift_id].version_id in version_ids and shifts[row.shift_id].start_at > now
    ]
    # Removed from the company since, but kept hidden for the shifts they worked.
    removed = set(
        EmployeeProfile.objects.for_company(period.company_id)
        .filter(pk__in={row.employee_id for row in rows}, removed_at__isnull=False)
        .values_list("pk", flat=True)
    )
    for row in rows:
        if row.employee_id in removed:
            row.employee_id = None
            gone.append(row)
    rows = [row for row in rows if row.employee_id]
    busy = []
    if rows:
        first = min(shifts[row.shift_id].start_at for row in rows)
        last = max(shifts[row.shift_id].end_at for row in rows)
        taken_hours: dict = {}
        for employee, start, end in editing.busy_elsewhere(period, {row.employee_id for row in rows}, first, last):
            taken_hours.setdefault(employee, []).append((start, end))
        for row in rows:
            shift = shifts[row.shift_id]
            hours = taken_hours.get(row.employee_id, ())
            if any(start < shift.end_at and end > shift.start_at for start, end in hours):
                busy.append(row)
    for row in busy:
        row.employee_id = None
    for row in [*gone, *busy]:
        row.pinned = row.forced = row.borrowed = row.manual = False
    # A shift nobody has cannot be given away.
    closed = {row.pk for row in [*gone, *busy]}
    ended = set()
    for offer in back.of(ShiftOffer):
        if offer.assignment_id in closed and offer.status in (ShiftOffer.Status.OPEN, ShiftOffer.Status.CLAIMED):
            offer.status, offer.decided_at = ShiftOffer.Status.EXPIRED, now
            ended.add(offer.pk)
    for claim in back.of(ShiftClaim):
        if claim.offer_id in ended and claim.status == ShiftClaim.Status.PENDING:
            claim.status, claim.decided_at = ShiftClaim.Status.WITHDRAWN, now
    for rows_, why in ((gone, "nie pracuje już w firmie"), (busy, "ma już w tym czasie inną zmianę")):
        if rows_:
            places = plural(len(rows_), "miejsce wróciło", "miejsca wróciły", "miejsc wróciło")
            notes.append(f"{len(rows_)} {places} bez osoby: kto je miał, {why}.")
    return notes


def restore(deletion: Deletion, user) -> list[str]:
    from apps.worktime.models import HoursChange
    from apps.worktime.services import hours_came_back

    payload, facts = deletion.payload, deletion.facts
    state, what = payload["state"], facts["what"]
    company = deletion.company_id
    lock_company(company)
    periods = SchedulePeriod.objects.for_company(company).select_related("location")
    period = periods.select_for_update(no_key=True, of=("self",)).filter(pk=state["period"]).first()
    if period is None:
        raise HttpError(409, PERIOD_GONE)
    if period.generation_runs.filter(status__in=(GenerationRun.Status.QUEUED, GenerationRun.Status.RUNNING)).exists():
        raise HttpError(409, ARRANGING)
    versions = ScheduleVersion.objects.for_company(company).filter(period=period)
    if what == "version":
        if versions.filter(number=facts["number"]).exists():
            raise HttpError(409, NUMBER_TAKEN)
        if not versions.filter(number__gt=facts["number"]).exists():
            raise HttpError(409, NEWER_FIRST)
    elif mark(period) != state["after"]:
        raise HttpError(409, CHANGED)

    now = timezone.now()
    back = loaded(payload["rows"], company, payload.get("emptied", ()))
    if back.dropped[label(Shift)] or back.dropped[label(ScheduleVersion)]:
        raise HttpError(409, SETTINGS_GONE)
    # History comes back as it was; only the schedule that is current again gives nobody two shifts at once.
    notes = empty_places(back, {UUID(facts["version"])} if what != "version" else set(), period, now)
    for row in back.of(ScheduleVersion):
        if what == "version" and row.status == ScheduleVersion.Status.DRAFT:
            row.status = ScheduleVersion.Status.SUPERSEDED  # only the newest version is a draft
    back.insert()

    with_people = {
        (shift.slot_key, row.employee_id)
        for shift in back.of(Shift)
        for row in back.of(Assignment)
        if row.shift_id == shift.pk and row.employee_id
    }
    changes = payload["changed"]
    if _instructions(period) != state["instructions"]:
        # The manager has changed the period's agreements since: they are for the next arranging now.
        changes = [c for c in changes if c["model"] != "assistant.assistantruleset"]
    # Other hours of a shift come back only with the person who had it.
    ended = [c["pk"] for c in changes if c["model"] == label(HoursChange)]
    hours = {
        str(pk)
        for pk, key, employee in HoursChange.objects.for_company(company)
        .filter(pk__in=ended)
        .values_list("pk", "slot_key", "employee_id")
        if (key, employee) in with_people
    }
    changes = [c for c in changes if c["model"] != label(HoursChange) or c["pk"] in hours]
    left = {(c["model"], c["pk"]) for c in set_back(changes)}
    relink(payload["nulled"])
    hours_came_back(company, [pk for pk in hours if (label(HoursChange), pk) not in left])

    # What the deletion wrote into the history ("from this person to nobody") is not true any more, except for the
    # places that did come back empty.
    emptied = {shift.slot_key for shift in back.of(Shift)} - {key for key, _ in with_people}
    events = AssignmentEvent.objects.for_company(company).filter(pk__in=payload["made"])
    events.exclude(slot_key__in=emptied).delete()

    version = versions.select_related("period__location").get(pk=facts["version"])
    if notes:  # places came back empty: the numbers of the schedule are not the saved ones any more
        editing.save_scores(version, editing.load_version(version).scores)
    if what == "published":
        editing.notify_restored(version)
        started = sum(1 for shift in back.of(Shift) if shift.start_at <= now)
        if started:
            notes.append(
                f"{started} {plural(started, 'zmiana zaczęła', 'zmiany zaczęły', 'zmian zaczęło')} się, kiedy grafiku "
                "nie było. Sprawdź, kto wtedy naprawdę pracował, i popraw grafik."
            )
    return notes
