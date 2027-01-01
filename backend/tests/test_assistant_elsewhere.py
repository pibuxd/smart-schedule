"""A command about another location of the same person: nothing is proposed in this chat, and the answer carries the
location for "Przejdź do rozmowy: …" (docs/plan.md 95)."""

import pytest

from apps.assistant import elsewhere, llm, services, written
from apps.pay.models import PositionRate
from apps.tenancy.models import Location
from tests.test_assistant import plan, rule_change
from tests.test_assistant import with_key as with_key
from tests.test_assistant_company_rules import manager_of
from tests.test_assistant_company_rules import shop as shop

pytestmark = pytest.mark.django_db

FIVE_DAYS = rule_change("max_consecutive_days", number=5)
TEXT = "W Centrum ustaw na ten okres najwyżej 5 dni z rzędu."


@pytest.fixture
def send(api, shop, with_key, monkeypatch):
    """The person writes `text` in the chat of Bibice and the everyday part answers with `answer`."""

    def go(answer, text=TEXT, user=None, settings=None, people=None):
        api.login(user or shop["manager"])
        monkeypatch.setattr(llm, "plan_command", lambda *args, **kwargs: answer)
        monkeypatch.setattr(llm, "plan_settings", lambda *args, **kwargs: settings)
        monkeypatch.setattr(llm, "plan_people", lambda *args, **kwargs: people)
        made = api.post(f"/api/locations/{shop['location'].pk}/assistant-commands", {"text": text})
        assert made.status_code == 201, made.json()
        services.run_command(made.json()["id"])
        return api.get(f"/api/assistant-commands/{made.json()['id']}").json()

    return go


def nothing_proposed(body) -> bool:
    return not body["can_apply"] and body["lines"] == [] and body["to_confirm"] == [] and body["question"] is None


class TestNamesPlace:
    @pytest.mark.parametrize(
        "name, text, here",
        [
            ("Bibice", "w Bibicach wpisz Ewę jutro na rano", "Centrum"),
            ("Zabierzów", "Poproś Zabierzów o dyspozycje na luty.", "Bibice"),
            ("Zabierzów", "w zabierzowie brakuje ludzi w sobotę", "Bibice"),
            ("Piekarnia Rynek", "na Rynku wpisz Jana na jutro", "Piekarnia Dworzec"),
            ("Piekarnia Dworzec", "zdejmij Ewę ze zmiany na dworcu", "Piekarnia Rynek"),
            ("Lokal 2", "w lokalu 2 wpisz Ewę na rano", "Lokal 1"),
        ],
    )
    def test_written(self, name, text, here):
        assert written.names_place(name, [text], apart_from=here)

    @pytest.mark.parametrize(
        "name, text, here",
        [
            ("Bibice", "wpisz Ewę jutro na rano", "Centrum"),
            ("Piekarnia Rynek", "w piekarni brakuje ludzi w sobotę", "Piekarnia Dworzec"),
            ("Lokal 2", "w lokalu brakuje ludzi, wpisz 2 osoby", "Lokal 1"),
            ("Centrum", "", "Bibice"),
        ],
    )
    def test_not_written(self, name, text, here):
        assert not written.names_place(name, [text], apart_from=here)


def test_a_change_in_another_location_is_not_proposed_here(send, shop):
    body = send(plan(reply="Ustawię 5 dni.", rule_changes=[FIVE_DAYS], other_location="Centrum"))
    assert nothing_proposed(body) and body["notes"] == [] and not body["informational"]
    assert body["reply"] == elsewhere.MOVE.format(other="Centrum", here="Bibice")
    assert body["other_location"] == {"id": str(shop["centrum"].pk), "name": "Centrum"}


def test_the_same_change_without_the_field_is_this_locations(send):
    body = send(plan(reply="Ustawię 5 dni.", rule_changes=[FIVE_DAYS]), text="Najwyżej 5 dni z rzędu.")
    assert body["lines"] and body["other_location"] is None


def test_a_manager_of_both_locations_gets_the_button_too(send, shop):
    user = manager_of(shop, shop["bibice"], shop["centrum"])
    body = send(plan(reply="", rule_changes=[FIVE_DAYS], other_location="centrum"), user=user)
    assert nothing_proposed(body) and body["other_location"]["name"] == "Centrum"


@pytest.mark.parametrize(
    "named, text",
    [
        ("Centrum", "Najwyżej 5 dni z rzędu."),  # the person did not write that name
        ("Bibice", "W Bibicach najwyżej 5 dni z rzędu."),  # the chat's own location
        ("Wieliczka", "W Wieliczce najwyżej 5 dni z rzędu."),  # no such location
        ("", TEXT),
    ],
)
def test_a_name_that_does_not_count_changes_nothing(send, named, text):
    body = send(plan(reply="Ustawię 5 dni.", rule_changes=[FIVE_DAYS], other_location=named), text=text)
    assert body["lines"] and body["other_location"] is None


def test_a_location_the_manager_does_not_manage_does_not_count(send, shop):
    user = manager_of(shop, shop["bibice"])
    body = send(plan(reply="Ustawię 5 dni.", rule_changes=[FIVE_DAYS], other_location="Centrum"), user=user)
    assert body["lines"] and body["other_location"] is None


def test_an_archived_location_does_not_count(send, shop):
    from django.utils import timezone

    Location.objects.filter(pk=shop["centrum"].pk).update(archived_at=timezone.now())
    body = send(plan(reply="Ustawię 5 dni.", rule_changes=[FIVE_DAYS], other_location="Centrum"))
    assert body["lines"] and body["other_location"] is None


def test_the_name_may_come_from_an_earlier_message_of_the_person(send):
    send(plan(reply="Dobrze."), text="Teraz o Centrum.")
    body = send(plan(reply="", rule_changes=[FIVE_DAYS], other_location="Centrum"), text="Najwyżej 5 dni z rzędu.")
    assert nothing_proposed(body) and body["other_location"]["name"] == "Centrum"


def test_what_the_settings_part_prepared_stays(send, shop):
    """Its plan names the location of every change; the rest of the message goes to the other chat."""
    closed = llm.ClosedDays(locations=["Centrum"], dates=["2027-01-02"], reopen=False, reason="")
    settings = llm.SettingsPlan(reply="Proponuję zamknięcie.", question=None, company_rules=[], closed_days=[closed])
    answer = plan(
        reply="", settings_request="zamknij Centrum 2 stycznia", rule_changes=[FIVE_DAYS], other_location="Centrum"
    )
    body = send(answer, text="W Centrum zamknij 2 stycznia i ustaw 5 dni z rzędu.", settings=settings)
    assert body["can_apply"] and body["changes_days"] and not body["changes_agreements"]
    assert body["lines"] == ["Zamknę lokal Centrum: sob. 02.01."]
    assert body["notes"][-1] == elsewhere.REST.format(other="Centrum")
    assert body["other_location"]["name"] == "Centrum"


def test_a_rate_for_another_location_is_not_proposed(send, shop):
    rate = llm.RateChange(position="Sprzedawca", person="", how="set", amount=34, since="2027-02-01")
    people = llm.PeoplePlan(reply="Proponuję stawkę.", question=None, rate_changes=[rate])
    answer = plan(reply="", people_request="sprzedawcy 34 zł", other_location="Centrum")
    body = send(answer, text="W Centrum sprzedawcy od 1 lutego 34 zł.", people=people)
    assert nothing_proposed(body) and body["reply"] == elsewhere.MOVE.format(other="Centrum", here="Bibice")
    assert not PositionRate.objects.exists()


def test_a_plain_answer_stays_with_the_button(send):
    words = "Kogoś na zmianę wpiszesz w zakładce „Grafik” tamtego lokalu."
    body = send(
        plan(reply=words, answer_source="guide", other_location="Centrum"), text="Jak wpisać kogoś na zmianę w Centrum?"
    )
    assert body["reply"] == words and body["informational"]
    assert body["other_location"]["name"] == "Centrum"


def test_a_promise_is_not_a_plain_answer(send):
    body = send(plan(reply="Proponuję wpisać Ewę w Centrum jutro na rano.", other_location="Centrum"))
    assert nothing_proposed(body) and body["reply"] == elsewhere.MOVE.format(other="Centrum", here="Bibice")


def test_an_answer_without_the_field_means_no_other_location():
    """Required in the schema (an optional field would be one too many for the API), filled in when the model left
    it out."""
    assert "other_location" in llm.CommandPlan.model_json_schema()["required"]
    assert plan().other_location == ""
