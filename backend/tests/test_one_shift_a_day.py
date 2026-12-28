""" "Jedna zmiana dziennie" in new and existing locations, and the rules of a new group of locations (28.12.2026)."""

import importlib
from datetime import time

import pytest
from django.apps import apps as django_apps
from django.utils import timezone

from apps.assistant.models import AssistantRuleSet
from apps.rules.defaults import add_good_practice_rules
from apps.rules.models import RuleSetting
from apps.scheduling.generation import run_generation
from apps.scheduling.models import GenerationRun
from apps.scheduling.problem_builder import build_problem
from apps.staffing.models import ShiftType, StaffingRule
from apps.tenancy.models import Location, LocationGroup, Membership, Role
from engine.rules_catalog import RULES
from tests.test_generation import FAST, TODAY, shop  # noqa: F401 - the fixture

pytestmark = pytest.mark.django_db
STARTING = [rule.code for rule in RULES if rule.default_enabled]
migration = importlib.import_module("apps.rules.migrations.0007_one_shift_a_day")


@pytest.fixture
def owner(api, shop):  # noqa: F811
    Membership.objects.filter(user=shop["manager"]).update(role=Role.OWNER)
    return api.login(shop["manager"])


def listed(api, scope: str, obj) -> list[tuple[str, bool, str]]:
    items = api.get(f"/api/scopes/{scope}/{obj.pk}/rules").json()["items"]
    return [(i["code"], i["enabled"], i["source"]) for i in items]


def enabled(api, scope: str, obj) -> list[str]:
    return [code for code, on, _source in listed(api, scope, obj) if on]


class TestNewGroup:
    """Until 28.12.2026 a new group had no rules at all, and a location created in it none either: the generator gave
    people two shifts a day, no rest between them and no target of hours."""

    def create(self, api, shop, **location):  # noqa: F811
        company_id = str(shop["company"].pk)
        group = api.post("/api/groups", {"company_id": company_id, "name": "Piekarnie"})
        assert group.status_code == 201
        created = api.post(
            "/api/locations", {"company_id": company_id, "name": "Skawina", "group_id": group.json()["id"], **location}
        )
        assert created.status_code == 201
        return LocationGroup.objects.get(pk=group.json()["id"]), Location.objects.get(pk=created.json()["id"])

    def test_a_location_created_in_a_new_group_has_rules(self, owner, shop):  # noqa: F811
        group, location = self.create(owner, shop)
        assert enabled(owner, "group", group) == STARTING
        assert not RuleSetting.objects.filter(location=location).exists()  # it follows the group
        assert [row for row in listed(owner, "location", location) if row[1]] == [
            (code, True, "group") for code in STARTING
        ]

    def test_a_location_that_joins_keeps_what_its_manager_switched_off(self, owner, shop):  # noqa: F811
        location = shop["location"]
        add_good_practice_rules(location)
        RuleSetting.objects.filter(location=location, rule_code="fair_weekends").delete()  # off = no row
        before = enabled(owner, "location", location)
        group, _ = self.create(owner, shop)
        assert owner.patch(f"/api/locations/{location.pk}", {"group_id": str(group.pk)}).status_code == 200
        assert enabled(owner, "location", location) == before and "fair_weekends" not in before
        own = RuleSetting.objects.filter(location=location)
        assert [(row.rule_code, row.enabled) for row in own] == [("fair_weekends", False)]


def test_the_generator_avoids_two_shifts_a_day_in_a_new_location(shop):  # noqa: F811
    """Mornings and afternoons for three sellers: enough people for one shift a day each."""
    add_good_practice_rules(shop["location"])
    afternoon = ShiftType.objects.create(
        location=shop["location"], name="Popołudniowa", start_time=time(14), end_time=time(22), is_closing=True
    )
    StaffingRule.objects.bulk_create(
        StaffingRule(
            company=shop["company"],
            location=shop["location"],
            weekday=weekday,
            shift_type=afternoon,
            position=shop["position"],
            count=1,
        )
        for weekday in range(7)
    )
    run = GenerationRun.objects.create(company=shop["company"], location=shop["location"])
    run.periods.set([shop["period"]])
    run = run_generation(run.pk, today=TODAY, **FAST)
    version = run.versions.get()
    worked = list(version.shifts.values_list("assignment__employee", "date"))
    assert version.scores["holes"] == 0
    assert len(worked) == len(set(worked)) == 19


class TestExistingLocations:
    def test_the_rule_comes_first_and_the_rest_keeps_its_order(self, owner, shop):  # noqa: F811
        location = shop["location"]
        for place, code in enumerate(["target_hours", "min_rest_between_shifts"], start=1):
            RuleSetting.objects.create(location=location, rule_code=code, position=place, is_hard=place == 1)
        migration.switch_on(django_apps, None)
        assert enabled(owner, "location", location) == ["one_shift_a_day", "target_hours", "min_rest_between_shifts"]
        rule = RuleSetting.objects.get(location=location, rule_code="one_shift_a_day")
        assert not rule.is_hard  # strongly avoided, not forbidden
        migration.switch_off(django_apps, None)
        rows = RuleSetting.objects.filter(location=location).order_by("position")
        assert [(row.rule_code, row.position) for row in rows] == [("target_hours", 1), ("min_rest_between_shifts", 2)]

    def test_a_location_in_a_group_follows_the_groups_new_rule(self, owner, shop):  # noqa: F811
        location = shop["location"]
        group = LocationGroup.objects.create(company=shop["company"], name="Piekarnie")
        Location.objects.filter(pk=location.pk).update(group=group)
        RuleSetting.objects.create(group=group, rule_code="fair_weekends", position=1)
        RuleSetting.objects.create(group=group, rule_code="target_hours", position=2)
        RuleSetting.objects.create(location=location, rule_code="max_shifts_per_week", position=1)
        migration.switch_on(django_apps, None)
        assert enabled(owner, "location", location) == [
            "one_shift_a_day",
            "max_shifts_per_week",
            "fair_weekends",
            "target_hours",
        ]
        assert not RuleSetting.objects.filter(location=location, rule_code="one_shift_a_day").exists()

    def test_a_group_that_never_had_rules_gets_the_starting_ones(self, owner, shop):  # noqa: F811
        company, joined = shop["company"], shop["location"]
        group = LocationGroup.objects.create(company=company, name="Piekarnie")
        created = Location.objects.create(company=company, name="Skawina", group=group)
        shop["manager"].memberships.get().locations.add(created)
        # This one had its own rules before it joined: "max_consecutive_days" changed, "fair_weekends" switched off.
        add_good_practice_rules(joined)
        RuleSetting.objects.filter(rule_code__in=["one_shift_a_day", "fair_weekends"]).delete()
        for place, row in enumerate(RuleSetting.objects.filter(location=joined).order_by("position"), start=1):
            place += place >= 3  # the place "fair_weekends" had
            RuleSetting.objects.filter(pk=row.pk).update(position=place)
        RuleSetting.objects.filter(rule_code="max_consecutive_days").update(params={"days": 4})
        Location.objects.filter(pk=joined.pk).update(group=group)
        migration.switch_on(django_apps, None)

        assert enabled(owner, "location", created) == STARTING
        assert not RuleSetting.objects.filter(location=created).exists()
        assert enabled(owner, "location", joined) == [code for code in STARTING if code != "fair_weekends"]
        own = {row.rule_code: row for row in RuleSetting.objects.filter(location=joined)}
        assert set(own) == {"max_consecutive_days", "fair_weekends"}
        assert own["max_consecutive_days"].params == {"days": 4} and not own["fair_weekends"].enabled

    def test_a_published_period_with_agreements_gets_it_too(self, shop):  # noqa: F811
        """The list a schedule was published with has no rule from after that day, so it comes from the location: a
        correction of that schedule must not put one person on the whole day."""
        add_good_practice_rules(shop["location"])
        saved = [{"code": "max_consecutive_days", "enabled": True, "is_hard": False, "params": {"days": 3}}]
        rest = [r for r in RULES if r.code not in ("max_consecutive_days", "one_shift_a_day")]
        saved += [{"code": r.code, "enabled": False, "is_hard": False, "params": dict(r.params)} for r in rest]
        AssistantRuleSet.objects.create(
            location=shop["location"],
            period=shop["period"],
            rules=saved,
            changed_codes=["max_consecutive_days"],
            consumed_at=timezone.now(),
        )
        rules = build_problem([shop["period"]], today=TODAY).problem.rules
        assert [(r.code, dict(r.params)) for r in rules] == [
            ("one_shift_a_day", {}),
            ("max_consecutive_days", {"days": 3}),
        ]
