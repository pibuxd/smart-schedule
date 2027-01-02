# ruff: noqa: F811  (the `bakery` fixture is imported from test_worktime)
"""Deleting and restoring from the chat (docs/plan.md 102): only what the manager's own message names, each with a
button of its own, through the functions of the screens, and back through "Usunięte"."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.assistant import llm, removals, services, tools
from apps.assistant.models import AssistantCommand
from apps.core.months import period_name
from apps.deletions import services as deleted
from apps.deletions.models import Deletion
from apps.deletions.words import span
from apps.pay.models import PositionRate
from apps.rules.models import RuleSetting
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion
from apps.staffing import removal
from apps.staffing.models import EmployeeProfile, Position, ShiftType
from apps.tenancy.models import Membership, Role
from tests.conftest import next_phone
from tests.test_assistant import plan
from tests.test_assistant import with_key as with_key
from tests.test_worktime import bakery  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


def gone(what="position", name="", month="") -> llm.Removal:
    return llm.Removal(what=what, name=name, month=month)


def back(what="last", name="", month="") -> llm.Restore:
    return llm.Restore(what=what, name=name, month=month)


@pytest.fixture
def say(api, bakery, with_key, monkeypatch):
    """The manager writes `text`; the everyday part passes it on and the part that prepares deletions answers."""
    seen = {}

    def send(text, *rows, user=None, reply="Proponuję to usunąć.", screen=None, question=None):
        monkeypatch.setattr(llm, "plan_command", lambda *args, **kwargs: plan(reply="", people_request=text))

        def people(message, context):
            seen.update(message=message, context=context)
            return llm.PeoplePlan(
                reply=reply,
                question=question,
                removals=[row for row in rows if isinstance(row, llm.Removal)],
                restores=[row for row in rows if isinstance(row, llm.Restore)],
            )

        monkeypatch.setattr(llm, "plan_people", people)
        api.login(user or bakery["manager"])
        sent = {"text": text, **({"screen_period_id": str(screen.pk)} if screen else {})}
        made = api.post(f"/api/locations/{bakery['location'].pk}/assistant-commands", sent).json()
        services.run_command(made["id"])
        return api.get(f"/api/assistant-commands/{made['id']}").json()

    send.seen = seen
    return send


def confirm(api, body, number=1):
    return api.post(f"/api/assistant-commands/{body['id']}/confirm/{number}")


def now(api, body):
    return api.get(f"/api/assistant-commands/{body['id']}").json()


def blocked(body) -> bool:
    """The plan proposes nothing: its notes say why."""
    return AssistantCommand.objects.get(pk=body["id"]).plan["blocked"] and not body["to_confirm"]


def cashier(b, *people) -> Position:
    position = Position.objects.create(location=b["location"], name="Kasjer")
    for person in people:
        person.positions.add(position)
    return position


def month_of(day) -> str:
    return f"{day:%Y-%m}"


def manager_of(b, location, first="Adam") -> Membership:
    user = b["manager"].__class__.objects.create_user(next_phone(), first_name=first, last_name="Kierownik")
    membership = Membership.objects.create(company=b["company"], user=user, role=Role.MANAGER)
    membership.locations.add(location)
    return membership


class TestDeleting:
    def test_a_position_waits_for_its_own_button_and_comes_back(self, api, bakery, say):
        b = bakery
        position = cashier(b, b["ewa"])

        body = say("Usuń stanowisko Kasjer", gone(name="Kasjer"))

        assert body["status"] == "ready" and not body["can_apply"] and body["lines"] == []
        [entry] = body["to_confirm"]
        assert entry["line"] == "Usunę stanowisko „Kasjer” razem z jego obsadą zmian. Ma je 1 osoba: straci je."
        assert (entry["button"], entry["state"]) == (removals.DELETE_BUTTON, "waiting")
        assert removals.CAN_UNDO in body["notes"]
        assert Position.objects.filter(pk=position.pk).exists() and not Deletion.objects.exists()

        assert confirm(api, body).status_code == 200

        assert not Position.objects.filter(pk=position.pk).exists()
        row = Deletion.objects.get()
        assert (row.kind, row.via, row.deleted_by) == ("position", "assistant", b["manager"])
        done = now(api, body)
        assert done["status"] == "applied" and done["to_confirm"][0]["state"] == "done"
        assert done["to_confirm"][0]["saved"] == removals.DELETED

        undo = say("Cofnij to", back())
        [entry] = undo["to_confirm"]
        assert entry["line"].startswith("Przywrócę z „Usunięte”: Stanowisko „Kasjer”. Usunięto ")
        assert entry["button"] == removals.RESTORE_BUTTON and removals.RESTORE_NOTE in undo["notes"]
        assert not Position.objects.filter(name="Kasjer").exists()

        assert confirm(api, undo).status_code == 200

        restored = Position.objects.get(name="Kasjer")
        assert restored.pk == position.pk and list(restored.employees.all()) == [b["ewa"]]
        row.refresh_from_db()
        assert row.restored_by == b["manager"] and now(api, undo)["to_confirm"][0]["saved"] == removals.RESTORED

    def test_a_message_that_does_not_speak_of_deleting_deletes_nothing(self, api, bakery, say):
        cashier(bakery)
        body = say("Ilu mamy kasjerów? Kasjer to ważne stanowisko.", gone(name="Kasjer"), reply="")
        assert body["to_confirm"] == [] and not blocked(body) and body["question"] is None
        body = say("Usuń stanowisko Kasjer", back("position", "Kasjer"))  # nothing about bringing back either
        assert body["to_confirm"] == []

    def test_the_thing_must_stand_in_the_managers_own_message(self, api, bakery, say):
        b = bakery
        cashier(b)
        asked = say("Usuń to stanowisko", gone(name="Kasjer"))
        assert asked["to_confirm"] == []
        assert asked["question"] == removals.WHICH_POSITION.format(names="Kasjer, Sprzedawca")

        answered = say("Kasjer", gone(name="Kasjer"))  # an answer to the app's question needs no "usuń"
        assert [entry["line"] for entry in answered["to_confirm"]] == [
            "Usunę stanowisko „Kasjer” razem z jego obsadą zmian."
        ]
        # A name from an earlier message is not enough for a new deletion.
        later = say("Usuń jeszcze jedno stanowisko", gone(name="Sprzedawca"))
        assert later["to_confirm"] == [] and later["question"].startswith("Które stanowisko usunąć?")

    def test_an_answer_to_the_models_own_question_deletes_too(self, api, bakery, say):
        """Try-out of 1.01.2027, 2 times of 3: the model asked in its own words, and the answer "Kasjer" gave "Nie ma
        żadnych zmian do zatwierdzenia"."""
        cashier(bakery)
        own = "Które stanowisko usunąć? Na liście są Kasjer i Sprzedawca."
        asked = say("Usuń to nowe stanowisko", reply="", question=own)
        assert (asked["question"], asked["to_confirm"]) == (own, [])

        answered = say("Kasjer", gone(name="Kasjer"))

        assert [entry["line"] for entry in answered["to_confirm"]] == [
            "Usunę stanowisko „Kasjer” razem z jego obsadą zmian."
        ]
        assert answered["to_confirm"][0]["button"] == removals.DELETE_BUTTON

    def test_an_answer_to_another_question_deletes_nothing(self, api, bakery, say):
        cashier(bakery)
        # The message before the question did not speak of deleting.
        say("Ile osób ma stanowisko Kasjer?", reply="", question="O który lokal pytasz?")
        assert say("Kasjer", gone(name="Kasjer"))["to_confirm"] == []
        # It did, but the thing is named only in a message from before it: the app asks.
        say("Kasjer i Sprzedawca to u nas stanowiska", reply="Tak.")
        say("Usuń to nowe stanowisko", reply="", question="Które stanowisko usunąć?")
        again = say("to pierwsze", gone(name="Kasjer"))
        assert again["to_confirm"] == [] and again["question"].startswith("Które stanowisko usunąć?")

    def test_a_position_that_is_not_there_and_one_in_a_rule(self, api, bakery, say):
        b = bakery
        body = say("Usuń stanowisko Barman", gone(name="Barman"))
        assert blocked(body) and removals.NO_POSITION.format(name="Barman") in body["notes"]

        position = cashier(b)
        RuleSetting.objects.create(
            location=b["location"],
            rule_code="experience_mix",
            enabled=True,
            position=1,
            params={"position": str(position.pk)},
        )
        body = say("Usuń stanowisko Kasjer", gone(name="Kasjer"))
        assert blocked(body)
        assert "Najpierw zmień lub wyłącz zasadę lokalu, która używa tego stanowiska." in body["notes"]

    def test_a_kind_of_shift(self, api, bakery, say):
        b = bakery
        night = ShiftType.objects.create(location=b["location"], name="Nocna", start_time="22:00", end_time="06:00")
        body = say("Usuń zmianę nocną", gone("shift_type", "Nocna"))
        assert "Rodzaje zmian: Nocna, Ranna." in say.seen["context"]
        [entry] = body["to_confirm"]
        assert entry["line"].startswith("Usunę rodzaj zmiany „Nocna” (22:00–06:00) razem z jej obsadą.")
        assert confirm(api, body).status_code == 200
        assert not ShiftType.objects.filter(pk=night.pk).exists()
        assert Deletion.objects.get().kind == "shift_type"

        RuleSetting.objects.create(
            location=b["location"],
            rule_code="preferred_shift_type_for_position",
            enabled=True,
            position=2,
            params={"position": None, "shift_type": str(b["shift_type"].pk)},
        )
        body = say("Usuń zmianę ranną", gone("shift_type", "Ranna"))
        assert blocked(body) and removals.SHIFT_IN_A_RULE in body["notes"]

    def test_a_person_leaves_the_location_and_comes_back(self, api, bakery, say):
        b = bakery
        ahead = b["shift"](b["ewa"], b["today"] + timedelta(days=3))
        worked = b["shift"](b["ewa"], b["today"] - timedelta(days=3))

        body = say("Ewa Nowak już u nas nie pracuje, usuń ją z lokalu", gone("person", "Ewa Nowak"))

        [entry] = body["to_confirm"]
        assert entry["line"] == (
            f"Usunę z lokalu {b['location'].name}: Ewa Nowak. To jedyny lokal tej osoby, więc straci dostęp do firmy. "
            "Zmiany tej osoby, które się jeszcze nie zaczęły, zostaną bez obsady: 1. Dawne zmiany i godziny zostają."
        )
        assert EmployeeProfile.objects.get(pk=b["ewa"].pk).removed_at is None
        assert confirm(api, body).status_code == 200
        assert EmployeeProfile.objects.get(pk=b["ewa"].pk).removed_at is not None
        assert Assignment.objects.get(pk=ahead.pk).employee is None
        assert Assignment.objects.get(pk=worked.pk).employee == b["ewa"]
        assert (Deletion.objects.get().kind, Deletion.objects.get().via) == ("person", "assistant")

        undo = say("Przywróć Ewę Nowak", back("person", "Ewa Nowak"))
        [entry] = undo["to_confirm"]
        assert entry["line"].startswith("Przywrócę z „Usunięte”: Ewa Nowak: usunięcie z lokalu (1 zmiana w grafiku).")
        assert confirm(api, undo).status_code == 200
        assert EmployeeProfile.objects.get(pk=b["ewa"].pk).removed_at is None
        assert Assignment.objects.get(pk=ahead.pk).employee == b["ewa"]

    def test_a_person_who_is_not_named_or_not_known(self, api, bakery, say):
        body = say("Usuń tę osobę z lokalu", gone("person", "Ewa Nowak"))
        assert body["to_confirm"] == [] and body["question"] == removals.WHO
        body = say("Usuń Zenona Kota z lokalu", gone("person", "Zenon Kot"))
        assert blocked(body) and removals.NO_PERSON.format(name="Zenon Kot") in body["notes"]

    def test_a_manager_is_removed_only_by_the_owner(self, api, bakery, say):
        b = bakery
        teresa = manager_of(b, b["location"], "Teresa")
        EmployeeProfile.objects.create(membership=teresa, home_location=b["location"])
        adam = manager_of(b, b["location"])

        body = say("Usuń Teresę Kierownik z lokalu", gone("person", "Teresa Kierownik"), user=adam.user)
        assert blocked(body) and removal.ONLY_THE_OWNER in body["notes"]

        body = say("Usuń Teresę Kierownik z lokalu", gone("person", "Teresa Kierownik"))  # the owner
        assert len(body["to_confirm"]) == 1 and "straci dostęp" not in body["to_confirm"][0]["line"]

    def test_at_most_five_things_in_one_message(self, api, bakery, say):
        names = ["Kasjer", "Barista", "Kucharz", "Kelner", "Pomoc", "Piekarz"]
        for name in names:
            Position.objects.create(location=bakery["location"], name=name)
        text = "Usuń stanowiska: " + ", ".join(names)
        body = say(text, *(gone(name=name) for name in names))
        assert len(body["to_confirm"]) == removals.MAX_REMOVALS
        assert removals.TOO_MANY.format(limit=removals.MAX_REMOVALS) in body["notes"]

    def test_a_thing_changed_since_the_plan_is_not_deleted(self, api, bakery, say):
        position = cashier(bakery)
        body = say("Usuń stanowisko Kasjer", gone(name="Kasjer"))
        Position.objects.filter(pk=position.pk).update(name="Kasa")

        answer = confirm(api, body)

        assert answer.status_code == 409 and answer.json()["detail"] == f"{removals.GONE} {removals.AGAIN}"
        assert Position.objects.filter(pk=position.pk).exists() and not Deletion.objects.exists()
        assert now(api, body)["to_confirm"][0]["state"] == "waiting"


class TestRights:
    def test_what_was_deleted_in_another_location_is_not_offered_here(self, api, bakery, say):
        from apps.staffing import deleting

        b = bakery
        deleting.delete_position(Position.objects.create(location=b["rynek"], name="Kasjer"), b["rynek_manager"])
        adam = manager_of(b, b["location"])

        for user in (adam.user, b["manager"]):  # a manager of this location, and the owner in this location's chat
            body = say("Przywróć stanowisko Kasjer", back("position", "Kasjer"), user=user)
            assert blocked(body) and removals.NOTHING_DELETED in body["notes"]

    def test_a_manager_who_lost_the_location_deletes_and_restores_nothing(self, api, bakery, say):
        from apps.staffing import deleting

        b = bakery
        adam = manager_of(b, b["location"])
        position = cashier(b)
        waiting = deleting.delete_position(Position.objects.create(location=b["location"], name="Barista"), adam.user)
        delete = say("Usuń stanowisko Kasjer", gone(name="Kasjer"), user=adam.user)
        restore = say("Cofnij to", back(), user=adam.user)
        assert len(delete["to_confirm"]) == len(restore["to_confirm"]) == 1

        adam.locations.set([b["rynek"]])  # still a manager, of another location

        assert confirm(api, delete).status_code in (403, 404)
        assert confirm(api, restore).status_code in (403, 404)
        assert Position.objects.filter(pk=position.pk).exists()
        waiting.refresh_from_db()
        assert waiting.restored_at is None and Deletion.objects.count() == 1

    def test_without_access_nothing_is_deleted(self, api, bakery, say, subscribe):
        position = cashier(bakery)
        body = say("Usuń stanowisko Kasjer", gone(name="Kasjer"))
        subscribe(bakery["company"], days=-1)

        assert confirm(api, body).status_code == 402
        assert Position.objects.filter(pk=position.pk).exists() and not Deletion.objects.exists()

    def test_the_part_that_prepares_deletions_gets_names_and_nothing_of_the_list(self, api, bakery, say):
        from apps.staffing import deleting

        b = bakery
        deleting.delete_position(cashier(b), b["manager"])

        say("Cofnij to", back())

        context = say.seen["context"]
        assert "Rodzaje zmian: " in context and "Sprzedawca" in context
        assert "Kasjer" not in context and "Usunięte" not in context


class TestSchedules:
    def test_a_draft_never_takes_the_published_schedule(self, api, bakery, say):
        b, month = bakery, month_of(bakery["today"])
        days = span(b["period"].start, b["period"].end)

        for row in (gone("draft", month=month), gone("schedule", month=month)):  # whatever the model made of "szkic"
            body = say("Usuń szkic grafiku", row)
            assert blocked(body) and removals.NO_DRAFT.format(span=days) in body["notes"]

        draft = ScheduleVersion.objects.create(period=b["period"], number=2, status="draft")
        above = say("Usuń opublikowany grafik", gone("schedule", month=month))
        assert blocked(above) and removals.DRAFT_ABOVE.format(span=days) in above["notes"]

        body = say("Usuń szkic grafiku", gone("draft", month=month))
        [entry] = body["to_confirm"]
        assert entry["line"] == (
            f"Usunę szkic grafiku na {days} (wersja 2): 0 zmian. Opublikowany grafik zostaje bez zmian."
        )
        every = say("Usuń wszystkie grafiki", gone("draft", month=month))  # the other one has to wait, and it says so
        assert every["to_confirm"][0]["line"] == entry["line"] + removals.PUBLISHED_LATER
        # 1.01.2027: the model asked for both at once, or only for the published one, and nothing could be deleted.
        draft_row, schedule_row = gone("draft", month=month), gone("schedule", month=month)
        for rows in ((draft_row, schedule_row), (schedule_row, draft_row), (schedule_row,)):
            both = say("usun wszystkie grafiki na ten miesiąc", *rows)
            assert [e["line"] for e in both["to_confirm"]] == [every["to_confirm"][0]["line"]] and not blocked(both)
            assert not any("Najpierw usuń" in note for note in both["notes"])
        answer = confirm(api, body)
        assert answer.status_code == 200, answer.json()
        assert not ScheduleVersion.objects.filter(pk=draft.pk).exists()
        assert ScheduleVersion.objects.get(pk=b["version"].pk).status == "published"

    def test_the_published_schedule_says_what_people_lose(self, api, bakery, say):
        b = bakery
        b["shift"](b["ewa"], b["today"] + timedelta(days=2))
        b["shift"](b["ola"], b["today"] - timedelta(days=2))
        days = span(b["period"].start, b["period"].end)

        body = say("Wycofaj opublikowany grafik", gone("schedule"), screen=b["period"])

        [entry] = body["to_confirm"]
        assert entry["line"].startswith(f"Usunę opublikowany grafik na {days}: pracownikom zniknie 1 zmiana, w tym 1 ")
        assert "Zostaje 1 zmiana, która już się zaczęła: liczy się do godzin." in entry["line"]
        assert confirm(api, body).status_code == 200
        assert SchedulePeriod.objects.get(pk=b["period"].pk).status != "published"
        assert Deletion.objects.get().kind == "schedule"

        undo = say("Przywróć grafik", back("schedule"))
        assert undo["to_confirm"][0]["line"].startswith(
            f"Przywrócę z „Usunięte”: Opublikowany grafik na {period_name(b['period'].start, b['period'].end)}"
        )
        assert confirm(api, undo).status_code == 200
        assert SchedulePeriod.objects.get(pk=b["period"].pk).status == "published"

    def test_a_period_by_its_month(self, api, bakery, say):
        b = bakery
        start = (b["today"].replace(day=1) + timedelta(days=95)).replace(day=1)
        end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        period = SchedulePeriod.objects.create(location=b["location"], start=start, end=end, status="collecting")

        asked = say("Usuń ten okres, dodałem go przez pomyłkę", gone("period"))
        assert asked["to_confirm"] == [] and asked["question"] == removals.WHICH_MONTH

        body = say("Usuń okres", gone("period", month=month_of(start)))
        [entry] = body["to_confirm"]
        assert entry["line"].startswith(f"Usunę okres grafiku {span(start, end)}.")
        assert confirm(api, body).status_code == 200
        assert not SchedulePeriod.objects.filter(pk=period.pk).exists()

        undo = say("Jednak przywróć ten okres", back("period", month=month_of(start)))
        assert confirm(api, undo).status_code == 200
        assert SchedulePeriod.objects.filter(pk=period.pk).exists()

    def test_a_month_without_a_period_and_a_published_period(self, api, bakery, say):
        b = bakery
        far = (b["today"].replace(day=1) + timedelta(days=400)).replace(day=1)
        body = say("Usuń okres", gone("period", month=month_of(far)))
        assert blocked(body) and body["notes"][0].startswith("W tym lokalu nie ma okresu grafiku na ")

        body = say("Usuń okres", gone("period", month=month_of(b["today"])))
        assert blocked(body)


GENITIVE = ("stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września")
GENITIVE += ("października", "listopada", "grudnia")


class TestWeeklyPeriods:
    """A location that plans week by week has a few periods in a month, and the model names the month (1.01.2027)."""

    @pytest.fixture
    def weeks(self, bakery):
        first = (bakery["today"].replace(day=1) + timedelta(days=95)).replace(day=1)
        rows = []
        for day in (4, 11, 18):
            start = first.replace(day=day)
            row = SchedulePeriod.objects.create(
                location=bakery["location"], start=start, end=start + timedelta(days=6), status="draft"
            )
            ScheduleVersion.objects.create(period=row, number=1, status="draft")
            rows.append(row)
        return rows

    @pytest.mark.parametrize(
        ("words", "which"),
        [
            ("4–10 {month}", 0),
            ("od 11 do 17 {month}", 1),
            ("18.{number:02}–24.{number:02}", 2),
            ("tydzień, w którym jest 6 {month}", 0),
            ("dzień 19.{number:02}", 2),
        ],
    )
    def test_the_days_the_manager_wrote_settle_which(self, api, bakery, say, weeks, words, which):
        month = weeks[0].start
        said = words.format(month=GENITIVE[month.month - 1], number=month.month)
        body = say(f"Usuń szkic grafiku na {said}", gone("draft", month=month_of(month)))
        [entry] = body["to_confirm"]
        assert span(weeks[which].start, weeks[which].end) in entry["line"]
        assert confirm(api, body).status_code == 200
        assert [ScheduleVersion.objects.filter(period=row).exists() for row in weeks] == [n != which for n in range(3)]

        undo = say(f"Przywróć szkic grafiku na {said}", back("schedule", month=month_of(month)))
        assert confirm(api, undo).status_code == 200
        assert ScheduleVersion.objects.filter(period=weeks[which]).exists()

    def test_days_from_the_model_settle_it_too(self, api, bakery, say, weeks):
        days = f"{weeks[1].start}..{weeks[1].end}"
        body = say("Usuń szkic na tamten tydzień", gone("draft", month=days))
        assert span(weeks[1].start, weeks[1].end) in body["to_confirm"][0]["line"]
        body = say("Usuń okres", gone("period", month=str(weeks[2].start)))
        assert span(weeks[2].start, weeks[2].end) in body["to_confirm"][0]["line"]

    @pytest.mark.parametrize("answer", ["{day} {month}", "{day}"])
    def test_only_the_month_is_asked_about_and_a_day_answers(self, api, bakery, say, weeks, answer):
        month = month_of(weeks[0].start)
        asked = say("Usuń szkic grafiku", gone("draft", month=month))
        assert asked["to_confirm"] == [] and removals.is_ours(asked["question"])
        assert "są w tym lokalu 3 okresy: " in asked["question"]

        # The draft stays a draft whatever the model makes of an answer that is only a day.
        words = answer.format(day=12, month=GENITIVE[weeks[0].start.month - 1])
        body = say(words, gone("schedule", month=month))
        [entry] = body["to_confirm"]
        assert entry["line"].startswith(f"Usunę szkic grafiku na {span(weeks[1].start, weeks[1].end)}")

    def test_days_of_two_periods_are_asked_about(self, api, bakery, say, weeks):
        body = say("Usuń szkice z 6 i 12", gone("draft", month=f"{weeks[0].start}..{weeks[1].end}"))
        assert body["to_confirm"] == [] and "są w tym lokalu 2 okresy: " in body["question"]


def test_what_people_lose_is_counted_in_plain_polish(api, bakery, say):
    b = bakery
    for person, day in (("ewa", 2), ("ola", 3)):
        b["shift"](b[person], b["today"] + timedelta(days=day))
    body = say("Wycofaj opublikowany grafik", gone("schedule"), screen=b["period"])
    assert "pracownikom znikną 2 zmiany, w tym 2 z osobami." in body["to_confirm"][0]["line"]


class TestRestoring:
    def test_nothing_to_restore_and_nothing_of_mine(self, api, bakery, say):
        b = bakery
        body = say("Cofnij to usunięcie", back())
        assert blocked(body) and removals.NOTHING_DELETED in body["notes"]

        from apps.staffing import deleting

        deleting.delete_position(cashier(b), manager_of(b, b["location"]).user)
        body = say("Cofnij to usunięcie", back())
        assert blocked(body) and removals.NOTHING_OF_YOURS in body["notes"]
        body = say("Przywróć stanowisko Kasjer", back("position", "Kasjer"))  # by name: also what others deleted
        assert len(body["to_confirm"]) == 1

    def test_several_things_fit_and_one_that_is_not_there(self, api, bakery, say):
        from apps.staffing import deleting

        b = bakery
        for name in ("Kasjer", "Barista"):
            deleting.delete_position(Position.objects.create(location=b["location"], name=name), b["manager"])

        body = say("Przywróć stanowisko", back("position"))
        assert blocked(body)
        [note] = [note for note in body["notes"] if note.startswith("W „Usunięte” pasuje kilka rzeczy")]
        assert "Stanowisko „Kasjer”" in note and "Stanowisko „Barista”" in note

        body = say("Przywróć stanowisko Kucharz", back("position", "Kucharz"))
        assert blocked(body) and removals.NOT_THERE.format(what="Kucharz") in body["notes"]

        body = say("Przywróć stanowisko Barista", back("position", "Barista"))
        assert [entry["line"].split(".")[0] for entry in body["to_confirm"]] == [
            "Przywrócę z „Usunięte”: Stanowisko „Barista”"
        ]

    def test_an_answer_to_the_models_own_question_restores_too(self, api, bakery, say):
        from apps.staffing import deleting

        b = bakery
        for name in ("Kasjer", "Barista"):
            deleting.delete_position(Position.objects.create(location=b["location"], name=name), b["manager"])
        say("Przywróć tamto stanowisko", reply="", question="Które stanowisko przywrócić: Kasjer czy Barista?")

        body = say("Barista", back("position", "Barista"))

        assert [entry["line"].split(".")[0] for entry in body["to_confirm"]] == [
            "Przywrócę z „Usunięte”: Stanowisko „Barista”"
        ]
        # Without a question before it, a name alone brings nothing back.
        say("Ile mamy stanowisk?", reply="Dwa.")
        assert say("Kasjer", back("position", "Kasjer"))["to_confirm"] == []

    def test_what_is_already_back_and_what_is_in_the_way(self, api, bakery, say):
        from apps.staffing import deleting

        b = bakery
        row = deleting.delete_position(cashier(b), b["manager"])
        first, second = say("Przywróć stanowisko Kasjer", back("position", "Kasjer")), None
        second = say("Przywróć stanowisko Kasjer", back("position", "Kasjer"))
        assert confirm(api, first).status_code == 200

        again = confirm(api, second)
        assert again.status_code == 409 and again.json()["detail"] == deleted.ALREADY_BACK
        assert Deletion.objects.get(pk=row.pk).restored_at is not None

    def test_after_a_day_it_is_not_offered(self, api, bakery, say):
        from apps.staffing import deleting

        b = bakery
        row = deleting.delete_position(cashier(b), b["manager"])
        Deletion.objects.filter(pk=row.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
        body = say("Przywróć stanowisko Kasjer", back("position", "Kasjer"))
        assert blocked(body) and removals.NOTHING_DELETED in body["notes"]


class TestTheList:
    def test_the_model_reads_names_and_times_without_amounts(self, api, bakery):
        from apps.pay import removal as pay_removal
        from apps.staffing import deleting

        b = bakery
        day = b["today"] + timedelta(days=40)
        step = PositionRate.objects.create(position=b["position"], hourly_rate="34.50", valid_from=day)
        pay_removal.delete_rate(step, b["manager"])
        deleting.delete_position(cashier(b), b["manager"])

        text, failed = tools.manager_toolbox(b["manager"], b["company"].pk, b["location"].pk).run("deleted", {})

        assert not failed and "Stanowisko „Kasjer”" in text and "Stawka stanowiska: Sprzedawca" in text
        assert "34,50" not in text and "zł" not in text
        assert '"id"' not in text and "payload" not in text

    def test_a_rate_that_comes_back_shows_its_amount_to_the_manager_only(self, api, bakery, say):
        from apps.assistant import context
        from apps.pay import removal as pay_removal

        b = bakery
        day = b["today"] + timedelta(days=40)
        for amount in ("34.50", "36.00"):
            step = PositionRate.objects.create(position=b["position"], hourly_rate=amount, valid_from=day)
            pay_removal.delete_rate(step, b["manager"])

        several = say("Przywróć stawkę sprzedawcy", back("rate", "Sprzedawca"))
        assert blocked(several) and any("34,50 zł" in note and "36,00 zł" in note for note in several["notes"])
        PositionRate.objects.all().delete()
        Deletion.objects.filter(facts__hourly_rate="36.00").delete()
        one = say("Przywróć stawkę sprzedawcy", back("rate", "Sprzedawca"))
        assert ["34,50 zł" in entry["line"] for entry in one["to_confirm"]] == [True]

        later = api.post(f"/api/locations/{b['location'].pk}/assistant-commands", {"text": "A co z grafikiem?"}).json()
        history = context.command_history(AssistantCommand.objects.get(pk=later["id"]))
        assert "Stawka stanowiska: Sprzedawca" in history and "kilka rzeczy" in history
        assert "34,50" not in history and "36,00" not in history
