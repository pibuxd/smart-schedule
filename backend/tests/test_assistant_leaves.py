"""Leave in the manager's chat: the app finds the requests and writes their days, and the model never gets them
(docs/plan.md 101)."""

import json
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import User
from apps.assistant import context, leaves, llm, services
from apps.assistant.models import AssistantCommand
from apps.leave.models import LeaveRequest
from apps.notifications.models import Notification
from apps.notifications.services import _stretches_words
from apps.tenancy.models import Location, Membership, Role
from tests.conftest import next_phone
from tests.test_assistant import plan, rule_change, run
from tests.test_assistant import with_key as with_key
from tests.test_generation import add_employee

pytestmark = pytest.mark.django_db
Status = LeaveRequest.Status


@pytest.fixture
def bakery(make_company, subscribe):
    """Ewa and Jan work in the first location; `days(n)` are days ahead, one week after another."""
    data = make_company("Piekarnia")
    subscribe(data["company"])
    data["worker"].first_name, data["worker"].last_name = "Ewa", "Kowalska"
    data["worker"].save()
    data["ewa"] = data["employee"]
    data["jan"] = add_employee(data["company"], data["location"], [data["position"]], "Jan")
    first = timezone.localdate() + timedelta(days=40)
    data["days"] = lambda week=0: [first + timedelta(days=7 * week + i) for i in range(3)]
    return data


def leave(person, days, status=Status.PENDING) -> LeaveRequest:
    row = LeaveRequest(employee=person, status=status)
    row.set_dates(days)
    row.save()
    return row


def words(row: LeaveRequest) -> str:
    return _stretches_words(row.days)


def decision(person, what="approve", **more) -> llm.LeaveDecision:
    return llm.LeaveDecision(
        **{"person": person, "decision": what, "date_from": "", "date_to": "", "number": 0, "every": False, **more}
    )


def asked(person="", waiting_only=False, date_from="", date_to="") -> llm.LeavesAsked:
    return llm.LeavesAsked(person=person, date_from=date_from, date_to=date_to, waiting_only=waiting_only)


def decide(api, data, monkeypatch, *decisions, text="Zatwierdź urlop Ewy.", user=None, **more):
    api.login(user or data["manager"])
    answer = plan(**{"reply": "", "leave_decisions": list(decisions), **more})
    return run(api, data, monkeypatch, answer, text=text)


def ask(api, data, monkeypatch, *questions, text="Kto ma urlop?", user=None, reply=""):
    api.login(user or data["manager"])
    return run(api, data, monkeypatch, plan(reply=reply, leaves_asked=list(questions)), text=text)


def accept(api, body):
    return api.post(f"/api/assistant-commands/{body['id']}/apply")


def saved(body) -> dict:
    return AssistantCommand.objects.get(pk=body["id"]).plan


def sent_to_the_model(api, data, monkeypatch, text="A co z grafikiem?") -> str:
    """Everything the next message gives the model."""
    seen = []
    monkeypatch.setattr(llm, "plan_command", lambda text, context, toolbox=None: seen.append(context) or plan())
    made = api.post(f"/api/locations/{data['location'].pk}/assistant-commands", {"text": text}).json()
    services.run_command(made["id"])
    return seen[0]


def manager_of(data, *locations) -> User:
    user = User.objects.create_user(next_phone(), first_name="Kierownik")
    Membership.objects.create(company=data["company"], user=user, role=Role.MANAGER).locations.add(*locations)
    return user


class TestTheDecision:
    def test_the_app_finds_the_request_and_the_manager_accepts(self, api, bakery, with_key, monkeypatch):
        row = leave(bakery["ewa"], bakery["days"]())

        body = decide(api, bakery, monkeypatch, decision("Ewa"))

        assert body["lines"] == [f"Zatwierdzę urlop: Ewa Kowalska, {words(row)}."]
        assert body["notes"] == [leaves.SAVED_NOTE] and body["can_apply"] and body["outside_agreements"]
        row.refresh_from_db()
        assert row.status == Status.PENDING and not Notification.objects.exists()  # tried out, nothing kept

        applied = accept(api, body)

        assert applied.status_code == 200, applied.json()
        assert applied.json()["notes"] == [] and applied.json()["lines"] == body["lines"]
        row.refresh_from_db()
        assert row.status == Status.APPROVED and row.decided_by == bakery["manager"]
        [told] = Notification.objects.all()
        assert told.kind == "leave_approved" and told.user == bakery["worker"]

    def test_a_refusal_and_an_approval_taken_back_say_that_they_are_final(self, api, bakery, with_key, monkeypatch):
        waits = leave(bakery["ewa"], bakery["days"]())
        agreed = leave(bakery["jan"], bakery["days"](1), Status.APPROVED)

        body = decide(api, bakery, monkeypatch, decision("Ewa", "reject"), decision("Jan", "withdraw"))

        assert body["lines"] == [
            f"Odrzucę wniosek o urlop: Ewa Kowalska, {words(waits)}. W kalendarzu te dni zostaną „nie mogę”.",
            f"Cofnę zgodę na urlop: Jan Nowak, {words(agreed)}. W kalendarzu te dni zostaną „nie mogę”.",
        ]
        assert body["notes"] == [leaves.SAVED_NOTE, leaves.FINAL_NOTE]
        assert accept(api, body).status_code == 200
        waits.refresh_from_db()
        agreed.refresh_from_db()
        assert waits.status == agreed.status == Status.REJECTED
        assert {n.kind for n in Notification.objects.all()} == {"leave_rejected"}

    def test_days_the_manager_names_pick_the_request(self, api, bakery, with_key, monkeypatch):
        leave(bakery["ewa"], bakery["days"]())
        later = leave(bakery["ewa"], bakery["days"](2))
        day = later.dates[0].isoformat()

        body = decide(api, bakery, monkeypatch, decision("Ewa", date_from=day, date_to=day))

        assert body["lines"] == [f"Zatwierdzę urlop: Ewa Kowalska, {words(later)}."]
        other = (later.dates[-1] + timedelta(days=30)).isoformat()
        body = decide(api, bakery, monkeypatch, decision("Ewa", date_from=other, date_to=other))
        assert not body["can_apply"] and body["lines"] == []
        assert body["notes"] == [leaves.NOT_THOSE_DAYS.format(name="Ewa Kowalska")]

    def test_every_waiting_request_of_the_location(self, api, bakery, with_key, monkeypatch):
        first, second = leave(bakery["ewa"], bakery["days"]()), leave(bakery["jan"], bakery["days"](1))
        leave(bakery["jan"], bakery["days"](3), Status.APPROVED)

        body = decide(api, bakery, monkeypatch, decision("*"), text="Zatwierdź wszystkie wnioski o urlop.")

        assert body["lines"] == [
            f"Zatwierdzę urlop: Ewa Kowalska, {words(first)}.",
            f"Zatwierdzę urlop: Jan Nowak, {words(second)}.",
        ]
        assert accept(api, body).status_code == 200
        assert LeaveRequest.objects.filter(status=Status.APPROVED).count() == 3

    def test_nothing_waits(self, api, bakery, with_key, monkeypatch):
        agreed = leave(bakery["ewa"], bakery["days"](), Status.APPROVED)
        body = decide(api, bakery, monkeypatch, decision("*"))
        assert not body["can_apply"] and body["reply"] == services.BLOCKED_REPLY
        assert body["notes"] == [leaves.NOBODY_WAITS.format(location=bakery["location"].name)]
        body = decide(api, bakery, monkeypatch, decision("Ewa", "reject"))
        assert body["notes"] == [
            leaves.NO_REQUEST.format(name="Ewa Kowalska")
            + leaves.APPROVED_ALREADY.format(days=words(agreed))
            + leaves.TO_WITHDRAW.format(name="Ewa Kowalska")
        ]
        body = decide(api, bakery, monkeypatch, decision("Jan", "withdraw"))
        assert body["notes"] == [leaves.NOT_APPROVED.format(name="Jan Nowak")]

    def test_a_person_the_location_does_not_have(self, api, bakery, with_key, monkeypatch):
        body = decide(api, bakery, monkeypatch, decision("Zenon"))
        assert not body["can_apply"] and body["notes"] == ["Nie znalazłem w tym lokalu osoby „Zenon”."]

    def test_the_decision_belongs_to_the_main_location(self, api, bakery, with_key, monkeypatch):
        other = Location.objects.create(company=bakery["company"], name="Drugi")
        bakery["jan"].home_location = other
        bakery["jan"].save()
        bakery["jan"].extra_locations.add(bakery["location"])
        leave(bakery["jan"], bakery["days"]())

        body = decide(api, bakery, monkeypatch, decision("Jan"))  # the owner manages both

        assert not body["can_apply"] and body["notes"] == [
            leaves.ELSEWHERE.format(name="Jan Nowak", home="Drugi") + leaves.IN_THAT_CHAT.format(home="Drugi")
        ]
        only_here = manager_of(bakery, bakery["location"])
        body = decide(api, bakery, monkeypatch, decision("Jan"), user=only_here)
        assert body["notes"] == [leaves.ELSEWHERE.format(name="Jan Nowak", home="Drugi")]
        body = decide(api, bakery, monkeypatch, decision("*"), user=only_here)
        assert body["notes"] == [leaves.NOBODY_WAITS.format(location=bakery["location"].name)]

    def test_a_leave_changed_since_the_plan_saves_nothing(self, api, bakery, with_key, monkeypatch):
        ewa, jan = leave(bakery["ewa"], bakery["days"]()), leave(bakery["jan"], bakery["days"](1))
        body = decide(api, bakery, monkeypatch, decision("*"))
        jan.status = Status.CANCELLED
        jan.save()

        refused = accept(api, body)

        assert refused.status_code == 409
        assert refused.json()["detail"] == f"{leaves.CHANGED.format(name='Jan Nowak')} {services.NOTHING_SAVED}"
        ewa.refresh_from_db()
        assert ewa.status == Status.PENDING and not Notification.objects.exists()

    def test_other_days_since_the_plan_save_nothing(self, api, bakery, with_key, monkeypatch):
        row = leave(bakery["ewa"], bakery["days"]())
        body = decide(api, bakery, monkeypatch, decision("Ewa"))
        row.set_dates(row.dates[:2])
        row.save()
        assert accept(api, body).status_code == 409
        row.refresh_from_db()
        assert row.status == Status.PENDING

    def test_a_manager_who_no_longer_manages_the_location(self, api, bakery, with_key, monkeypatch):
        row = leave(bakery["ewa"], bakery["days"]())
        second = Location.objects.create(company=bakery["company"], name="Drugi")
        user = manager_of(bakery, bakery["location"], second)
        body = decide(api, bakery, monkeypatch, decision("Ewa"), user=user)
        assert body["can_apply"]
        Membership.objects.get(user=user).locations.remove(bakery["location"])
        assert accept(api, body).status_code in (403, 404)
        row.refresh_from_db()
        assert row.status == Status.PENDING

    def test_a_manager_s_own_leave_is_theirs(self, api, bakery, with_key, monkeypatch):
        own = add_employee(bakery["company"], bakery["location"], [bakery["position"]], "Ola")
        membership = own.membership
        membership.role = Role.MANAGER
        membership.save()
        membership.locations.add(bakery["location"])
        row = leave(own, bakery["days"](), Status.APPROVED)
        row.decided_by = membership.user
        row.save()
        body = decide(api, bakery, monkeypatch, decision("Ola", "withdraw"))
        assert not body["can_apply"] and body["lines"] == []
        [note] = body["notes"]
        assert note.startswith("Ola Nowak: To urlop kierownika")

    def test_the_same_leave_approved_and_refused(self, api, bakery, with_key, monkeypatch):
        leave(bakery["ewa"], bakery["days"]())
        body = decide(api, bakery, monkeypatch, decision("Ewa"), decision("Ewa", "reject"))
        assert not body["can_apply"] and body["notes"] == [leaves.CONTRADICTION]

    def test_with_the_rest_of_a_plan(self, api, bakery, with_key, monkeypatch):
        row = leave(bakery["ewa"], bakery["days"]())
        five = rule_change("max_consecutive_days", number=5)
        body = decide(api, bakery, monkeypatch, decision("Ewa"), rule_changes=[five], reply="Proponuję zmianę zasady.")
        assert len(body["lines"]) == 2 and body["lines"][0].startswith("Zasada „")
        assert body["lines"][1] == f"Zatwierdzę urlop: Ewa Kowalska, {words(row)}."
        assert body["notes"][0] == leaves.SAVED_NOTE and body["reply"] == "Proponuję zmianę zasady."
        assert saved(body)["lines"] == [body["lines"][0]]

    def test_the_model_s_own_question_about_a_leave_is_not_asked(self, api, bakery, with_key, monkeypatch):
        """It has no leave data to ask about; "Czy na pewno?" would only block the plan."""
        row = leave(bakery["ewa"], bakery["days"]())
        body = decide(api, bakery, monkeypatch, decision("Ewa"), question="Czy na pewno zatwierdzić ten urlop?")
        assert body["question"] is None and body["can_apply"]
        assert body["lines"] == [f"Zatwierdzę urlop: Ewa Kowalska, {words(row)}."]

    def test_a_plan_that_asks_about_something_else_promises_nothing_about_leave(self):
        """The decisions are not proposed yet, so "zapiszę po zatwierdzeniu" would have nothing to accept."""
        found = leaves.Leaves(entries=[{"line": "…"}], kept={"notes": [leaves.SAVED_NOTE]})
        assert found.for_plan(blocked=False, asks=False, proposed=False) is None
        assert found.for_plan(blocked=False, asks=False, proposed=True) == {"notes": [leaves.SAVED_NOTE]}


class TestWhichOne:
    def test_two_requests_bring_a_question_with_numbers(self, api, bakery, with_key, monkeypatch):
        first, second = leave(bakery["ewa"], bakery["days"]()), leave(bakery["ewa"], bakery["days"](2))

        body = decide(api, bakery, monkeypatch, decision("Ewa"))

        assert body["question"] == (
            f"{leaves.SEVERAL_WAIT.format(name='Ewa Kowalska')} {leaves.HOW_TO_PICK} "
            f"1) {words(first)}. 2) {words(second)}."
        )
        assert body["lines"] == [] and not body["can_apply"] and body["notes"] == []
        assert saved(body)["question"] == leaves.ASKED

        body = decide(api, bakery, monkeypatch, decision("Ewa", number=2), text="Ten drugi.")

        assert body["lines"] == [f"Zatwierdzę urlop: Ewa Kowalska, {words(second)}."] and body["question"] is None
        assert accept(api, body).status_code == 200
        first.refresh_from_db()
        second.refresh_from_db()
        assert (first.status, second.status) == (Status.PENDING, Status.APPROVED)

    def test_both(self, api, bakery, with_key, monkeypatch):
        first, second = leave(bakery["ewa"], bakery["days"]()), leave(bakery["ewa"], bakery["days"](2))
        decide(api, bakery, monkeypatch, decision("Ewa", "reject"))
        body = decide(api, bakery, monkeypatch, decision("Ewa", "reject", every=True), text="Oba.")
        assert len(body["lines"]) == 2 and body["notes"] == [leaves.SAVED_NOTE, leaves.FINAL_NOTE]
        assert words(first) in body["lines"][0] and words(second) in body["lines"][1]

    def test_a_number_the_question_did_not_have(self, api, bakery, with_key, monkeypatch):
        leave(bakery["ewa"], bakery["days"]())
        leave(bakery["ewa"], bakery["days"](2))
        decide(api, bakery, monkeypatch, decision("Ewa"))
        body = decide(api, bakery, monkeypatch, decision("Ewa", number=3), text="Trzeci.")
        assert not body["can_apply"] and body["notes"] == [leaves.NO_SUCH_NUMBER]

    def test_the_numbers_are_the_ones_of_the_question(self, api, bakery, with_key, monkeypatch):
        """A request that came between the question and the answer does not move the numbers."""
        leave(bakery["ewa"], bakery["days"](1))
        second = leave(bakery["ewa"], bakery["days"](2))
        decide(api, bakery, monkeypatch, decision("Ewa"))
        leave(bakery["ewa"], bakery["days"]())  # earlier than both
        body = decide(api, bakery, monkeypatch, decision("Ewa", number=2), text="Drugi.")
        assert body["lines"] == [f"Zatwierdzę urlop: Ewa Kowalska, {words(second)}."]


class TestTheQuestion:
    def test_the_app_lists_the_leaves_under_the_answer(self, api, bakery, with_key, monkeypatch):
        waits = leave(bakery["ewa"], bakery["days"]())
        agreed = leave(bakery["jan"], bakery["days"](1), Status.APPROVED)
        leave(bakery["jan"], bakery["days"](3), Status.REJECTED)

        body = ask(api, bakery, monkeypatch, asked())

        place = bakery["location"].name
        assert body["reply"].splitlines() == [
            leaves.LISTED.format(location=place, who="", span="od dzisiaj"),
            f"- Ewa Kowalska: {words(waits)} (czeka na decyzję)",
            f"- Jan Nowak: {words(agreed)} (zatwierdzony)",
            leaves.DECIDE_HERE,
        ]
        assert body["informational"] and body["lines"] == [] and not body["can_apply"] and body["notes"] == []
        assert saved(body)["reply"] is None

    def test_one_person_the_waiting_ones_and_a_range(self, api, bakery, with_key, monkeypatch):
        waits = leave(bakery["ewa"], bakery["days"]())
        leave(bakery["jan"], bakery["days"](1), Status.APPROVED)
        place = bakery["location"].name

        body = ask(api, bakery, monkeypatch, asked("Jan", waiting_only=True))
        assert body["reply"] == leaves.NOTHING_WAITS_FOR.format(name="Jan Nowak", span="od dzisiaj")

        body = ask(api, bakery, monkeypatch, asked(waiting_only=True))
        assert body["reply"].splitlines()[:2] == [
            leaves.LISTED_WAITING.format(location=place, who="", span="od dzisiaj"),
            f"- Ewa Kowalska: {words(waits)} (czeka na decyzję)",
        ]

        far = waits.dates[-1] + timedelta(days=200)
        span = f"{far:%d.%m.%Y}–{far:%d.%m.%Y}"
        body = ask(api, bakery, monkeypatch, asked(date_from=far.isoformat(), date_to=far.isoformat()))
        assert body["reply"] == leaves.NOBODY.format(location=place, span=span)

        gone = (timezone.localdate() - timedelta(days=3)).isoformat()
        assert ask(api, bakery, monkeypatch, asked(date_from=gone, date_to=gone))["reply"] == leaves.PAST

    def test_the_model_s_own_words_about_leave_are_dropped(self, api, bakery, with_key, monkeypatch):
        leave(bakery["ewa"], bakery["days"]())
        guess = "Ewa ma urlop od 1 do 5 lutego. W grafiku lutego nie ma braków."
        body = ask(api, bakery, monkeypatch, asked(), reply=guess)
        assert body["reply"].startswith("W grafiku lutego nie ma braków.\n\nZgłoszone urlopy")
        assert "od 1 do 5 lutego" not in body["reply"]

    def test_a_manager_of_another_location_of_the_person_sees_only_the_days(self, api, bakery, with_key, monkeypatch):
        other = Location.objects.create(company=bakery["company"], name="Drugi")
        bakery["jan"].home_location = other
        bakery["jan"].save()
        bakery["jan"].extra_locations.add(bakery["location"])
        row = leave(bakery["jan"], bakery["days"]())
        here = manager_of(bakery, bakery["location"])

        body = ask(api, bakery, monkeypatch, asked(), user=here)

        assert body["reply"].splitlines()[1:] == [f"- Jan Nowak: {words(row)} (decyduje kierownik lokalu Drugi)"]
        # Whether it waits is the other location's to know: the app says who decides instead of "nothing waits".
        body = ask(api, bakery, monkeypatch, asked(waiting_only=True), user=here)
        nothing = leaves.NOTHING_WAITS.format(location=bakery["location"].name, span="od dzisiaj")
        assert body["reply"] == f"{nothing} {leaves.OTHERS_ELSEWHERE}"
        body = ask(api, bakery, monkeypatch, asked("Jan", waiting_only=True), user=here)
        assert body["reply"] == leaves.ELSEWHERE.format(name="Jan Nowak", home="Drugi")


class TestNothingForTheModel:
    def test_neither_the_list_nor_the_plan_reaches_the_next_message(self, api, bakery, with_key, monkeypatch):
        row = leave(bakery["ewa"], bakery["days"]())
        ask(api, bakery, monkeypatch, asked())
        decide(api, bakery, monkeypatch, decision("Ewa"))

        context_sent = sent_to_the_model(api, bakery, monkeypatch)

        assert leaves.ANSWERED in context_sent and leaves.FOR_THE_MODEL in context_sent
        for secret in (words(row), "czeka na decyzję", "Zatwierdzę urlop", *row.days, f"{row.dates[0]:%d.%m}"):
            assert secret not in context_sent, secret

    def test_the_question_of_the_app_reaches_it_without_the_days(self, api, bakery, with_key, monkeypatch):
        first, second = leave(bakery["ewa"], bakery["days"]()), leave(bakery["ewa"], bakery["days"](2))
        decide(api, bakery, monkeypatch, decision("Ewa"))

        context_sent = sent_to_the_model(api, bakery, monkeypatch, "Drugi.")

        assert leaves.ASKED in context_sent
        assert words(first) not in context_sent and words(second) not in context_sent

    def test_a_refusal_with_leave_data_stays_with_the_manager(self, api, bakery, with_key, monkeypatch):
        agreed = leave(bakery["ewa"], bakery["days"](), Status.APPROVED)
        body = decide(api, bakery, monkeypatch, decision("Ewa"))
        assert words(agreed) in body["notes"][0] and saved(body)["notes"] == []
        assert words(agreed) not in sent_to_the_model(api, bakery, monkeypatch)
        history = json.loads(context.command_history(AssistantCommand.objects.latest("created_at")).split(":\n", 1)[1])
        assert history[0]["leave"] == leaves.ANSWERED and history[0]["notes"] == []

    def test_the_report_of_misses_has_no_leave(self, api, bakery, with_key, monkeypatch, capsys):
        row = leave(bakery["ewa"], bakery["days"]())
        decide(api, bakery, monkeypatch, decision("Ewa"))
        ask(api, bakery, monkeypatch, asked())
        call_command("assistant_misses", "--days", "1")
        out = capsys.readouterr().out
        assert words(row) not in out and "Zatwierdź urlop Ewy." not in out and "Kto ma urlop?" not in out
