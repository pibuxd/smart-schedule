"""The rules a new location, or a new group of locations, starts with."""

from apps.rules.models import RuleSetting
from apps.tenancy.models import Location, LocationGroup
from engine.rules_catalog import RULES


def add_good_practice_rules(owner: Location | LocationGroup) -> None:
    """A new location outside a group, and a new group (its locations follow the group's rules), starts with the
    good-practice rules switched on, in catalog order, and with the hours target: it does nothing until a person has a
    target, and then the generator must not leave it out silently. Call inside the transaction that saves the
    owner."""
    scope = {"group": owner} if isinstance(owner, LocationGroup) else {"location": owner}
    good = [rule for rule in RULES if rule.default_enabled]
    RuleSetting.objects.for_company(owner.company_id).bulk_create(
        RuleSetting(
            company_id=owner.company_id,
            **scope,
            rule_code=rule.code,
            position=place,
            is_hard=rule.default_hard,
        )
        for place, rule in enumerate(good, start=1)
    )
