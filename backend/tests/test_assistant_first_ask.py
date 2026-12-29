"""The manager's assistant asks for availability for the first time, also for a month without a period yet
(docs/plan.md 80)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.assistant import collecting, llm, services
from apps.assistant.models import AssistantRuleSet, ManagerInstruction
from apps.notifications.models import Notification
from apps.scheduling.models import SchedulePeriod
from tests.test_assistant import instruction, plan, run, shop  # noqa: F401  (fixture)
from tests.test_assistant import with_key as with_key

pytestmark = pytest.mark.django_db
MONTHS = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec"]
MONTHS += ["lipiec", "sierpień", "wrzesień", "październik", "listopad", "grudzień"]


def ask(api, shop, monkeypatch, text="Poproś o dyspozycje.", start="", end="", deadline="", **more):  # noqa: F811
    api.login(shop["manager"])
    wanted = [llm.AvailabilityToAsk(start=str(start), end=str(end), deadline=str(deadline))]
    return run(api, shop, monkeypatch, plan(ask_availability=wanted, **more), text=text)


def accept(api, body):
    return api.post(f"/api/assistant-commands/{body['id']}/apply")


def label(period) -> str:
    return f"{period.start:%d.%m}–{period.end:%d.%m.%Y}"


@pytest.fixture
def quiet(shop):  # noqa: F811
    """The next month has its period, but nobody has been asked about it. Its deadline is still ahead."""
    period = shop["period"]
    period.availability_requested_at = None
    period.availability_deadline = max(timezone.localdate(), period.start - timedelta(days=5))
    period.save()
    return shop


def test_everyone_gets_the_request_on_acceptance(api, quiet, with_key, monkeypatch):
    period = quiet["period"]
    body = ask(api, quiet, monkeypatch)

    assert body["lines"] == [
        f"Poproszę o dyspozycje na okres {label(period)}, termin {period.deadline:%d.%m}. Prośbę dostaną 2 osoby."
    ]
    assert body["notes"] == [collecting.SENT_NOTE] and body["asks_availability"] and body["outside_agreements"]
    assert body["can_apply"] and not Notification.objects.exists()

    applied = accept(api, body)

    assert applied.status_code == 200, applied.json()
    assert applied.json()["notes"] == []
    period.refresh_from_db()
    assert period.availability_requested_at is not None
    assert {n.kind for n in Notification.objects.all()} == {"availability_requested"}
    assert Notification.objects.count() == 2 and accept(api, body).status_code == 409


def test_a_month_without_a_period_gets_one(api, shop, with_key, monkeypatch):  # noqa: F811
    """Every month starts so: the last period ends, the next is not there yet."""
    start = shop["period"].end + timedelta(days=1)
    end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    body = ask(api, shop, monkeypatch, f"Poproś o dyspozycje na {MONTHS[start.month - 1]}.", start, end)

    deadline = start - timedelta(days=shop["location"].availability_deadline_days)
    dates = f"{start:%d.%m}–{end:%d.%m.%Y}"
    assert body["lines"] == [
        f"Dodam nowy okres grafiku {dates} i poproszę o dyspozycje, termin {deadline:%d.%m}. Prośbę dostaną 2 osoby."
    ]
    assert SchedulePeriod.objects.count() == 1

    assert accept(api, body).status_code == 200
    made = SchedulePeriod.objects.get(start=start)
    assert (made.end, made.deadline, made.status) == (end, deadline, "collecting")
    assert made.availability_requested_at is not None and Notification.objects.count() == 2


def test_the_month_is_read_from_the_words_when_the_model_gives_no_dates(api, shop, with_key, monkeypatch):  # noqa: F811
    start = shop["period"].end + timedelta(days=1)
    body = ask(api, shop, monkeypatch, f"Poproś o dyspozycje na {MONTHS[start.month - 1]}.")
    assert f"nowy okres grafiku {start:%d.%m}–" in body["lines"][0]


def test_the_month_written_wins_over_the_models_dates(api, quiet, with_key, monkeypatch):
    period = quiet["period"]
    wrong = period.end + timedelta(days=1)
    said = f"Poproś o dyspozycje na {MONTHS[period.start.month - 1]}."
    body = ask(api, quiet, monkeypatch, said, wrong, wrong + timedelta(days=27))
    assert f"na okres {label(period)}" in body["lines"][0]


def test_without_a_month_and_a_period_it_is_the_next_one(api, shop, with_key, monkeypatch):  # noqa: F811
    SchedulePeriod.objects.filter(pk=shop["period"].pk).update(status="published")
    start = shop["period"].end + timedelta(days=1)
    assert f"nowy okres grafiku {start:%d.%m}–" in ask(api, shop, monkeypatch)["lines"][0]
    shop["location"].schedule_period = "week"
    shop["location"].save()
    week = f"nowy okres grafiku {start:%d.%m}–{start + timedelta(days=6):%d.%m.%Y}"
    assert week in ask(api, shop, monkeypatch)["lines"][0]


def test_the_deadline_the_manager_names(api, quiet, with_key, monkeypatch):
    period = quiet["period"]
    day = max(timezone.localdate(), period.start - timedelta(days=1))
    body = ask(api, quiet, monkeypatch, "Poproś o dyspozycje, termin do końca miesiąca.", deadline=day)
    assert f"termin {day:%d.%m}." in body["lines"][0]
    assert accept(api, body).status_code == 200
    period.refresh_from_db()
    assert period.deadline == day


@pytest.mark.parametrize("days, why", [(-1, collecting.PAST_DEADLINE), (400, collecting.LATE_DEADLINE)])
def test_an_impossible_deadline_is_asked_about(api, quiet, with_key, monkeypatch, days, why):
    said = "Poproś o dyspozycje, termin do wtedy."
    body = ask(api, quiet, monkeypatch, said, deadline=timezone.localdate() + timedelta(days=days))
    assert not body["can_apply"] and body["question"].startswith(why.split("{")[0])


def test_when_the_usual_deadline_has_passed_the_app_asks_for_one(api, quiet, with_key, monkeypatch):
    SchedulePeriod.objects.filter(pk=quiet["period"].pk).update(
        availability_deadline=timezone.localdate() - timedelta(days=1)
    )
    body = ask(api, quiet, monkeypatch)
    assert not body["can_apply"] and body["lines"] == []
    assert body["question"].startswith("Do kiedy mają wysłać dyspozycje na okres")


def test_somebody_asked_already_gets_a_reminder(api, shop, with_key, monkeypatch):  # noqa: F811
    """ "Poproś o dyspozycje" about a period that is collected: only those who have not sent it, not everyone again."""
    body = ask(api, shop, monkeypatch)
    assert body["has_reminder"] and not body["asks_availability"]
    assert body["lines"][0].startswith(f"Przypomnę o dyspozycjach na okres {label(shop['period'])}")
    assert collecting.ASKED_BEFORE.format(label=label(shop["period"])) in body["notes"]


def test_the_answer_does_not_promise_a_request_that_became_a_reminder(api, shop, with_key, monkeypatch):  # noqa: F811
    """Real model: "Proponuję poprosić wszystkich" stood over a plan that reminds two people."""
    said = "Proponuję poprosić wszystkich o dyspozycje na luty (1–28.02.2027)."
    body = ask(api, shop, monkeypatch, reply=said)
    assert body["has_reminder"] and body["reply"] == collecting.REMINDS_REPLY
    body = ask(api, shop, monkeypatch, reply=f"W piątek pracuje Anna. {said}")
    assert body["reply"] == f"W piątek pracuje Anna. {collecting.REMINDS_REPLY}"


@pytest.mark.parametrize(
    ("count", "words"),
    [(1, "dostanie 1 osoba"), (3, "dostaną 3 osoby"), (12, "dostanie 12 osób"), (22, "dostaną 22 osoby")],
)
def test_how_many_people_get_it_in_good_polish(count, words):
    assert collecting.get_it(count) == words


def test_a_reminder_nobody_was_asked_about_is_the_first_request(api, quiet, with_key, monkeypatch):
    api.login(quiet["manager"])
    body = run(api, quiet, monkeypatch, plan(remind_availability=["*"]), text="Przypomnij o dyspozycjach.")
    assert body["asks_availability"] and body["lines"][0].startswith("Poproszę o dyspozycje na okres")


def test_an_arranged_period_is_not_asked_about(api, shop, with_key, monkeypatch):  # noqa: F811
    SchedulePeriod.objects.filter(pk=shop["period"].pk).update(status="draft")
    said = f"Poproś o dyspozycje na {MONTHS[shop['period'].start.month - 1]}."
    body = ask(api, shop, monkeypatch, said)
    assert not body["can_apply"] and collecting.ARRANGED.format(label=label(shop["period"])) in body["notes"]


def test_days_that_have_begun_need_the_form(api, shop, with_key, monkeypatch):  # noqa: F811
    today = timezone.localdate()
    body = ask(api, shop, monkeypatch, start=today.replace(day=1), end=today)
    assert not body["can_apply"] and collecting.BAD_DATES in body["notes"]


def test_agreements_of_the_same_message_wait_for_that_period(api, quiet, with_key, monkeypatch):
    body = ask(api, quiet, monkeypatch, "Poproś o dyspozycje. Anna i Kasia osobno.", new_instructions=[instruction()])
    assert body["can_apply"] and not body["outside_agreements"]
    assert accept(api, body).status_code == 200
    saved = ManagerInstruction.objects.get()
    assert saved.rule_set.period == quiet["period"] and AssistantRuleSet.objects.count() == 1


def test_asking_and_arranging_the_same_period_at_once(api, quiet, with_key, monkeypatch):
    body = ask(api, quiet, monkeypatch, "Poproś o dyspozycje i ułóż grafik.", arrange="again")
    assert body["can_apply"] and not body["arranges"] and body["asks_availability"]
    assert collecting.ARRANGE_LATER in body["notes"]


def test_people_without_an_account_yet(api, quiet, with_key, monkeypatch):
    User.objects.filter(pk=quiet["worker"].pk).update(invited_phone="+48600700800", phone_e164="~anna", is_active=False)
    body = ask(api, quiet, monkeypatch)
    assert body["lines"][0].endswith("Prośbę dostanie 1 osoba.")
    assert any("nie przyjęli jeszcze zaproszenia" in note and "Anna" in note for note in body["notes"])


def test_nobody_to_ask(api, quiet, with_key, monkeypatch):
    for profile in (quiet["employee"], quiet["kasia"]):
        profile.is_active = False
        profile.save()
    body = ask(api, quiet, monkeypatch)
    assert not body["can_apply"] and collecting.NOBODY in body["notes"]


def test_asked_with_the_button_meanwhile(api, quiet, with_key, monkeypatch):
    body = ask(api, quiet, monkeypatch)
    SchedulePeriod.objects.filter(pk=quiet["period"].pk).update(availability_requested_at=timezone.now())
    refused = accept(api, body)
    assert refused.status_code == 409 and services.NOTHING_SAVED in refused.json()["detail"]
    assert not Notification.objects.exists()


def test_a_period_added_by_somebody_else_meanwhile(api, shop, with_key, monkeypatch):  # noqa: F811
    start = shop["period"].end + timedelta(days=1)
    body = ask(api, shop, monkeypatch, start=start, end=start + timedelta(days=27))
    SchedulePeriod.objects.create(location=shop["location"], start=start, end=start + timedelta(days=6))
    refused = accept(api, body)
    assert refused.status_code == 409 and services.NOTHING_SAVED in refused.json()["detail"]
    assert SchedulePeriod.objects.count() == 2 and not Notification.objects.exists()


def test_only_a_manager_of_the_location(api, quiet, make_company, with_key, monkeypatch):
    body = ask(api, quiet, monkeypatch)
    api.login(quiet["worker"])
    assert accept(api, body).status_code == 403
    api.login(make_company("Inna firma")["manager"])
    assert accept(api, body).status_code == 404
    assert not Notification.objects.exists()
