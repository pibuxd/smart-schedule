"""What a deletion would take, before it happens: for a question like "Usunąć opublikowany grafik? 12 zmian, 5 osób
dostanie powiadomienie" (the assistant's plan, a confirmation on a screen). Read without locks, so it is only what is
true now: the deletion itself checks everything again."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from django.utils import timezone

from apps.pay.models import PaySupplement, PersonalRate, PositionRate
from apps.scheduling import editing
from apps.scheduling.models import Assignment, GenerationRun, SchedulePeriod, ScheduleVersion, Shift
from apps.scheduling.periods import ARRANGING, PERIOD_PUBLISHED, PERIOD_WORKED


@dataclass(frozen=True)
class Effects:
    # "draft": the newest draft, "version": an older one, "published", "period", "rate", "supplement", "person" (taken
    # off a location), "position".
    what: Literal["draft", "version", "published", "period", "rate", "supplement", "person", "position"]
    # Why it cannot be deleted now, as the sentence the deletion would refuse with. None: it can.
    refusal: str | None = None
    # Shifts that go, and how many of them somebody has.
    shifts: int = 0
    shifts_with_people: int = 0
    # Shifts of a published schedule that stay because they have started (hours are counted from them).
    shifts_that_stay: int = 0
    # People who get a notification that the schedule is gone.
    people_told: int = 0
    # Given-away shifts waiting for a volunteer or a decision that end with the schedule.
    open_offers: int = 0
    # A position: the people who hold it. A person: 1 when they leave the company with it, 0 when only the location.
    people: int = 0
    # A period: its schedule versions and the requests employees wrote for it.
    versions: int = 0
    requests: int = 0
    # Everything here can be restored for 24 hours from the list "Usunięte".
    restorable: bool = True


def _arranging(period: SchedulePeriod) -> bool:
    running = (GenerationRun.Status.QUEUED, GenerationRun.Status.RUNNING)
    return period.generation_runs.filter(status__in=running).exists()


def of_version(version: ScheduleVersion, now: datetime | None = None) -> Effects:
    """ "Usuń szkic" / "Usuń grafik" (`editing.delete_version`)."""
    from apps.marketplace.models import ShiftClaim, ShiftOffer
    from apps.marketplace.services import ACTIVE

    now = now or timezone.now()
    company, period = version.company_id, version.period
    published = version.status == ScheduleVersion.Status.PUBLISHED
    newest = editing.latest_version(period)
    what = "published" if published else "draft" if newest and newest.pk == version.pk else "version"
    goes = editing.what_goes(version, now)
    shifts = Shift.objects.for_company(company).filter(version=version)
    going = shifts.filter(start_at__gt=now) if goes == "not_started" else shifts
    refusal = None
    if goes == "nothing":
        refusal, going = editing.ALL_STARTED, shifts.none()
    elif what != "version" and _arranging(period):
        refusal = ARRANGING
    told = 0
    offers = ShiftOffer.objects.for_company(company).filter(assignment__shift__in=going, status__in=ACTIVE)
    if published and refusal is None:
        volunteers = ShiftClaim.objects.for_company(company).filter(offer__in=offers, status=ShiftClaim.Status.PENDING)
        readers = editing._readers(version) | set(volunteers.values_list("employee__membership__user_id", flat=True))
        told = len(readers)
    return Effects(
        what=what,
        refusal=refusal,
        shifts=going.count(),
        shifts_with_people=Assignment.objects.for_company(company)
        .filter(shift__in=going, employee__isnull=False)
        .count(),
        shifts_that_stay=shifts.count() - going.count() if published else 0,
        people_told=told,
        open_offers=offers.count() if published else 0,
    )


def of_period(period: SchedulePeriod) -> Effects:
    """ "Usuń ten okres" (`periods.delete_period`): the period with its drafts, requests and agreements."""
    from apps.availability.models import TextRequest

    company = period.company_id
    versions = ScheduleVersion.objects.for_company(company).filter(period=period)
    status = SchedulePeriod.objects.for_company(company).values_list("status", flat=True).get(pk=period.pk)
    refusal = None
    if versions.filter(status=ScheduleVersion.Status.PUBLISHED).exists():
        refusal = PERIOD_PUBLISHED if status == SchedulePeriod.Status.PUBLISHED else PERIOD_WORKED
    elif _arranging(period):
        refusal = ARRANGING
    shifts = Shift.objects.for_company(company).filter(version__in=versions)
    return Effects(
        what="period",
        refusal=refusal,
        shifts=shifts.count(),
        shifts_with_people=Assignment.objects.for_company(company)
        .filter(shift__in=shifts, employee__isnull=False)
        .count(),
        versions=versions.count(),
        requests=TextRequest.objects.for_company(company).filter(period=period).count(),
    )


def of_rate(step: PositionRate | PersonalRate) -> Effects:
    """ "Usuń stawkę" (`pay.removal.delete_rate`): the step before it counts again; pay of saved shifts follows."""
    return Effects(what="rate")


def of_supplement(supplement: PaySupplement) -> Effects:
    """ "Zakończ dodatek" (`pay.removal.end_supplement`)."""
    return Effects(what="supplement")


def of_person(profile, location) -> Effects:
    """ "Usuń z lokalu" (`staffing.removal.remove_from_location`): the shifts ahead that become empty places, in the
    published schedules and in drafts, and the person's offers of them that end."""
    from apps.deletions.people import _ahead
    from apps.marketplace.models import ShiftOffer
    from apps.marketplace.services import ACTIVE

    stays = profile.extra_locations.exists()
    ahead = _ahead(profile).filter(shift__location=location) if stays else _ahead(profile)
    offers = ShiftOffer.objects.for_company(profile.company_id).filter(assignment__in=ahead, status__in=ACTIVE)
    count = ahead.count()
    return Effects(
        what="person", shifts=count, shifts_with_people=count, open_offers=offers.count(), people=0 if stays else 1
    )


def of_position(position) -> Effects:
    """ "Usuń stanowisko" (`staffing.deleting.delete_position`): who holds it, and the sentence of a rule that is on
    and names it. `shifts`: saved shifts that keep showing its name (the position is then only hidden)."""
    from apps.rules.models import RuleSetting

    company = position.company_id
    rules = RuleSetting.objects.for_company(company).filter(
        location_id=position.location_id, enabled=True, params__position=str(position.pk)
    )
    refusal = "Najpierw zmień lub wyłącz zasadę lokalu, która używa tego stanowiska." if rules.exists() else None
    return Effects(
        what="position",
        refusal=refusal,
        people=position.employees.filter(removed_at__isnull=True).count(),
        shifts=Shift.objects.for_company(company).filter(position=position).count(),
    )
