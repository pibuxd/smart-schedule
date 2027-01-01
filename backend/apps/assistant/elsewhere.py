"""A message that tells the assistant to change something in another location of the same person (docs/plan.md 95).

One plan changes one location, the chat's. When the everyday part says the change belongs elsewhere
(`CommandPlan.other_location`), nothing it proposed is kept: the app names the location and the screens show a button
that opens that location's chat with the same message in the field. So a change can never be accepted in the wrong
location by mistake.

The name counts only when it is another live location this person manages and when it stands in the person's own
messages: a model that read the name somewhere else cannot send the person away.
"""

from __future__ import annotations

from apps.assistant import readings, written
from apps.tenancy.context import TenantContext, has_access
from apps.tenancy.models import Location

MOVE = (
    "To sprawa lokalu {other}, a ta rozmowa jest o lokalu {here}. Jeden plan zmienia jeden lokal, więc niczego tu nie "
    "proponuję. Napisz to w rozmowie o lokalu {other}."
)
# Next to what the settings part prepared: its plan names the location of every change.
REST = "Resztę o lokalu {other} napisz w jego rozmowie: stąd zmieniam tam tylko „Zasady”, dni zamknięcia i obsadę dnia."


def named(ctx: TenantContext | None, location: Location, name: str, texts: list[str]) -> Location | None:
    """The other location the message is about, or None: no name, the chat's own location, a location the person does
    not manage, or a name the person did not write."""
    if ctx is None or not name.strip() or not has_access(ctx.membership):
        return None
    managed = {row.name: row for row in ctx.managed_locations().filter(archived_at__isnull=True).order_by("name")}
    found = readings._lookup(name, {label: label for label in managed})
    other = managed.get(found) if found else None
    if other is None or other.pk == location.pk:
        return None
    return other if written.names_place(other.name, texts, apart_from=location.name) else None


def entry(other: Location) -> dict[str, str]:
    """What the screens need for "Przejdź do rozmowy: …"."""
    return {"id": str(other.pk), "name": other.name}
