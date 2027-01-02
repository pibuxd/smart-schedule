"""A record's title in Polish, built when the list is read: a wording fix also changes old records, and a person's
name is always the current one."""

from __future__ import annotations

from datetime import date

from apps.core.months import period_name
from apps.history.models import ChangeRecord

GONE = "osoba, której już tu nie ma"


def _day(iso: str) -> str:
    """ "1.02.2027" """
    day = date.fromisoformat(iso)
    return f"{day.day}.{day:%m.%Y}"


def _since(facts: dict) -> str:
    return f", od {_day(facts['since'])}" if facts.get("since") else ""


def _person(row: ChangeRecord) -> str:
    return (row.employee.membership.user.full_name if row.employee else "") or GONE


def _invited(row: ChangeRecord) -> str:
    invitation = row.invitation
    return (f"{invitation.first_name} {invitation.last_name}".strip() if invitation else "") or GONE


def _deleted(row: ChangeRecord, back: bool) -> str:
    """A deletion or a restoration (`history/deleted.py`): the facts are those of the entry in "Usunięte"."""
    from apps.deletions import people
    from apps.deletions.kinds import KINDS as DELETED
    from apps.deletions.words import plural

    facts = row.facts
    if facts["deleted"] not in (people.PERSON, people.MANAGER):
        # These titles read nothing but the facts.
        return f"{'Przywrócono' if back else 'Usunięto'}: {DELETED[facts['deleted']].title(row)}"
    if facts["left"] == "role":
        return f"Rola kierownika: {_person(row)}"
    if back:
        return f"Powrót do lokalu: {_person(row)}"
    count = facts.get("shifts", 0)
    shifts = f" ({count} {plural(count, 'zmiana', 'zmiany', 'zmian')} w grafiku)" if count else ""
    return f"Usunięcie z lokalu: {_person(row)}{shifts}"


def title(row: ChangeRecord) -> str:
    facts = row.facts or {}
    match row.kind:
        case "rules":
            return f"Zasady grupy „{row.group.name}”" if row.group else "Zasady lokalu"
        case "position_rate":
            return f"Stawka stanowiska: {facts.get('position', '')}{_since(facts)}"
        case "personal_rate":
            return f"Stawka osoby: {_person(row)}, {facts.get('position', '')}{_since(facts)}"
        case "supplement":
            return f"Dodatek do stawek: {facts.get('name', '')}{_since(facts)}"
        case "schedule_published":
            which = "poprawionego grafiku" if facts.get("correction") else "grafiku"
            return f"Publikacja {which} na {period_name(facts['start'], facts['end'])}"
        case "manager_invited":
            return f"Zaproszenie kierownika: {_invited(row)}"
        case "owner_invited":
            return f"Zaproszenie właściciela: {_invited(row)}"
        case "manager_role":
            return f"Rola kierownika: {_person(row)}"
        case "deleted" | "restored":
            return _deleted(row, back=row.kind == "restored")
    return "Zmiana"


# What the screen's filter and the tests know. A new kind needs its `case` above.
KINDS = (
    "rules",
    "position_rate",
    "personal_rate",
    "supplement",
    "schedule_published",
    "manager_invited",
    "owner_invited",
    "manager_role",
    "deleted",
    "restored",
)
