"""One list of what the manager's assistant can do, its two parts behind one chat, and plans that never overwrite a rule
changed meanwhile (docs/plan.md 88)."""

import pytest

from apps.accounts.models import User
from apps.assistant import actions, companywide, llm, services, tools
from apps.assistant.models import AssistantCommand, ManagerInstruction
from apps.rules.models import RuleSetting
from apps.tenancy.models import Membership, Role
from tests.conftest import next_phone
from tests.test_assistant import instruction, plan, rule_change, run
from tests.test_assistant import with_key as with_key
from tests.test_assistant_company_rules import accept, change, rule, works
from tests.test_assistant_company_rules import shop as shop

pytestmark = pytest.mark.django_db
ANSWERS = {
    actions.Part.EVERYDAY: llm.CommandPlan,
    actions.Part.SETTINGS: llm.SettingsPlan,
    actions.Part.PEOPLE: llm.PeoplePlan,
}


@pytest.mark.parametrize("action", actions.ACTIONS, ids=lambda action: action.name)
def test_only_its_own_part_can_express_an_action(action):
    for part, answer in ANSWERS.items():
        has = [name for name in action.answers if name in answer.model_fields]
        assert has == (list(action.answers) if part == action.part else [])


def test_every_field_that_changes_something_is_on_the_list():
    words = {
        "answer_source",
        "topic",
        "reply",
        "question",
        "settings_request",
        "about_rules",
        "people_request",
        "other_location",
        "leaves_asked",
    }
    listed = {name for action in actions.ACTIONS for name in action.answers}
    assert {name for answer in ANSWERS.values() for name in answer.model_fields} - words == listed


def test_a_plan_has_every_key_of_the_list(api, shop, with_key, monkeypatch):
    api.login(shop["manager"])
    body = run(api, shop, monkeypatch, plan(rule_changes=[rule_change("max_consecutive_days", number=5)]))
    saved = AssistantCommand.objects.get(pk=body["id"]).plan
    assert {key for action in actions.ACTIONS for key in action.plan} <= set(saved)
    assert [action.name for action in actions.in_plan(saved)] == ["agreements"]
    assert not actions.outside_agreements(saved)


class TestTwoParts:
    @pytest.fixture
    def talk(self, api, shop, with_key, monkeypatch):
        """Sends a message; the second part answers with `changes` and its calls are kept in `talk.asked`."""

        def send(answer, *changes, user=None, fails=False, **said):
            def settings(text, asked, context, toolbox):
                send.asked.append((text, asked, context, toolbox))
                if fails:
                    raise llm.AssistantError("down")
                words = {"reply": "Proponuję zmianę zasad.", "question": None, **said}
                return llm.SettingsPlan(**words, company_rules=list(changes))

            api.login(user or shop["manager"])
            monkeypatch.setattr(llm, "plan_command", lambda text, context, toolbox=None: answer)
            monkeypatch.setattr(llm, "plan_settings", settings)
            path = f"/api/locations/{shop['location'].pk}/assistant-commands"
            made = api.post(path, {"text": "Zasady jak w Bibicach i osobno Pracownik."}).json()
            services.run_command(made["id"])
            return api.get(f"/api/assistant-commands/{made['id']}").json()

        send.asked = []
        return send

    def test_an_ordinary_message_never_reaches_the_settings(self, talk):
        body = talk(plan(rule_changes=[rule_change("max_consecutive_days", number=5)]))
        assert talk.asked == [] and body["can_apply"] and not body["changes_company_rules"]

    def test_both_parts_make_one_plan(self, api, shop, talk):
        rule(shop["bibice"], "fair_weekends")
        person = instruction(type="wolne_dni", person="Pracownik", weekdays=[7])
        everyday = plan(reply="Proponuję preferencję.", new_instructions=[person], settings_request="jak w Bibicach")

        body = talk(everyday, change("Centrum", copy_from="Bibice"))

        [(_, asked, context, toolbox)] = talk.asked
        assert asked == "jak w Bibicach" and "- Zabierzów (bez grupy" in context and "[fair_weekends]" in context
        assert [tool.name for tool in toolbox.tools] == list(tools.LOCATION_SETTINGS)
        assert len(body["lines"]) == 2 and body["changes_company_rules"] and body["changes_agreements"]
        assert body["reply"] == "Proponuję preferencję. Proponuję zmianę zasad."
        assert accept(api, body).status_code == 200
        assert works(shop, shop["centrum"]) == works(shop, shop["bibice"])
        assert ManagerInstruction.objects.count() == 1

    def test_a_manager_gets_the_rules_of_their_location_from_the_second_part_too(self, shop, talk):
        user = User.objects.create_user(next_phone(), first_name="Kierownik")
        Membership.objects.create(company=shop["company"], user=user, role=Role.MANAGER).locations.add(shop["bibice"])
        five = change("*", rules=[rule_change("max_consecutive_days", number=5)])
        body = talk(plan(reply="", settings_request="u nas na stałe 5 dni z rzędu"), five, user=user)
        assert body["can_apply"] and body["changes_company_rules"] and not body["changes_agreements"]
        assert [line.split(":")[0] for line in body["lines"]] == ["Bibice"]  # "*" is what this manager manages
        other = talk(plan(reply="", settings_request="w Centrum 5 dni"), change("Centrum", copy_from=""), user=user)
        assert not other["can_apply"] and other["notes"] == ["Nie prowadzisz lokalu „Centrum”. Twoje lokale: Bibice."]

    def test_a_manager_who_asks_about_something_else_hears_no_word_about_rules(self, shop, talk):
        """ "Od lutego w każdy piątek mają być 3 osoby na popołudniu": the staffing of every week is not changed in the
        chat, and the answer says where it is. The refusal about "Zasady" stood there instead (try-out of 1.01.2027)."""
        user = User.objects.create_user(next_phone(), first_name="Kierownik")
        Membership.objects.create(company=shop["company"], user=user, role=Role.MANAGER).locations.add(shop["bibice"])
        where = "Stałą obsadę tygodnia zmienisz w „Ustawieniach lokalu”, w części „Obsada”."
        body = talk(plan(reply="", settings_request="w każdy piątek 3 osoby na popołudniu"), user=user, reply=where)
        assert body["reply"] == where and body["notes"] == [] and not body["can_apply"]
        assert body["status"] == "ready" and body["question"] is None

    def test_without_the_right_the_refusal_comes_whatever_the_second_part_says(self, shop, talk, monkeypatch):
        """The settings part only says that the message is about "Zasady". In the try-out of 1.01.2027 its question
        about a location it could not see stood in place of the refusal."""
        monkeypatch.setattr(companywide, "locations_of", lambda ctx: [])
        asked = plan(reply="", settings_request="we wszystkich lokalach")
        for said in ({}, {"question": "Nie ma w tej firmie lokalu Bibice. O który lokal chodzi?"}):
            body = talk(asked, about_rules=True, **said)
            assert not body["can_apply"] and body["notes"] == [companywide.NO_RIGHT]
            assert body["question"] is None

    def test_no_half_of_a_plan_when_the_second_part_fails(self, talk):
        body = talk(
            plan(rule_changes=[rule_change("max_consecutive_days", number=5)], settings_request="wszędzie"),
            fails=True,
        )
        assert body["status"] == "failed" and body["lines"] == []


class TestARuleChangedMeanwhile:
    @pytest.fixture
    def propose(self, api, shop, with_key, monkeypatch):
        rule(shop["bibice"], "max_consecutive_days", 1, params={"days": 6})
        rule(shop["bibice"], "fair_weekends", 2)
        rule(shop["bibice"], "fair_closings", 3)
        api.login(shop["manager"])
        return lambda *changes: run(api, shop, monkeypatch, plan(rule_changes=list(changes)))

    def test_the_same_rule(self, api, shop, propose):
        body = propose(rule_change("max_consecutive_days", number=5))
        RuleSetting.objects.filter(rule_code="max_consecutive_days").update(params={"days": 3})
        answer = accept(api, body)
        assert answer.status_code == 409 and answer.json()["detail"] == services.STALE_RULES
        assert api.get(f"/api/assistant-commands/{body['id']}").json()["status"] == "ready"

    def test_the_same_rule_through_another_accepted_plan(self, api, propose):
        first, second = (propose(rule_change("max_consecutive_days", number=n)) for n in (5, 4))
        assert accept(api, second).status_code == 200
        assert accept(api, first).status_code == 409

    def test_another_rule_does_not_matter(self, api, propose):
        body = propose(rule_change("max_consecutive_days", number=5))
        RuleSetting.objects.filter(rule_code="fair_weekends").update(enabled=False)
        assert accept(api, body).status_code == 200

    def test_the_order_when_the_plan_names_a_place(self, api, propose):
        body = propose(rule_change("fair_closings", place=1))
        RuleSetting.objects.filter(rule_code="fair_weekends").update(position=9)
        assert accept(api, body).status_code == 409

    def test_a_plan_from_before_this_check_can_still_be_accepted(self, api, propose):
        body = propose(rule_change("max_consecutive_days", number=5))
        command = AssistantCommand.objects.get(pk=body["id"])
        del command.plan["rules_before"]
        command.save()
        assert accept(api, body).status_code == 200


class TestOutcome:
    """What the chat says under an accepted or a dismissed plan comes from the list (docs/plan.md 99)."""

    APPLIED, DISMISSED, READY = (
        AssistantCommand.Status.APPLIED,
        AssistantCommand.Status.DISMISSED,
        AssistantCommand.Status.READY,
    )

    @staticmethod
    def of(*names, **more):
        """A plan that does the named actions."""
        made = {actions.BY_NAME[name].plan[0]: [{"mode": "draft"}] for name in names}
        return {**made, **more}

    def test_every_ordinary_action_has_its_sentence(self):
        silent = [action.name for action in actions.ACTIONS if not action.button and action.after is None]
        assert silent == ["arrange"]  # its screen shows the progress of the arranging instead
        for action in actions.ACTIONS:
            if action.button or action.after is None:
                continue
            [web] = actions.outcome(self.of(action.name), self.APPLIED)
            [phone] = actions.outcome(self.of(action.name), self.APPLIED, on_phone=True)
            assert web.endswith(".") and phone.endswith(".") and "na stronie" not in web

    def test_nothing_while_the_plan_waits(self):
        assert actions.outcome(self.of("hours", "availability"), self.READY) == []
        assert actions.outcome(None, self.APPLIED) == []

    def test_the_phone_says_where_on_the_website(self):
        plan_ = self.of("availability")
        assert actions.outcome(plan_, self.APPLIED) == ["Dyspozycje są zmienione. Zobaczysz je w „Dyspozycjach”."]
        assert actions.outcome(plan_, self.APPLIED, on_phone=True) == [
            "Dyspozycje są zmienione. Zobaczysz je na stronie, w „Dyspozycjach”."
        ]

    def test_an_app_with_the_screen_reads_the_words_of_the_website(self):
        leaves, days = self.of("leaves"), self.of("availability")
        older, newer = {"confirm", "leave"}, {"confirm", "leave", "manager_leaves"}
        assert actions.outcome(leaves, self.APPLIED, on_phone=True, app_shows=older) == [
            "Decyzja o urlopie zapisana. Zobaczysz ją na stronie, w „Urlopach”."
        ]
        assert actions.outcome(leaves, self.APPLIED, on_phone=True, app_shows=newer) == [
            "Decyzja o urlopie zapisana. Zobaczysz ją w „Urlopach”."
        ]
        # "Dyspozycje" are on the website for every app.
        assert "na stronie" in actions.outcome(days, self.APPLIED, on_phone=True, app_shows=newer)[0]

    def test_agreements_and_hours_share_one_sentence(self):
        assert actions.outcome(self.of("agreements", "hours"), self.APPLIED) == [actions.AGREEMENTS_AND_HOURS.web]
        assert actions.outcome(self.of("agreements", "hours", "reminder"), self.APPLIED, on_phone=True) == [
            actions.AGREEMENTS_AND_HOURS.phone,
            "Przypomnienie wysłane.",
        ]
        assert actions.outcome(self.of("hours"), self.APPLIED) == [
            "Zapisane. Godziny liczą się od razu, zobaczysz je w „Godzinach”."
        ]
        assert actions.outcome(self.of("agreements"), self.APPLIED) == [
            "Zapisane w ustaleniach. Tam możesz je zmienić albo usunąć."
        ]

    def test_shifts_say_whether_people_see_the_change(self):
        assert actions.outcome({"shifts": [{"mode": "published"}]}, self.APPLIED) == [actions.PUBLISHED_CHANGED]
        [draft] = actions.outcome({"shifts": [{"mode": "published"}, {"mode": "draft"}]}, self.APPLIED)
        assert draft.startswith("Zapisane w szkicu, w „Grafiku”.")

    def test_an_entry_with_its_own_button_says_its_own(self):
        entry = actions.sensitive_entry("Zmienię stawkę.")
        assert actions.outcome({"rates": [entry]}, self.APPLIED) == []
        assert actions.outcome({"rates": [entry], "positions": [{"name": "Kasjer"}]}, self.APPLIED) == [
            actions.BY_NAME["positions"].after.web
        ]

    def test_a_dismissed_plan(self):
        assert actions.outcome(self.of("agreements", "arrange"), self.DISMISSED) == [actions.DISMISSED_SETTINGS]
        assert actions.outcome(self.of("agreements", "availability"), self.DISMISSED) == [actions.DISMISSED]
        assert actions.outcome(self.of("leaves"), self.DISMISSED, on_phone=True) == [actions.DISMISSED]
        done = {**actions.sensitive_entry("Zmienię stawkę."), "confirmed_at": "2027-01-01T10:00:00+00:00"}
        assert actions.outcome({"rates": [done], "positions": [{"name": "Kasjer"}]}, self.DISMISSED) == [
            actions.DISMISSED_REST
        ]

    def test_the_api_words_it_for_the_screen_that_asks(self, api, shop, with_key, monkeypatch):
        from tests.test_assistant_sensitive import on_a_phone

        api.login(shop["manager"])
        body = run(api, shop, monkeypatch, plan(rule_changes=[rule_change("max_consecutive_days", number=5)]))
        assert body["outcome"] == [] and body["changes_agreements"]

        body = accept(api, body).json()
        assert body["outcome"] == ["Zapisane w ustaleniach. Tam możesz je zmienić albo usunąć."]

        on_phone = on_a_phone(shop["manager"], "confirm").get(f"/api/assistant-commands/{body['id']}").json()
        assert on_phone["outcome"] == ["Zapisane w ustaleniach. Zmienisz je albo usuniesz na stronie, w „Ustaleniach”."]
        assert on_phone["changes_agreements"]  # an older app still reads the old fields
