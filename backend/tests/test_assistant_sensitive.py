"""Changes that never hide in a longer plan: each has a button of its own (docs/plan.md 90). The first kind is inviting
a manager."""

from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from apps.assistant import actions, llm, services
from apps.assistant import api as assistant_api
from apps.assistant.models import AssistantCommand
from apps.tenancy.context import TenantContext
from apps.tenancy.invitations import create_invitation
from apps.tenancy.models import Invitation, Membership, Role
from tests.conftest import at_once
from tests.test_assistant_invites import a as a
from tests.test_assistant_invites import person, plan
from tests.test_assistant_invites import with_key as with_key

pytestmark = pytest.mark.django_db
TEXT = "Zaproś Annę 512 345 678 na kasę, a Jan 600 100 200 niech będzie kierownikiem"
ANNA, JAN = "+48512345678", "+48600100200"


@pytest.fixture
def say(api, a, with_key, monkeypatch):
    """The owner writes `text`; the model answers with these people to invite."""

    def send(*people, text=TEXT):
        monkeypatch.setattr(llm, "plan_command", lambda *args, **kwargs: plan(invitations=list(people)))
        api.login(a["manager"])
        made = api.post(f"/api/locations/{a['location'].pk}/assistant-commands", {"text": text}).json()
        services.run_command(made["id"])
        return api.get(f"/api/assistant-commands/{made['id']}").json()

    return send


@pytest.fixture
def both(say):
    return say(person("Anna", "Kowalska", "[TEL1]"), person("Jan", "Nowak", "[TEL2]", manager=True))


@pytest.fixture
def only_jan(say):
    return say(person("Jan", "Nowak", "[TEL1]", manager=True), text="Jan Nowak 600 100 200 będzie kierownikiem")


def confirm(api, body, number=1):
    return api.post(f"/api/assistant-commands/{body['id']}/confirm/{number}")


def invited() -> dict[str, str]:
    return dict(Invitation.objects.values_list("phone_e164", "role"))


def test_every_sensitive_action_is_a_list_of_entries_outside_the_agreements():
    for action in actions.ACTIONS:
        assert not action.button or (len(action.plan) == 1 and not action.in_agreements)


def test_accepting_the_plan_leaves_the_sensitive_change_waiting(api, both):
    [jan] = both["to_confirm"]
    assert (jan["button"], jan["state"]) == ("Zaproś kierownika", "waiting")
    assert len(both["lines"]) == 1 and "Jan" not in both["lines"][0]
    assert both["notes"][0] == (
        "Ważne zmiany potwierdzasz osobno, ich własnym przyciskiem: „Zaproś kierownika”. "
        "„Zatwierdź zmiany” ich nie zapisze."
    )

    applied = api.post(f"/api/assistant-commands/{both['id']}/apply").json()

    assert invited() == {ANNA: "employee"}
    assert (applied["status"], applied["to_confirm"][0]["state"]) == ("applied", "waiting")
    confirmed = confirm(api, both).json()
    assert (confirmed["status"], confirmed["to_confirm"][0]["state"]) == ("applied", "done")
    assert invited() == {ANNA: "employee", JAN: "manager"}


def test_the_sensitive_change_may_go_first_and_the_rest_still_waits(api, both):
    body = confirm(api, both).json()

    assert (body["status"], body["can_apply"], body["to_confirm"][0]["state"]) == ("ready", True, "done")
    assert invited() == {JAN: "manager"}
    assert api.post(f"/api/assistant-commands/{both['id']}/apply").json()["status"] == "applied"
    assert set(invited()) == {ANNA, JAN}


def test_a_plan_with_nothing_else_is_accepted_by_its_only_button(api, only_jan):
    assert not only_jan["can_apply"] and only_jan["lines"] == [] and not only_jan["informational"]
    assert not any("Zatwierdź zmiany" in note for note in only_jan["notes"])
    assert api.post(f"/api/assistant-commands/{only_jan['id']}/apply").status_code == 409
    assert invited() == {}

    assert confirm(api, only_jan).json()["status"] == "applied"
    again = confirm(api, only_jan)

    assert again.status_code == 409 and again.json()["detail"] == "Ta zmiana jest już zapisana."
    assert confirm(api, only_jan, number=2).status_code == 404
    assert Invitation.objects.count() == 1


def test_a_rejected_or_old_plan_confirms_nothing(api, only_jan, say):
    rejected = api.post(f"/api/assistant-commands/{only_jan['id']}/dismiss").json()
    assert rejected["to_confirm"][0]["state"] == "closed" and confirm(api, only_jan).status_code == 409

    old = say(person("Jan", "Nowak", "[TEL1]", manager=True), text="Jan Nowak 600 100 200 będzie kierownikiem")
    AssistantCommand.objects.filter(pk=old["id"]).update(created_at=timezone.now() - timedelta(hours=25))

    assert api.get(f"/api/assistant-commands/{old['id']}").json()["to_confirm"][0]["state"] == "closed"
    assert confirm(api, old).status_code == 409 and invited() == {}


def test_the_rights_and_the_data_are_checked_when_the_button_is_pressed(api, a, only_jan, make_company):
    api.login(make_company("Inna")["manager"])
    assert confirm(api, only_jan).status_code == 404

    api.login(a["manager"])
    membership = Membership.objects.get(user=a["manager"])
    Membership.objects.filter(pk=membership.pk).update(role=Role.MANAGER)
    membership.locations.add(a["location"])
    refused = confirm(api, only_jan)
    assert refused.status_code == 409 and "kierownika zaprasza tylko właściciel firmy" in refused.json()["detail"]
    assert invited() == {}

    Membership.objects.filter(pk=membership.pk).update(role=Role.OWNER)
    create_invitation(a["location"], JAN, Role.EMPLOYEE, a["manager"], "Jan", "Nowak", [])
    assert confirm(api, only_jan).status_code == 409  # invited meanwhile, as an employee
    assert invited() == {JAN: "employee"}


def test_no_plan_takes_a_whole_list_of_managers(say):
    numbers = [f"6002000{n:02d}" for n in range(actions.MAX_SENSITIVE + 2)]
    people = [person(f"Osoba{n}", "", f"[TEL{n + 1}]", manager=True) for n in range(len(numbers))]

    body = say(*people, text=f"Kierownicy: {', '.join(numbers)}")

    assert [entry["number"] for entry in body["to_confirm"]] == list(range(1, actions.MAX_SENSITIVE + 1))
    assert any("naraz zapraszam najwyżej 10 kierowników" in note for note in body["notes"])


def test_the_model_knows_what_was_confirmed_and_gets_no_number(api, both, say, monkeypatch):
    confirm(api, both)
    seen = []

    def model(text, context, toolbox=None):
        seen.append(context)
        return plan(reply="Tak.")

    monkeypatch.setattr(llm, "plan_command", model)
    made = api.post(
        f"/api/locations/{Invitation.objects.get().location_id}/assistant-commands", {"text": "Już?"}
    ).json()
    services.run_command(made["id"])

    assert '"confirmed_one_by_one":' in seen[0] and '"confirmed": true' in seen[0]
    assert "600" not in seen[0]


@pytest.mark.django_db(transaction=True)
def test_the_button_pressed_twice_at_once_saves_one_change(a):
    # Made here, not through the API: a job queued outside a rolled-back transaction would stay for other tests.
    jan = {"location_id": str(a["location"].pk), "phone": JAN, "first_name": "Jan", "role": "manager"}
    command = AssistantCommand.objects.create(
        location=a["location"],
        created_by=a["manager"],
        text=TEXT,
        status=AssistantCommand.Status.READY,
        plan=actions.numbered({"manager_invites": [actions.sensitive_entry("Zaproszę Jana.", **jan)]}),
    )
    ctx = TenantContext(company=a["company"], membership=Membership.objects.get(user=a["manager"]))

    def press():
        services.confirm_command(ctx, AssistantCommand.objects.get(pk=command.pk), 1)

    assert sorted(map(str, at_once(press, press))) == ["409", "None"]
    assert Invitation.objects.count() == 1


def on_a_phone(user, shows: str | None = None) -> Client:
    """The app of that person: a version from before the buttons of important changes names nothing in the header."""
    session = Client()
    session.force_login(user)
    headers = {"X-Grafikomat-Client": "ios", "X-Grafikomat-Session": session.session.session_key}
    return Client(headers=headers | ({"X-Grafikomat-Shows": shows} if shows is not None else {}))


WHERE_TO = (
    "Ważne zmiany potwierdzasz osobnym przyciskiem, a ta wersja aplikacji go nie ma. Zaktualizuj aplikację albo "
    "otwórz tę rozmowę na stronie Grafikomatu: propozycja tam czeka."
)


def test_an_older_app_is_told_what_waits_and_where_to_confirm_it(a, only_jan):
    phone = on_a_phone(a["manager"])
    old = phone.get(f"/api/assistant-commands/{only_jan['id']}").json()

    # That version shows the answer, the lines and the notes, so the change and the way out stand in a note.
    assert old["notes"][0] == f"{only_jan['to_confirm'][0]['line']} {WHERE_TO}"
    assert "Jan Nowak" in old["notes"][0] and old["lines"] == [] and not old["can_apply"]
    assert not any("przyciskiem: „Zaproś kierownika”" in note for note in old["notes"])
    assert old["reply"] == only_jan["reply"]
    listed = phone.get(f"/api/locations/{a['location'].pk}/assistant-commands").json()
    assert listed[-1]["notes"] == old["notes"]


def test_a_plan_without_words_of_its_own_gets_them_as_the_answer():
    # With no answer, lines or notes that version would say "Nie mam jeszcze propozycji. Opisz dokładniej…".
    waiting = ["Zaproszę jako kierownika lokalu Rynek: Jan Nowak, 600 100 200."]
    button = services.CONFIRM_NOTE.format(buttons="„Zaproś kierownika”")

    assert assistant_api._without_buttons("", [button, "Inna uwaga."], waiting, False) == (
        f"{waiting[0]} {WHERE_TO}",
        ["Inna uwaga."],
    )
    assert assistant_api._without_buttons(None, [button], [], False) == (None, [])


def test_an_app_with_the_buttons_and_the_website_get_the_plan_as_it_is(api, a, only_jan):
    new = on_a_phone(a["manager"], "confirm").get(f"/api/assistant-commands/{only_jan['id']}").json()

    assert new == api.get(f"/api/assistant-commands/{only_jan['id']}").json() == only_jan
    assert only_jan["notes"][0].endswith("przyciskiem: „Zaproś kierownika”.")


def test_an_older_app_still_accepts_the_rest_of_the_plan(a, both):
    phone = on_a_phone(a["manager"])
    old = phone.get(f"/api/assistant-commands/{both['id']}").json()

    assert old["can_apply"] and len(old["lines"]) == 1
    assert old["notes"][0] == f"{both['to_confirm'][0]['line']} {WHERE_TO} „Zatwierdź zmiany” ich nie zapisze."
    applied = phone.post(f"/api/assistant-commands/{both['id']}/apply").json()
    assert invited() == {ANNA: "employee"}
    # The manager's invitation still waits, on the website too; the app says so until it is confirmed or the plan ends.
    assert WHERE_TO in " ".join([applied["reply"] or "", *applied["notes"]])
    assert "Zatwierdź zmiany" not in " ".join(applied["notes"])


def test_an_older_app_says_nothing_about_buttons_once_nothing_waits(api, a, only_jan):
    confirm(api, only_jan)

    done = on_a_phone(a["manager"]).get(f"/api/assistant-commands/{only_jan['id']}").json()

    assert invited() == {JAN: "manager"}
    assert WHERE_TO not in " ".join([done["reply"] or "", *done["notes"]])
