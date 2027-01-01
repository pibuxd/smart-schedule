"""The owner's assistant changes "Zasady" of several locations of the company, and reads their settings
(docs/plan.md 81). A manager's own locations: `test_assistant_own_locations.py` (95)."""

import random
from datetime import time, timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.assistant import agreements, companywide, context, llm, services, tools
from apps.assistant.models import AssistantCommand, AssistantRuleSet
from apps.rules import api as rules_api
from apps.rules.api import RuleItemIn, RulesIn
from apps.rules.models import RuleSetting
from apps.scheduling.models import SchedulePeriod
from apps.staffing.models import Position, ShiftType
from apps.tenancy import deleting as group_deleting
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Location, LocationGroup, Membership, Role
from engine.rules_catalog import RULES
from tests.conftest import next_phone
from tests.test_assistant import plan, rule_change
from tests.test_assistant import with_key as with_key
from tests.test_schedule_races import at_once, hold

pytestmark = pytest.mark.django_db


@pytest.fixture
def shop(make_company, subscribe):
    """A company with "Bibice" (the chat's), "Centrum" and "Zabierzów", each with its own seller and morning shift."""
    made = make_company("Przepiekarnia")
    subscribe(made["company"])
    made["location"].name = "Bibice"
    made["location"].save()
    made["bibice"] = made["location"]
    for name in ("Centrum", "Zabierzów"):
        location = Location.objects.create(company=made["company"], name=name)
        Position.objects.create(location=location, name="Sprzedawca")
        ShiftType.objects.create(location=location, name="Ranna", start_time=time(6), end_time=time(14))
        made[name.lower()] = location
    return made


@pytest.fixture
def foreign(make_company, subscribe):
    made = make_company("Obca")
    subscribe(made["company"])
    rule(made["location"], "max_consecutive_days", params={"days": 3})
    return made


def rule(scope, code, position=1, **more):
    field = "group" if isinstance(scope, LocationGroup) else "location"
    return RuleSetting.objects.create(**{field: scope}, rule_code=code, position=position, **more)


def owner_of(shop) -> TenantContext:
    member = Membership.objects.select_related("company", "user").get(company=shop["company"], user=shop["manager"])
    return TenantContext(company=member.company, membership=member)


def works(shop, location) -> list:
    return companywide.signature(companywide.current_items(owner_of(shop), location))


def change(*locations, copy_from="", rules=(), handover="no_change") -> llm.CompanyRules:
    return llm.CompanyRules(locations=list(locations), copy_from=copy_from, rule_changes=list(rules), handover=handover)


def ask(
    api,
    shop,
    monkeypatch,
    *changes,
    user=None,
    text="Ustaw zasady.",
    question=None,
    reply="Proponuję zmianę zasad.",
    **more,
):
    api.login(user or shop["manager"])
    monkeypatch.setattr(
        llm, "plan_command", lambda text, context, toolbox=None: plan(reply="", settings_request=text, **more)
    )
    settings = llm.SettingsPlan(reply=reply, question=question, company_rules=list(changes))
    monkeypatch.setattr(llm, "plan_settings", lambda text, asked, context, toolbox: settings)
    made = api.post(f"/api/locations/{shop['location'].pk}/assistant-commands", {"text": text})
    assert made.status_code == 201, made.json()
    services.run_command(made.json()["id"])
    return api.get(f"/api/assistant-commands/{made.json()['id']}").json()


def accept(api, body):
    return api.post(f"/api/assistant-commands/{body['id']}/apply")


def manager_of(shop, *locations):
    user = User.objects.create_user(next_phone(), first_name="Kierownik")
    Membership.objects.create(company=shop["company"], user=user, role=Role.MANAGER).locations.set(locations)
    return user


def test_all_locations_get_the_rules_of_one(api, shop, with_key, monkeypatch):
    seller = {name: str(Position.objects.get(location=shop[name]).pk) for name in ("bibice", "centrum")}
    rule(shop["bibice"], "max_consecutive_days", 1, is_hard=True, params={"days": 5})
    rule(shop["bibice"], "min_position_on_closing", 2, params={"position": seller["bibice"], "count": 2})
    Location.objects.filter(pk=shop["bibice"].pk).update(handover_without_approval=True)
    rule(shop["centrum"], "max_consecutive_days", 1, params={"days": 6})
    rule(shop["centrum"], "fair_weekends", 2)

    body = ask(api, shop, monkeypatch, change("*", copy_from="Bibice"))

    assert body["can_apply"] and body["changes_company_rules"] and body["outside_agreements"]
    assert not body["changes_agreements"]
    centrum, zabierzow = body["lines"]
    assert centrum.startswith("Centrum: ") and zabierzow.startswith("Zabierzów: ")
    assert "liczba dni: 5 (teraz 6), bez wyjątków" in centrum and "wyłączę „" in centrum
    assert "stanowisko: Sprzedawca" in centrum and "włączę „Przejęcie oddanej zmiany" in centrum
    assert body["notes"][0] == companywide.SAVED_NOTE + services.SOFT_RULES_NOTE + companywide.STRICT_RULES_NOTE
    assert works(shop, shop["centrum"])[0][2] == {"days": 6}  # nothing is saved before the owner accepts

    applied = accept(api, body)

    assert applied.status_code == 200, applied.json()
    assert applied.json()["notes"] == []
    assert works(shop, shop["centrum"]) == [
        ["max_consecutive_days", True, {"days": 5}],
        ["min_position_on_closing", False, {"position": seller["centrum"], "count": 2}],  # its own seller
    ]
    assert len(works(shop, shop["zabierzów"])) == 2
    assert not Location.objects.filter(company=shop["company"], handover_without_approval=False).exists()


def test_one_rule_in_every_location_the_current_one_too(api, shop, with_key, monkeypatch):
    rule(shop["centrum"], "fair_weekends", 1)
    body = ask(api, shop, monkeypatch, change("*", rules=[rule_change("max_consecutive_days", number=5)]))
    assert [line.split(":")[0] for line in body["lines"]] == ["Bibice", "Centrum", "Zabierzów"]
    assert accept(api, body).status_code == 200
    assert [r[0] for r in works(shop, shop["centrum"])] == ["fair_weekends", "max_consecutive_days"]
    assert works(shop, shop["bibice"]) == [["max_consecutive_days", False, {"days": 5}]]


def test_a_position_the_location_does_not_have(api, shop, with_key, monkeypatch):
    baker = Position.objects.create(location=shop["bibice"], name="Piekarz")
    rule(shop["bibice"], "min_position_on_closing", 1, params={"position": str(baker.pk)})
    rule(shop["bibice"], "fair_weekends", 2)
    body = ask(api, shop, monkeypatch, change("Centrum", copy_from="Bibice"))
    assert any(note.startswith("Centrum: zasadę „") and "bez zmian" in note for note in body["notes"])
    assert accept(api, body).status_code == 200
    assert [r[0] for r in works(shop, shop["centrum"])] == ["fair_weekends"]
    assert works(shop, shop["zabierzów"]) == []

    only = rule_change("min_position_on_closing", enabled=True, position="Piekarz")
    nowhere = ask(api, shop, monkeypatch, change("Centrum", rules=[only]))
    assert not nowhere["can_apply"] and any("Piekarz" in note for note in nowhere["notes"])


class TestWhatOnlyTheAppKnowsOfEachLocation:
    """The model sees the rules of the chat's location; on the real model its one sentence about all the locations was
    untrue for one of them (31.12.2026)."""

    SOFT = "Zasada zostaje miękka: gdy zabraknie ludzi, generator może zrobić wyjątek."

    @pytest.fixture
    def strict_in_centrum(self, shop):
        rule(shop["centrum"], "max_consecutive_days", is_hard=True, params={"days": 4})
        rule(shop["zabierzów"], "max_consecutive_days", params={"days": 6})

    def test_a_rule_that_is_strict_somewhere(self, api, shop, with_key, monkeypatch, strict_in_centrum):
        five = change("*", rules=[rule_change("max_consecutive_days", number=5)])
        body = ask(api, shop, monkeypatch, five, reply=f"Proponuję wszędzie najwyżej 5 dni z rzędu. {self.SOFT}")

        assert body["reply"] == "Proponuję wszędzie najwyżej 5 dni z rzędu."
        bibice, centrum, zabierzow = body["lines"]
        assert centrum == "Centrum: „Dni pracy z rzędu”: liczba dni: 5 (teraz 4), zostaje bez wyjątków."
        assert "wyjątk" not in bibice + zabierzow
        both = services.SOFT_RULES_NOTE + companywide.STRICT_RULES_NOTE
        assert body["notes"][0] == companywide.SAVED_NOTE + both
        assert accept(api, body).status_code == 200
        assert works(shop, shop["centrum"]) == [["max_consecutive_days", True, {"days": 5}]]

    def test_a_reply_with_nothing_else_becomes_the_apps(self, api, shop, with_key, monkeypatch, strict_in_centrum):
        five = change("*", rules=[rule_change("max_consecutive_days", number=5)])
        body = ask(api, shop, monkeypatch, five, reply=f"{self.SOFT} Dzięki temu grafik zawsze się ułoży.")
        assert body["reply"] == services.CHANGES_REPLY and body["can_apply"]

    def test_strict_everywhere_has_no_word_about_exceptions_being_made(
        self, api, shop, with_key, monkeypatch, strict_in_centrum
    ):
        strict = change("*", rules=[rule_change("max_consecutive_days", number=5, no_exceptions=True)])
        body = ask(api, shop, monkeypatch, strict, reply="Ustawię wszędzie 5 dni. W Bibicach jest już bez wyjątków.")
        assert body["reply"] == "Ustawię wszędzie 5 dni."
        assert all("bez wyjątków" in line for line in body["lines"])
        assert body["notes"][0] == companywide.SAVED_NOTE + companywide.STRICT_RULES_NOTE

    def test_except_in_one_location_is_not_about_exceptions(self, api, shop, with_key, monkeypatch):
        rule(shop["bibice"], "fair_weekends")
        reply = "Proponuję zasady jak w Bibicach, z wyjątkiem Zabierzowa."
        assert ask(api, shop, monkeypatch, change("Centrum", copy_from="Bibice"), reply=reply)["reply"] == reply

    def test_too_little_left_of_a_reply_becomes_the_apps_own_sentence(self, api, shop, with_key, monkeypatch):
        """The repeated try-out of L12 (31.12.2026): only "To zmiana „Zasad” na stałe." was left of the reply."""
        strict = change("Centrum", rules=[rule_change("fair_weekends", enabled=True, is_hard=True)])
        thin = "Ustawię tę zasadę bez wyjątków we wszystkich lokalach. To zmiana „Zasad” na stałe."
        assert ask(api, shop, monkeypatch, strict, reply=thin)["reply"] == services.CHANGES_REPLY
        enough = (
            "Ustawię tę zasadę bez wyjątków. Proponuję włączyć w lokalu Centrum zasadę o sprawiedliwych weekendach."
        )
        body = ask(api, shop, monkeypatch, strict, reply=enough)
        assert body["reply"] == "Proponuję włączyć w lokalu Centrum zasadę o sprawiedliwych weekendach."

    def test_what_was_left_out_is_never_called_everything(self, api, shop, with_key, monkeypatch):
        baker = Position.objects.create(location=shop["bibice"], name="Piekarz")
        rule(shop["bibice"], "min_position_on_closing", 1, params={"position": str(baker.pk)})
        rule(shop["bibice"], "fair_weekends", 2)
        copy = change("Centrum", copy_from="Bibice")
        said = "Przepiszę wszystkie zasady z Bibic do Centrum. Dzięki temu oba lokale będą działać tak samo."

        body = ask(api, shop, monkeypatch, copy, reply=said)

        assert body["reply"] == services.CHANGES_REPLY
        # Exactly what Centrum lacks: the model turned "stanowiska albo zmiany" into "ani stanowiska, ani zmiany".
        left_out = "Centrum: zasadę „Ktoś odpowiedzialny na zamknięciu” zostawię bez zmian, "
        left_out += "bo nie ma tam stanowiska „Piekarz”."
        assert left_out in body["notes"]
        assert accept(api, body).status_code == 200
        # The next message can ask what was left out: the history says it, in the plan's words.
        chat = {"location": shop["bibice"], "created_by": shop["manager"], "rule_set_id": body["rule_set_id"]}
        after = AssistantCommand.objects.create(text="Co pominąłeś?", **chat)
        history = context.command_history(after)
        assert '"left_out"' in history and left_out in history

        nothing = ask(api, shop, monkeypatch, change("Zabierzów", rules=[rule_change("fair_closings", enabled=True)]))
        assert accept(api, nothing).status_code == 200
        later = AssistantCommand.objects.create(text="A teraz?", **chat)
        assert context.command_history(later).count('"left_out"') == 1


def test_nothing_to_change(api, shop, with_key, monkeypatch):
    body = ask(api, shop, monkeypatch, change("Centrum", copy_from="Bibice"))
    assert not body["can_apply"] and body["lines"] == []
    assert body["notes"] == ["To już jest ustawione: „Zasady” w lokalu Centrum."]


def test_the_plan_names_only_the_rules_that_move(api, shop, with_key, monkeypatch):
    codes = ["fair_weekends", "fair_closings", "same_shift_type_in_week", "max_consecutive_days"]
    for place, code in enumerate(codes, start=1):
        rule(shop["centrum"], code, place)
    for place, code in enumerate([codes[3], *codes[:3]], start=1):
        rule(shop["bibice"], code, place)
    body = ask(api, shop, monkeypatch, change("Centrum", copy_from="Bibice"))
    assert body["lines"] == ["Centrum: „Dni pracy z rzędu”: miejsce 1 na liście (teraz 4)."]
    assert accept(api, body).status_code == 200
    assert works(shop, shop["centrum"]) == works(shop, shop["bibice"])


class TestWhoMay:
    def test_the_owner_who_manages_only_a_part_when_accepting(self, api, shop, with_key, monkeypatch):
        rule(shop["bibice"], "fair_weekends")
        body = ask(api, shop, monkeypatch, change("*", copy_from="Bibice"))
        member = Membership.objects.get(user=shop["manager"])
        member.role = Role.MANAGER
        member.save()
        member.locations.set([shop["bibice"], shop["centrum"]])
        refused = accept(api, body)
        assert refused.status_code == 403 and refused.json()["detail"] == companywide.NOT_YOURS
        assert works(shop, shop["centrum"]) == [] and works(shop, shop["zabierzów"]) == []

    def test_an_employee_never(self, shop):
        user = User.objects.create_user(next_phone(), first_name="Pracownik")
        member = Membership.objects.create(company=shop["company"], user=user, role=Role.EMPLOYEE)
        ctx = TenantContext(company=shop["company"], membership=member)
        assert not companywide.may_use(ctx) and companywide.locations_of(ctx) == []
        assert companywide.check(ctx, [change("*", copy_from="Bibice")]).reasons == [companywide.NO_RIGHT]

    def test_the_team_until_the_account_is_no_longer_theirs(self, api, shop, with_key, monkeypatch):
        rule(shop["bibice"], "fair_weekends")
        team = User.objects.create_user(next_phone(), first_name="Zespół", is_support=True)
        body = ask(api, shop, monkeypatch, change("Centrum", copy_from="Bibice"), user=team)
        assert body["can_apply"] and accept(api, body).status_code == 200
        assert len(works(shop, shop["centrum"])) == 1

        waiting = api.post(f"/api/locations/{shop['location'].pk}/assistant-commands", {"text": "Jeszcze raz"}).json()
        User.objects.filter(pk=team.pk).update(is_support=False)
        assert services.run_command(waiting["id"]) == "failed"

    def test_the_owner_gets_the_companys_locations_and_a_manager_their_own(self, api, shop, with_key, monkeypatch):
        seen = []

        def answer(text, context, toolbox=None):
            seen.append((context, toolbox))
            return plan()

        for user in (shop["manager"], manager_of(shop, shop["bibice"], shop["centrum"])):
            api.login(user)
            monkeypatch.setattr(llm, "plan_command", answer)
            path = f"/api/locations/{shop['location'].pk}/assistant-commands"
            services.run_command(api.post(path, {"text": "Jakie mamy zasady?"}).json()["id"])
        (context, box), (managers_context, managers_box) = seen
        assert "Lokale firmy (" in context and "- Zabierzów (bez grupy;" in context
        assert "Lokale firmy (" not in managers_context and "Zabierzów" not in managers_context
        assert "Twoje lokale (" in managers_context and "- Centrum (bez grupy;" in managers_context
        for one in (box, managers_box):
            assert "location" in str(
                next(d for d in one.definitions() if d["name"] == "location_rules")["input_schema"]
            )
        assert not managers_box.run("location_rules", {"location": "Centrum"})[1]
        text, error = managers_box.run("location_rules", {"location": "Zabierzów"})
        assert error and text == "Błąd: nie ma takiego lokalu na liście. Lokale: Bibice, Centrum."


class TestOtherCompanies:
    def test_another_companys_location_is_unknown_in_a_plan(self, api, shop, foreign, with_key, monkeypatch):
        """Also for the team, whose account may open both companies."""
        team = User.objects.create_user(next_phone(), first_name="Zespół", is_support=True)
        theirs = foreign["location"].name
        for user in (shop["manager"], team):
            for wanted in (change("Centrum", copy_from=theirs), change(theirs, copy_from="Bibice")):
                body = ask(api, shop, monkeypatch, wanted, user=user)
                assert not body["can_apply"]
                assert body["notes"] == [
                    f"W tej firmie nie ma lokalu „{theirs}”. Lokale firmy: Bibice, Centrum, Zabierzów."
                ]

    def test_everywhere_means_this_company(self, api, shop, foreign, with_key, monkeypatch):
        team = User.objects.create_user(next_phone(), first_name="Zespół", is_support=True)
        body = ask(
            api, shop, monkeypatch, change("*", rules=[rule_change("max_consecutive_days", number=5)]), user=team
        )
        assert len(body["lines"]) == 3 and accept(api, body).status_code == 200
        assert RuleSetting.objects.get(location=foreign["location"]).params == {"days": 3}

    def test_a_plan_with_another_companys_id_saves_nothing(self, api, shop, foreign, with_key, monkeypatch):
        body = ask(api, shop, monkeypatch, change("*", rules=[rule_change("max_consecutive_days", number=5)]))
        command = AssistantCommand.objects.get(pk=body["id"])
        command.plan["company_rules"][-1]["location"] = str(foreign["location"].pk)
        command.save()
        assert accept(api, body).status_code == 409
        assert works(shop, shop["bibice"]) == []
        assert RuleSetting.objects.get(location=foreign["location"]).params == {"days": 3}

    def test_reading_stays_in_the_company(self, api, shop, foreign, with_key, monkeypatch):
        rule(shop["centrum"], "max_consecutive_days", params={"days": 4})
        team = User.objects.create_user(next_phone(), first_name="Zespół", is_support=True)
        for user in (shop["manager"], team):
            boxes = []
            api.login(user)
            monkeypatch.setattr(llm, "plan_command", lambda t, c, toolbox=None, b=boxes: b.append(toolbox) or plan())
            path = f"/api/locations/{shop['location'].pk}/assistant-commands"
            services.run_command(api.post(path, {"text": "Jakie zasady są w Centrum?"}).json()["id"])
            [box] = boxes
            text, error = box.run("location_rules", {"location": "centrum"})
            assert not error and '"name":"Centrum"' in text.replace(": ", ":")
            text, error = box.run("location_setup", {"location": None})
            assert not error
            for name in ("location_rules", "location_setup"):
                for wanted in (foreign["location"].name, str(foreign["location"].pk)):
                    text, error = box.run(name, {"location": wanted})
                    assert error and text.startswith("Błąd: nie ma takiego lokalu na liście.")


class TestSavedTogetherOrNotAtAll:
    @pytest.fixture
    def body(self, api, shop, with_key, monkeypatch):
        rule(shop["bibice"], "fair_weekends")
        return ask(api, shop, monkeypatch, change("*", copy_from="Bibice"))

    def test_rules_changed_meanwhile(self, api, shop, body):
        rule(shop["zabierzów"], "max_consecutive_days")
        answer = accept(api, body)
        assert answer.status_code == 409 and "Zabierzów" in answer.json()["detail"]
        assert works(shop, shop["centrum"]) == []

    def test_a_location_archived_meanwhile(self, api, shop, body):
        Location.objects.filter(pk=shop["zabierzów"].pk).update(archived_at=timezone.now())
        assert accept(api, body).status_code == 409 and works(shop, shop["centrum"]) == []

    def test_a_company_without_access(self, api, shop, body):
        from apps.billing.models import Subscription

        Subscription.objects.filter(company=shop["company"]).update(ends_at=timezone.now() - timedelta(days=30))
        assert accept(api, body).status_code == 402 and works(shop, shop["centrum"]) == []


def test_what_was_agreed_for_a_period_still_counts_there(api, shop, with_key, monkeypatch):
    start = timezone.localdate() + timedelta(days=5)
    period = SchedulePeriod.objects.create(location=shop["centrum"], start=start, end=start + timedelta(days=6))
    AssistantRuleSet.objects.create(
        location=shop["centrum"], period=period, rules=[], changed_codes=["max_consecutive_days"]
    )
    body = ask(api, shop, monkeypatch, change("Centrum", rules=[rule_change("max_consecutive_days", number=5)]))
    assert any("Centrum: „Ustalenia” na okres" in note for note in body["notes"])


class TestGroups:
    def test_a_location_of_the_group_keeps_following_it_where_it_can(self, api, shop, with_key, monkeypatch):
        group = LocationGroup.objects.create(company=shop["company"], name="Piekarnie")
        Location.objects.filter(company=shop["company"]).update(group=group)
        rule(group, "max_consecutive_days", 1, params={"days": 6})
        rule(group, "fair_weekends", 2)
        shop["bibice"].refresh_from_db()
        rule(shop["bibice"], "max_consecutive_days", 1, params={"days": 5})
        body = ask(api, shop, monkeypatch, change("Centrum", copy_from="Bibice"))
        assert any(note.startswith("W grupie lokali: Centrum.") for note in body["notes"])
        assert accept(api, body).status_code == 200
        shop["centrum"].refresh_from_db()
        assert works(shop, shop["centrum"]) == works(shop, shop["bibice"])
        own = RuleSetting.objects.filter(location=shop["centrum"])
        assert [row.rule_code for row in own] == ["max_consecutive_days"]
        assert RuleSetting.objects.filter(group=group).count() == 2

    def test_any_list_can_be_saved_in_any_location(self, shop):
        """Whatever the group and the location had, the saved list is exactly the wanted one."""
        codes = [r.code for r in RULES if not {"position", "shift_type"} & set(r.params)]
        group = LocationGroup.objects.create(company=shop["company"], name="Piekarnie")
        Location.objects.filter(pk=shop["centrum"].pk).update(group=group)
        shop["centrum"].refresh_from_db()
        ctx, dice = owner_of(shop), random.Random(81)

        def fill(scope):
            for place, code in enumerate(dice.sample(codes, dice.randint(0, len(codes))), start=1):
                rule(scope, code, place, enabled=dice.random() < 0.7, is_hard=False)

        for _ in range(25):
            RuleSetting.objects.filter(company=shop["company"]).delete()
            for scope in (group, shop["centrum"], shop["bibice"]):
                fill(scope)
            wanted = companywide.current_items(ctx, shop["bibice"])
            names = [companywide.Names.of(ctx, shop[n]) for n in ("bibice", "centrum")]
            before = companywide.current_items(ctx, shop["centrum"])
            items, left_out = companywide.copied(wanted, names[0], before, names[1])
            assert left_out == {}
            companywide.save(ctx, shop["centrum"], [item.model_dump(mode="json") for item in items])
            assert works(shop, shop["centrum"]) == works(shop, shop["bibice"])


def test_the_owners_tools_differ_only_by_the_location():
    changed = [t.name for t, was in zip(tools.OWNER_TOOLS, tools.MANAGER_TOOLS, strict=True) if t != was]
    assert sorted(changed) == ["change_history", "location_periods", "location_rules", "location_setup", "needed_hours"]


def test_the_owner_reads_periods_and_schedules_of_every_location(shop, foreign):
    """ "Usuń wszystkie grafiki na styczeń" about the whole company: the assistant can name each of them."""
    from apps.scheduling.models import ScheduleVersion

    start = timezone.localdate().replace(day=1)
    periods = {
        name: SchedulePeriod.objects.create(location=place, start=start, end=start + timedelta(days=6))
        for name, place in (("centrum", shop["centrum"]), ("foreign", foreign["location"]))
    }
    version = ScheduleVersion.objects.create(period=periods["centrum"], number=1)
    hidden = ScheduleVersion.objects.create(period=periods["foreign"], number=1)
    box = tools.manager_toolbox(
        shop["manager"], shop["company"].pk, shop["bibice"].pk, locations={"Centrum": str(shop["centrum"].pk)}
    )

    text, failed = box.run("location_periods", {"location": "Centrum"})

    assert not failed and str(version.pk) in text
    assert not box.run("schedule_version", {"version_id": str(version.pk)})[1]
    assert box.run("schedule_version", {"version_id": str(hidden.pk)})[1]
    assert box.run("location_periods", {"location": "Obca"})[1]


@pytest.mark.django_db(transaction=True)
class TestTwoSavesAtOnce:
    """The plan is accepted in the second in which somebody saves the same rules on their screen: one waits for the
    other. Never a deadlock, which would be an error 500 for one of them."""

    @pytest.fixture
    def body(self, api, shop, with_key, monkeypatch):
        rule(shop["bibice"], "max_consecutive_days", params={"days": 5})
        shop["group"] = LocationGroup.objects.create(company=shop["company"], name="Krakowskie")
        rule(shop["group"], "fair_closings")
        Location.objects.filter(pk__in=[shop["bibice"].pk, shop["centrum"].pk]).update(group=shop["group"])
        return ask(api, shop, monkeypatch, change("*", rules=[rule_change("max_consecutive_days", number=4)]))

    def screen(self, shop, scope, obj):
        obj = type(obj).objects.get(pk=obj.pk)
        items = [RuleItemIn(code="fair_weekends", enabled=True)]
        rules_api.save_rules(rules_api._Scope(owner_of(shop), scope, obj), RulesIn(items=items))
        return 200

    def accepted(self, shop, body):
        services.apply_command(owner_of(shop), AssistantCommand.objects.get(pk=body["id"]))
        return 200

    @pytest.mark.parametrize("name", ["bibice", "centrum", "zabierzów", "group"])
    def test_the_screen_first(self, shop, body, monkeypatch, name):
        saving = hold(monkeypatch, rules_api, "_clean_items")
        scope = "group" if name == "group" else "location"

        def accept_meanwhile():
            assert saving.wait(20)
            return self.accepted(shop, body)

        assert at_once(lambda: self.screen(shop, scope, shop[name]), accept_meanwhile) == (200, 409)
        # The screen's list is saved, and nothing of the plan in any location.
        assert not RuleSetting.objects.filter(company=shop["company"], params={"days": 4}).exists()
        assert RuleSetting.objects.filter(**{scope: shop[name]}, rule_code="fair_weekends").exists()
        assert AssistantCommand.objects.get(pk=body["id"]).status == "ready"

    @pytest.mark.parametrize("name", ["bibice", "centrum", "zabierzów", "group"])
    def test_the_plan_first(self, shop, body, monkeypatch, name):
        saving = hold(monkeypatch, companywide, "save")
        scope = "group" if name == "group" else "location"

        def save_meanwhile():
            assert saving.wait(20)
            return self.screen(shop, scope, shop[name])

        assert at_once(lambda: self.accepted(shop, body), save_meanwhile) == (200, 200)
        saved = RuleSetting.objects.filter(company=shop["company"], params={"days": 4})
        assert saved.count() == (3 if name == "group" else 2)

    def test_the_group_is_deleted_first(self, api, shop, body, monkeypatch):
        deleting = hold(monkeypatch, group_deleting, "leave_group", before=True)

        def accept_meanwhile():
            assert deleting.wait(20)
            return self.accepted(shop, body)

        delete = lambda: api.client.delete(f"/api/groups/{shop['group'].pk}").status_code  # noqa: E731
        # Each location keeps the rules the group gave it, so the plan still says the truth.
        assert at_once(delete, accept_meanwhile) == (200, 200)

    def test_the_group_is_deleted_second(self, api, shop, body, monkeypatch):
        saving = hold(monkeypatch, agreements, "lock_location")

        def delete_meanwhile():
            assert saving.wait(20)
            return api.client.delete(f"/api/groups/{shop['group'].pk}").status_code

        assert at_once(lambda: self.accepted(shop, body), delete_meanwhile) == (200, 200)
