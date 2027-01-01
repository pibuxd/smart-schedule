"""A record's title in Polish, built when the list is read: a wording fix also changes old records, and a person's
name is always the current one."""

from __future__ import annotations

from datetime import date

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
            return f"Publikacja {which} na {_day(facts['start'])} – {_day(facts['end'])}"
        case "manager_invited":
            return f"Zaproszenie kierownika: {_invited(row)}"
        case "owner_invited":
            return f"Zaproszenie właściciela: {_invited(row)}"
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
)
