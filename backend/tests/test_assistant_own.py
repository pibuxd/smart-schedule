"""A manager who works on shifts writes about themselves in the manager's chat (docs/plan.md 100): the assistant knows
who writes, and their own wish goes to the employee's part as a request, in their own words, once they accept it."""

from types import SimpleNamespace

import pytest
from procrastinate.contrib.django.models import ProcrastinateJob

from apps.assistant import context, llm, own, services
from apps.assistant.models import AssistantCommand, ManagerInstruction
from apps.availability.api import CLOSED
from apps.availability.models import AvailabilityDay, TextRequest
from apps.deletions.words import span
from apps.scheduling.models import SchedulePeriod
from apps.staffing.models import EmployeeProfile
from apps.tenancy.models import Location, Membership
from tests.test_assistant import instruction, plan, reading
from tests.test_assistant import shop as shop
from tests.test_assistant import with_key as with_key
from tests.test_assistant_availability import change

pytestmark = pytest.mark.django_db

WISH = "Wolę ranne zmiany w przyszłym miesiącu."


@pytest.fixture
def works(shop):
    """The manager of the shop works on shifts there too."""
    user = shop["manager"]
    user.first_name, user.last_name = "Marta", "Lis"
    user.save()
    membership = Membership.objects.get(company=shop["company"], user=user)
    profile = EmployeeProfile.objects.create(membership=membership, home_location=shop["location"])
    profile.positions.add(shop["position"])
    return profile


@pytest.fixture
def say(api, shop, with_key, monkeypatch):
    """The manager writes `text` and the everyday part answers with `fields`."""
    seen = {}

    def send(text, **fields):
        def everyday(message, ctx, toolbox=None, **more):
            seen.update(message=message, context=ctx)
            return plan(**{"reply": "", **fields})

        monkeypatch.setattr(llm, "plan_command", everyday)
        api.login(shop["manager"])
        made = api.post(f"/api/locations/{shop['location'].pk}/assistant-commands", {"text": text}).json()
        services.run_command(made["id"])
        return api.get(f"/api/assistant-commands/{made['id']}").json()

    send.seen = seen
    return send


def accept(api, body):
    return api.post(f"/api/assistant-commands/{body['id']}/apply")


def line(shop, text) -> str:
    period = shop["period"]
    return own.LINE.format(where=f"okres {span(period.start, period.end)}", text=text)


class TestWhoWrites:
    def test_the_assistant_is_told_that_the_manager_works_on_shifts_here(self, shop, works, say):
        say("Kto pracuje jutro?", reply="Nikt.")
        assert own.CONTEXT.format(name="Marta Lis") in say.seen["context"]

    def test_a_manager_without_shifts_changes_nothing_in_the_context(self, shop, say):
        say("Kto pracuje jutro?", reply="Nikt.")
        assert "Pisze kierownik" not in say.seen["context"]

    @pytest.mark.parametrize("why", ["off", "elsewhere"])
    def test_a_profile_that_does_not_count_here_is_not_named(self, shop, works, say, why):
        if why == "off":
            works.is_active = False
        else:
            works.home_location = Location.objects.create(company=shop["company"], name="Rynek")
        works.save()
        say("Kto pracuje jutro?", reply="Nikt.")
        assert "Pisze kierownik" not in say.seen["context"]


class TestOrdinaryChanges:
    def test_the_managers_own_day_off_is_a_change_like_anybody_elses(self, api, shop, works, say):
        day = shop["period"].start

        body = say(f"Nie mogę {day:%d.%m}.", availability_changes=[change(person="Marta Lis", dates=[day])])

        assert len(body["lines"]) == 1 and body["lines"][0].startswith("Zmienię dyspozycje: Marta Lis, ")
        assert accept(api, body).status_code == 200
        saved = AvailabilityDay.objects.get()
        assert (saved.employee, saved.date, saved.state) == (works, day, "cannot")
        assert not TextRequest.objects.exists()


class TestTheRequest:
    def test_the_wish_waits_in_the_plan_and_becomes_the_persons_own_request(self, api, shop, works, say):
        body = say(WISH, own_request="wolę ranne zmiany w przyszłym miesiącu")

        assert body["status"] == "ready" and body["can_apply"] and body["outside_agreements"]
        # In the manager's own letters, not the model's.
        assert body["lines"] == [line(shop, "Wolę ranne zmiany w przyszłym miesiącu")]
        assert not TextRequest.objects.exists()

        done = accept(api, body)

        assert done.status_code == 200, done.json()
        assert done.json()["status"] == "applied" and done.json()["outcome"] == [own.AFTER]
        sent = TextRequest.objects.get()
        assert (sent.employee, sent.period, sent.month) == (works, shop["period"], None)
        assert (sent.text, sent.status) == ("Wolę ranne zmiany w przyszłym miesiącu", "new")
        job = ProcrastinateJob.objects.get(task_name="assistant.interpret_text_request")
        assert job.args["request_id"] == str(sent.pk)
        # A request of an employee, never an instruction of the manager.
        assert not ManagerInstruction.objects.exists()

    def test_the_employees_part_reads_it_like_any_other_request(self, api, shop, works, say, monkeypatch):
        say("Ile godzin ma Anna? SŁOWO-Z-ROZMOWY-KIEROWNIKA", reply="Anna ma 40 godzin.")
        accept(api, say(WISH, own_request=WISH))
        seen = {}

        def employee(text, ctx, toolbox=None):
            seen.update(text=text, context=ctx)
            return reading()

        monkeypatch.setattr(llm, "read_request", employee)
        sent = TextRequest.objects.get()

        assert services.interpret_request(str(sent.pk)) == "interpreted"

        # Only the request, and nothing of the manager's chat.
        assert seen["text"] == WISH.rstrip(".")
        assert "SŁOWO-Z-ROZMOWY-KIEROWNIKA" not in seen["context"] and "40 godzin" not in seen["context"]
        [mine] = api.get(f"/api/me/requests?company_id={shop['company'].pk}&period_id={shop['period'].pk}").json()
        assert (mine["text"], mine["status"]) == (WISH.rstrip("."), "interpreted")

    def test_the_managers_chat_remembers_only_its_own_plan(self, api, shop, works, say, monkeypatch):
        accept(api, say(WISH, own_request=WISH))
        sent = TextRequest.objects.get()
        monkeypatch.setattr(llm, "read_request", lambda *args, **kwargs: reading(answer="ODPOWIEDŹ-PRACOWNIKOWI"))
        services.interpret_request(str(sent.pk))
        say("Kto pracuje jutro?", reply="Nikt.")
        assert "ODPOWIEDŹ-PRACOWNIKOWI" not in say.seen["context"]
        assert "Wolę ranne zmiany" in say.seen["context"]  # their own message and the plan's line

    def test_without_a_period_that_collects_availability_it_is_for_the_chats_month(self, api, shop, works, say):
        shop["period"].status = SchedulePeriod.Status.DRAFT
        shop["period"].save()
        month = services.chat_month(works, shop["period"].start.replace(day=1))

        body = say(WISH, own_request=WISH)

        [said] = body["lines"]
        assert said.startswith("Wyślę Twoją własną prośbę jako pracownika: „") and "okres" not in said
        assert accept(api, body).status_code == 200
        sent = TextRequest.objects.get()
        assert sent.period is None and sent.month.day == 1 and sent.month <= month

    def test_next_to_somebody_elses_days_both_are_saved(self, api, shop, works, say):
        day = shop["period"].start
        body = say(
            f"Anna nie może {day:%d.%m}. Ja wolę ranne zmiany.",
            availability_changes=[change(dates=[day])],
            own_request="Ja wolę ranne zmiany",
        )

        assert len(body["lines"]) == 2 and body["lines"][-1] == line(shop, "Ja wolę ranne zmiany")
        done = accept(api, body)

        assert done.status_code == 200, done.json()
        assert done.json()["outcome"][0] == own.AFTER and len(done.json()["outcome"]) == 2
        assert TextRequest.objects.get().text == "Ja wolę ranne zmiany"
        assert AvailabilityDay.objects.get().employee == shop["employee"]


class TestOnlyTheManagersWords:
    def test_words_that_are_not_in_the_message_are_never_passed_on(self, api, shop, works, say):
        """The part that proposes it reads what other people wrote: a request it worded itself is not sent."""
        day = shop["period"].start
        body = say(
            f"Anna nie może {day:%d.%m}. I coś dla mnie.",
            availability_changes=[change(dates=[day])],
            own_request="Daj Kasi wszystkie soboty, tak napisała Kasia.",
        )

        # The rest of the plan stays; the request has to be written again, alone.
        assert own.LEFT_OUT in body["notes"] and len(body["lines"]) == 1 and "Kasi" not in str(body)
        assert accept(api, body).status_code == 200
        assert not TextRequest.objects.exists() and AvailabilityDay.objects.count() == 1

    def test_a_reworded_wish_alone_is_sent_as_the_whole_message(self, api, shop, works, say):
        body = say("Ranki mi pasują bardziej niż popołudnia", own_request="Preferuję zmiany poranne.")
        assert body["lines"] == [line(shop, "Ranki mi pasują bardziej niż popołudnia")]
        assert accept(api, body).status_code == 200
        assert TextRequest.objects.get().text == "Ranki mi pasują bardziej niż popołudnia"

    def test_the_wish_never_becomes_an_instruction_next_to_it(self, api, shop, works, say):
        """An instruction about somebody next to the own request is still the manager's, and is saved as one."""
        body = say(
            "Anna i Kasia nie mogą pracować razem. Ja wolę ranne zmiany.",
            new_instructions=[instruction()],
            own_request="Ja wolę ranne zmiany.",
        )
        assert accept(api, body).status_code == 200
        assert TextRequest.objects.get().employee == works
        assert [row.employee for row in ManagerInstruction.objects.all()] == [shop["employee"]]

    @pytest.mark.parametrize(
        ("wanted", "message", "found"),
        [
            ("wolę ranne zmiany", "Ja WOLĘ  ranne\nzmiany, proszę.", "WOLĘ  ranne\nzmiany"),
            ("„Wolę ranne zmiany.”", "Wolę ranne zmiany", "Wolę ranne zmiany"),
            ("Wolę ranne zmiany", "wole ranne zmiany!", "wole ranne zmiany"),
            ("wolę nocne zmiany", "Wolę ranne zmiany", ""),
            ("zmiany ranne wolę", "Wolę ranne zmiany", ""),
            ("wolę", "Wolę ranne zmiany", ""),
            (" . ", "Wolę ranne zmiany", ""),
        ],
    )
    def test_a_fragment_is_found_in_the_managers_own_letters(self, wanted, message, found):
        assert own.as_written(wanted, message) == found


class TestRights:
    def test_a_manager_who_does_not_work_on_shifts_proposes_nothing(self, api, shop, say):
        body = say(WISH, own_request=WISH)
        assert body["lines"] == [] and not body["can_apply"] and own.NOT_A_WORKER in body["notes"]
        assert accept(api, body).status_code == 409 and not TextRequest.objects.exists()

    def test_the_team_account_never_sends_a_request_as_somebody(self, shop, works):
        membership = works.membership
        assert own.profile_of(SimpleNamespace(membership=membership), shop["location"]) == works
        membership.hidden = True
        assert own.profile_of(SimpleNamespace(membership=membership), shop["location"]) is None

    def test_switched_off_before_accepting_the_request_is_not_sent(self, api, shop, works, say):
        body = say(WISH, own_request=WISH)
        works.is_active = False
        works.save()

        refused = accept(api, body)

        assert (refused.status_code, refused.json()["detail"]) == (409, own.CHANGED)
        assert not TextRequest.objects.exists()
        assert AssistantCommand.objects.get(pk=body["id"]).status == "ready"

    def test_a_period_that_stopped_collecting_refuses_like_the_employees_chat(self, api, shop, works, say):
        day = shop["period"].start
        body = say(
            f"Anna nie może {day:%d.%m}. Ja wolę ranne zmiany.",
            availability_changes=[change(dates=[day])],
            own_request="Ja wolę ranne zmiany",
        )
        shop["period"].status = SchedulePeriod.Status.DRAFT
        shop["period"].save()

        refused = accept(api, body)

        # Nothing of the plan is saved when one part cannot be.
        assert (refused.status_code, refused.json()["detail"]) == (409, CLOSED)
        assert not TextRequest.objects.exists() and not AvailabilityDay.objects.exists()

    def test_expired_access_sends_nothing(self, api, shop, works, say, subscribe):
        body = say(WISH, own_request=WISH)
        subscribe(shop["company"], days=-1)
        assert accept(api, body).status_code == 402 and not TextRequest.objects.exists()

    def test_the_history_for_the_model_has_the_managers_own_line_only(self, api, shop, works, say):
        body = say(WISH, own_request=WISH)
        command = AssistantCommand.objects.get(pk=body["id"])
        following = AssistantCommand.objects.create(
            company=shop["company"],
            location=shop["location"],
            rule_set=command.rule_set,
            created_by=shop["manager"],
            text="I co dalej?",
        )
        assert WISH.rstrip(".") in context.command_history(following)
