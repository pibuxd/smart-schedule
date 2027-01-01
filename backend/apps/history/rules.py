"""Changes of "Zasady" in "Historia zmian", and the notification of the location's managers when somebody above them
(the owner, the Grafikomat team) made them."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Iterator
from contextlib import contextmanager

from apps.history.services import change, record
from apps.notifications.services import notify
from apps.rules.words import Names, signature, state
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location, LocationGroup, Membership, Role
from engine.rules_catalog import RULES_BY_CODE

HANDOVER = "Przejęcie oddanej zmiany bez zatwierdzania"
LEAVES = "Automatyczne zatwierdzanie urlopów"
ORDER = "Kolejność zasad"


class _Snapshot:
    """The rules of one location (its group's included) or group, as they work at this moment."""

    def __init__(self, ctx: TenantContext, scope: str, obj: Location | LocationGroup) -> None:
        from apps.rules.api import _rules_out, _Scope

        self.items = _rules_out(_Scope(ctx, scope, obj)).items
        self.names = Names.of(ctx, obj) if scope == "location" else Names({}, {})
        # The location's two switches outside the catalog of rules.
        self.switches = (
            {HANDOVER: obj.handover_without_approval, LEAVES: obj.leave_without_approval} if scope == "location" else {}
        )

    def changes_since(self, before: _Snapshot) -> list[dict[str, str]]:
        found = []
        old = {item.code: item for item in before.items}
        for item in self.items:
            was = old[item.code]
            if signature([item]) != signature([was]):
                label = RULES_BY_CODE[item.code].label
                found.append(change(label, state(was, before.names), state(item, self.names)))
        then, now = ([i.code for i in one.items if i.enabled] for one in (before, self))
        if [code for code in then if code in now] != [code for code in now if code in then]:
            found.append(change(ORDER, _order(then), _order(now)))
        for label, on in self.switches.items():
            if on != before.switches[label]:
                found.append(change(label, *("włączone" if now else "wyłączone" for now in (not on, on))))
        return found


def _order(codes: list[str]) -> str:
    return ", ".join(f"{n}. {RULES_BY_CODE[code].label}" for n, code in enumerate(codes, start=1))


@contextmanager
def tracked(ctx: TenantContext, *objects: Location | LocationGroup) -> Iterator[None]:
    """Record what the block changes in the rules of these locations (or of one group). Call it inside the transaction;
    the rows are locked here first, so nobody else's change gets into the comparison."""

    def snapshots() -> dict:
        found = {}
        for model, scope in ((Location, "location"), (LocationGroup, "group")):
            ids = [obj.pk for obj in objects if isinstance(obj, model)]
            for obj in ctx.qs(model).filter(pk__in=ids).order_by("pk").select_for_update(no_key=True):
                found[obj] = _Snapshot(ctx, scope, obj)
        return found

    before = snapshots()
    yield
    after = snapshots()
    told: list[tuple[Location, list[str]]] = []
    for obj, was in before.items():
        changes = after[obj].changes_since(was)
        if not changes:
            continue
        is_group = isinstance(obj, LocationGroup)
        record(
            "rules",
            company_id=ctx.company.pk,
            user=ctx.user,
            group=obj if is_group else None,
            location=None if is_group else obj,
            changes=changes,
        )
        words = [entry["what"] for entry in changes]
        places = ctx.qs(Location).filter(group=obj, archived_at__isnull=True) if is_group else [obj]
        told += [(place, words) for place in places]
    _tell_managers(ctx, told)


def _tell_managers(ctx: TenantContext, changed: Iterable[tuple[Location, list[str]]]) -> None:
    """One notification for each manager, about all of their locations that changed. Only when somebody above them did
    it: managers of one location see each other's changes in "Historia zmian"."""
    changed = list(changed)
    if not changed or ctx.role != Role.OWNER:
        return
    places = {location.pk: (location, words) for location, words in changed}
    managers = Membership.objects.for_company(ctx.company).filter(
        role=Role.MANAGER, hidden=False, locations__in=list(places)
    )
    of_person: dict = defaultdict(list)
    for user_id, location_id in managers.values_list("user_id", "locations"):
        if location_id in places and user_id != ctx.user.pk:
            of_person[user_id].append(places[location_id])
    for user_id, own in of_person.items():
        own.sort(key=lambda pair: pair[0].name)
        notify(
            ctx.company.pk,
            [user_id],
            "rules_changed",
            {
                "location_names": [location.name for location, _ in own],
                "location_id": str(own[0][0].pk) if len(own) == 1 else None,
                "rules": sorted({word for _, words in own for word in words}),
                "by": ctx.user.shown_name,
            },
        )
