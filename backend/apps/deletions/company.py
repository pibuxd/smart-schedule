"""A deleted group of locations and a deleted location, and bringing them back (`apps/tenancy/deleting.py` deletes
them; docs/plan.md, section 96). Both belong to the whole company, so only the owner restores them."""

from __future__ import annotations

from django.apps import apps
from ninja.errors import HttpError

from apps.deletions.models import Deletion
from apps.deletions.snapshot import _copied, label, loaded, relink, unmake
from apps.deletions.words import plural
from apps.staffing.removal import lock_company
from apps.tenancy.models import Location, LocationGroup

GROUP, LOCATION = "group", "location"

GROUP_TAKEN = "Jest już grupa o tej nazwie. Zmień jej nazwę albo ją usuń, jeśli ma wrócić dawna."
LOCATION_TAKEN = "Jest już lokal o tej nazwie. Zmień jego nazwę, jeśli ma wrócić usunięty."
CHANGED = "To zmieniło się od usunięcia, więc nie wróci. Nowsze zostaje."


def group_title(deletion: Deletion) -> str:
    count = deletion.facts.get("locations", 0)
    places = f" ({count} {plural(count, 'lokal', 'lokale', 'lokali')})" if count else ""
    return f"Grupa lokali „{deletion.facts['name']}”{places}"


def _untouched(made: list[dict]) -> bool:
    """The rows a location got when its group went are all there as they were made."""
    for row in made:
        now = _copied(apps.get_model(row["model"]), [row["pk"]])
        if not now or now[0]["fields"] != row["fields"]:
            return False
    return True


def restore_group(deletion: Deletion, user) -> list[str]:
    payload, company = deletion.payload, deletion.company_id
    lock_company(company)
    if LocationGroup.objects.for_company(company).filter(name=deletion.facts["name"]).exists():
        raise HttpError(409, GROUP_TAKEN)
    back = loaded(payload["rows"], company)
    if not back.of(LocationGroup):
        raise HttpError(409, CHANGED)
    back.insert()
    group = back.of(LocationGroup)[0]
    # A location comes back to the group when nobody has given it another one or changed its rules since: the rules
    # it took over from the group go, and it follows the group again.
    stay_out = []
    links = [link for link in payload["nulled"] if link["model"] == label(Location)]
    locations = Location.objects.for_company(company).select_for_update(no_key=True)
    for link in sorted(links, key=lambda link: link["pk"]):
        location = locations.filter(pk=link["pk"]).first()
        if location is None:
            continue
        made = [row for row in payload["made"] if str(row["fields"]["location"]) == link["pk"]]
        if location.group_id is not None or not _untouched(made):
            stay_out.append(location.name)
            continue
        location.group = group
        location.save(update_fields=["group"])
        unmake(made)
    relink([link for link in payload["nulled"] if link["model"] != label(Location)])
    if not stay_out:
        return []
    names = ", ".join(sorted(stay_out))
    return [f"Poza grupą zostaje: {names}. Od usunięcia grupy ma inną grupę albo zmienione zasady."]


def location_title(deletion: Deletion) -> str:
    return f"Lokal „{deletion.facts['name']}” z ustawieniami"


def restore_location(deletion: Deletion, user) -> list[str]:
    payload, company = deletion.payload, deletion.company_id
    lock_company(company)
    if Location.objects.for_company(company).filter(name=deletion.facts["name"]).exists():
        raise HttpError(409, LOCATION_TAKEN)
    back = loaded(payload["rows"], company, payload.get("emptied", ()))
    if not back.of(Location):
        raise HttpError(409, CHANGED)
    back.insert()
    # Also the entries of "Usunięte" about this location: its managers may restore them again.
    relink(payload["nulled"])
    deletion.location = back.of(Location)[0]
    deletion.save(update_fields=["location"])
    return []
