"""A manager's assistant changes "Zasady" of the locations they manage, one or several with one plan, and reads their
settings (docs/plan.md 95)."""

import pytest

from apps.assistant import companywide, llm, services
from apps.assistant.models import AssistantRuleSet
from apps.history.models import ChangeRecord
from apps.rules.models import RuleSetting
from apps.tenancy.models import Membership
from tests.test_assistant import plan, rule_change
from tests.test_assistant import with_key as with_key
from tests.test_assistant_company_rules import accept, ask, change, manager_of, rule, works
from tests.test_assistant_company_rules import shop as shop

pytestmark = pytest.mark.django_db

FIVE_DAYS = rule_change("max_consecutive_days", number=5)


def days(location) -> list[int]:
    rows = RuleSetting.objects.filter(location=location, rule_code="max_consecutive_days", enabled=True)
    return [row.params["days"] for row in rows]


def test_everywhere_is_the_managers_own_locations(api, shop, with_key, monkeypatch):
    user = manager_of(shop, shop["bibice"], shop["centrum"])
    body = ask(api, shop, monkeypatch, change("*", rules=[FIVE_DAYS]), user=user)
    assert [line.split(":")[0] for line in body["lines"]] == ["Bibice", "Centrum"]
    assert companywide.ONLY_YOURS.format(names="Bibice, Centrum") in body["notes"]
    assert body["can_apply"] and body["changes_company_rules"]
    assert accept(api, body).status_code == 200
    assert days(shop["bibice"]) == [5] and days(shop["centrum"]) == [5] and days(shop["zabierzów"]) == []
    # "Zasady" for good, not the agreements of a period; and a line in "Historia zmian" for each location.
    assert not AssistantRuleSet.objects.filter(location=shop["bibice"], changed_codes__len__gt=0).exists()
    assert ChangeRecord.objects.filter(kind="rules", by=user).count() == 2


@pytest.mark.parametrize(
    ("text", "noted"),
    [
        ("W każdym moim lokalu najwyżej 5 dni pracy z rzędu, na stałe", True),
        ("we wszystkich moich lokalach 5 dni z rzędu", True),
        ("Wszędzie najwyżej 5 dni z rzędu", True),
        ("we wszystkich", True),
        ("W Bibicach i w Centrum najwyżej 5 dni z rzędu", False),
        ("W Bibicach i w Centrum zmień wszystkie zasady o dniach z rzędu na 5", False),
    ],
)
def test_every_location_is_said_also_when_the_model_lists_the_names(api, shop, with_key, monkeypatch, text, noted):
    """L16, 2 times of 4 (1.01.2027): the plan was right, but did not say which locations "każdym" means."""
    user = manager_of(shop, shop["bibice"], shop["centrum"])
    body = ask(api, shop, monkeypatch, change("Bibice", "Centrum", rules=[FIVE_DAYS]), user=user, text=text)
    assert body["can_apply"] and len(body["lines"]) == 2
    assert (companywide.ONLY_YOURS.format(names="Bibice, Centrum") in body["notes"]) is noted


def test_the_owners_everywhere_needs_no_such_note(api, shop, with_key, monkeypatch):
    body = ask(api, shop, monkeypatch, change("*", rules=[FIVE_DAYS]))
    assert len(body["lines"]) == 3 and not any("które prowadzisz" in note for note in body["notes"])


def test_a_manager_of_every_location_gets_no_note_either(api, shop, with_key, monkeypatch):
    user = manager_of(shop, shop["bibice"], shop["centrum"], shop["zabierzów"])
    body = ask(api, shop, monkeypatch, change("*", rules=[FIVE_DAYS]), user=user)
    assert len(body["lines"]) == 3 and not any("które prowadzisz" in note for note in body["notes"])


def test_one_location_of_a_manager_for_good(api, shop, with_key, monkeypatch):
    user = manager_of(shop, shop["bibice"])
    body = ask(api, shop, monkeypatch, change("Bibice", rules=[FIVE_DAYS]), user=user)
    assert body["can_apply"] and body["lines"][0].startswith("Bibice: ")
    assert accept(api, body).status_code == 200
    assert days(shop["bibice"]) == [5]


@pytest.mark.parametrize("wanted", [("Zabierzów", ""), ("Centrum", "Zabierzów")])
def test_a_location_the_manager_does_not_manage(api, shop, with_key, monkeypatch, wanted):
    rule(shop["zabierzów"], "fair_weekends")
    user = manager_of(shop, shop["bibice"], shop["centrum"])
    target, source = wanted
    body = ask(api, shop, monkeypatch, change(target, copy_from=source, rules=[FIVE_DAYS]), user=user)
    assert not body["can_apply"] and body["lines"] == []
    assert body["notes"] == ["Nie prowadzisz lokalu „Zabierzów”. Twoje lokale: Bibice, Centrum."]
    assert works(shop, shop["centrum"]) == []


def test_a_location_taken_away_before_accepting_saves_nothing(api, shop, with_key, monkeypatch):
    user = manager_of(shop, shop["bibice"], shop["centrum"])
    body = ask(api, shop, monkeypatch, change("*", rules=[FIVE_DAYS]), user=user)
    Membership.objects.get(user=user).locations.set([shop["bibice"]])
    refused = accept(api, body)
    assert refused.status_code == 403 and refused.json()["detail"] == companywide.NOT_YOURS
    assert days(shop["bibice"]) == [] and days(shop["centrum"]) == []


def test_a_plan_changed_to_a_location_of_somebody_else_saves_nothing(api, shop, with_key, monkeypatch):
    from apps.assistant.models import AssistantCommand

    user = manager_of(shop, shop["bibice"], shop["centrum"])
    body = ask(api, shop, monkeypatch, change("Centrum", rules=[FIVE_DAYS]), user=user)
    command = AssistantCommand.objects.get(pk=body["id"])
    command.plan["company_rules"][0]["location"] = str(shop["zabierzów"].pk)
    command.save()
    assert accept(api, body).status_code == 403
    assert days(shop["zabierzów"]) == [] and days(shop["centrum"]) == []


def test_the_settings_part_gets_the_catalog_and_only_the_managers_locations(api, shop, with_key, monkeypatch):
    seen = {}
    user = manager_of(shop, shop["bibice"], shop["centrum"])
    api.login(user)
    monkeypatch.setattr(llm, "plan_command", lambda text, context, toolbox=None: plan(reply="", settings_request=text))

    def settings(text, asked, context, toolbox):
        seen.update(context=context, tools=[d["name"] for d in toolbox.definitions()], box=toolbox)
        return llm.SettingsPlan(reply="", question=None, company_rules=[])

    monkeypatch.setattr(llm, "plan_settings", settings)
    made = api.post(f"/api/locations/{shop['location'].pk}/assistant-commands", {"text": "U nas na stałe 5 dni."})
    services.run_command(made.json()["id"])
    assert "Twoje lokale (" in seen["context"] and "Katalog zasad" in seen["context"]
    assert "Zabierzów" not in seen["context"]
    assert sorted(seen["tools"]) == ["location_rules", "location_setup"]
    assert seen["box"].run("location_rules", {"location": "Zabierzów"})[1]


def test_a_manager_of_one_location_gets_no_tools_for_other_locations(api, shop, with_key, monkeypatch):
    boxes = []
    api.login(manager_of(shop, shop["bibice"]))
    monkeypatch.setattr(llm, "plan_command", lambda t, c, toolbox=None: boxes.append((c, toolbox)) or plan())
    made = api.post(f"/api/locations/{shop['location'].pk}/assistant-commands", {"text": "Jakie mamy zasady?"})
    services.run_command(made.json()["id"])
    [(context, box)] = boxes
    schema = next(d for d in box.definitions() if d["name"] == "location_rules")["input_schema"]
    assert "location" not in schema["properties"]
    assert "Twoje lokale (" in context and "- Bibice (" in context and "Centrum" not in context
