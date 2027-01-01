"""Deleted rates and supplements ("Usuń stawkę", "Zakończ dodatek") and bringing them back.

Pay is counted from the rates each time it is shown, so a restored rate or supplement counts again for its days at
once, as if it had never gone.
"""

from __future__ import annotations

from datetime import date, timedelta

from ninja.errors import HttpError

from apps.deletions import services
from apps.deletions.models import Deletion
from apps.deletions.snapshot import Watch, label, loaded, set_back, taken
from apps.deletions.words import day
from apps.history import pay as history
from apps.pay.models import PaySupplement, PersonalRate, PositionRate
from apps.staffing.models import EmployeeProfile, Position

POSITION_RATE, PERSONAL_RATE, SUPPLEMENT = "position_rate", "personal_rate", "supplement"

POSITION_GONE = "Tego stanowiska już nie ma, więc jego stawka nie wróci."
PERSON_GONE = "Ta osoba nie pracuje już na tym stanowisku, więc jej stawka nie wróci."
DAY_TAKEN = "Od tego dnia jest już ustawiona inna stawka. Usuń ją, jeśli ma wrócić poprzednia."
SUPPLEMENT_CHANGED = "Ten dodatek zmienił się od tamtej pory, więc nie da się cofnąć jego zakończenia."
LOCATION_GONE = "Lokalu tego dodatku już nie ma."


def _money(value) -> str:
    return f"{value:.2f}".replace(".", ",") + " zł"


def _from(value) -> str:
    return f"od {day(value)}" if value else "od początku"


def take_rate(step: PositionRate | PersonalRate, user, via: str) -> Deletion:
    """Delete a step of a rate and write it down (`pay.removal.delete_rate` holds it)."""
    personal = isinstance(step, PersonalRate)
    copied = taken([[step]])
    facts = {"position_name": step.position.name, "hourly_rate": step.hourly_rate, "valid_from": step.valid_from}
    position, employee = step.position, step.employee if personal else None
    step.delete()
    return services.record(
        kind=PERSONAL_RATE if personal else POSITION_RATE,
        company_id=position.company_id,
        location=position.location,
        employee=employee,
        user=user,
        via=via,
        facts=facts,
        payload={"rows": copied.rows, "nulled": copied.nulled},
        needs=[position.pk],
    )


def take_supplement(supplement: PaySupplement, user, via: str, watch: Watch | None = None) -> Deletion:
    """Delete a supplement and write it down, or write down that it has just been ended from a day (`watch` read its
    last day before)."""
    facts = {"name": supplement.name, "ended_from": None}
    company, location = supplement.company_id, supplement.location
    if watch is None:
        copied = taken([[supplement]])
        payload = {"rows": copied.rows, "nulled": copied.nulled, "changed": []}
        supplement.delete()
    else:
        payload = {"rows": [], "nulled": [], "changed": watch.changes()}
        facts["ended_from"] = payload["changed"][0]["now"]["valid_until"]
    return services.record(
        kind=SUPPLEMENT, company_id=company, location=location, user=user, via=via, facts=facts, payload=payload
    )


def rate_title(deletion: Deletion) -> str:
    facts = deletion.facts
    amount = _money(float(facts["hourly_rate"])) if facts.get("hourly_rate") is not None else "bez stawki"
    words = f"{facts['position_name']}, {amount} {_from(facts.get('valid_from'))}"
    if deletion.kind == POSITION_RATE:
        return f"Stawka stanowiska: {words}"
    person = deletion.employee.membership.user.full_name if deletion.employee_id else ""
    return f"Własna stawka: {person or 'osoba, której już nie ma'}, {words}"


def supplement_title(deletion: Deletion) -> str:
    facts = deletion.facts
    if facts.get("ended_from"):
        last = date.fromisoformat(facts["ended_from"])
        return f"Zakończenie dodatku „{facts['name']}” (ostatni dzień {day(last)})"
    return f"Dodatek „{facts['name']}”"


def restore_rate(deletion: Deletion, user) -> list[str]:
    back = loaded(deletion.payload["rows"], deletion.company_id)
    model = PersonalRate if deletion.kind == PERSONAL_RATE else PositionRate
    steps = back.of(model)
    if not steps:
        raise HttpError(409, PERSON_GONE if back.dropped[label(PersonalRate)] else POSITION_GONE)
    step = steps[0]
    position = Position.objects.for_company(deletion.company_id).filter(pk=step.position_id).first()
    if position is None or position.removed_at is not None:
        raise HttpError(409, POSITION_GONE)
    same_day = model.objects.for_company(deletion.company_id).filter(position=position, valid_from=step.valid_from)
    personal = model is PersonalRate
    if personal:
        person = EmployeeProfile.objects.for_company(deletion.company_id).filter(pk=step.employee_id).first()
        if person is None or person.removed_at is not None or not person.positions.filter(pk=position.pk).exists():
            raise HttpError(409, PERSON_GONE)
        same_day = same_day.filter(employee=person)
    if same_day.exists():
        raise HttpError(409, DAY_TAKEN)
    # The rate changes again, so "Historia zmian" says who put it back (docs/plan.md 91).
    with history.rate_change(deletion.company_id, user, position, step.valid_from, person if personal else None):
        back.insert()
    return []


def restore_supplement(deletion: Deletion, user) -> list[str]:
    payload = deletion.payload
    if payload["changed"]:  # it was ended from a day: it has no end again, or the end it had
        if set_back(payload["changed"]):
            raise HttpError(409, SUPPLEMENT_CHANGED)
        ended = payload["changed"][0]
        supplement = PaySupplement.objects.for_company(deletion.company_id).get(pk=ended["pk"])
        since = date.fromisoformat(ended["now"]["valid_until"]) + timedelta(days=1)
        history.supplement_back(supplement, user, "zakończony", since)
        return []
    back = loaded(payload["rows"], deletion.company_id)
    if not back.of(PaySupplement):
        raise HttpError(409, LOCATION_GONE)
    back.insert()
    supplement = back.of(PaySupplement)[0]
    history.supplement_back(supplement, user, "usunięty", supplement.valid_from)
    lost = back.dropped[label(PaySupplement.positions.through)]
    if lost:
        return ["Dodatek wrócił bez stanowiska, którego już nie ma."]
    return []
