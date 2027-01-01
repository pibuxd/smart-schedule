"""How long the chats with the assistant are kept (docs/plan.md 92)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.assistant.models import AssistantCommand, AssistantRuleSet, AssistantUsage, ManagerInstruction
from apps.assistant.retention import delete_old_messages, forget_model_answers
from apps.assistant.tasks import delete_old_messages as job
from apps.availability.models import TextRequest
from apps.history import services as history
from apps.history.models import ChangeRecord
from apps.scheduling.models import SchedulePeriod

pytestmark = pytest.mark.django_db
S = TextRequest.Status


@pytest.fixture
def shop(make_company, subscribe):
    made = make_company("Przepiekarnia")
    subscribe(made["company"])
    today = timezone.localdate()
    made["period"] = SchedulePeriod.objects.create(
        location=made["location"], start=today, end=today + timedelta(days=27), availability_deadline=today
    )
    return made


def ago(days):
    return timezone.now() - timedelta(days=days)


def wrote(shop, text, days, status=S.ANSWERED, **more):
    return TextRequest.objects.create(
        employee=shop["employee"], period=shop["period"], text=text, status=status, created_at=ago(days), **more
    )


def asked(shop, days, **more):
    return AssistantCommand.objects.create(
        location=shop["location"], created_by=shop["manager"], text="x", created_at=ago(days), **more
    )


def texts():
    return set(TextRequest.objects.values_list("text", flat=True))


def test_a_managers_messages_go_after_180_days_and_what_they_changed_stays(shop):
    old, newer = asked(shop, 181, status="applied"), asked(shop, 179)
    rules = AssistantRuleSet.objects.create(location=shop["location"], period=shop["period"])
    AssistantCommand.objects.filter(pk=old.pk).update(rule_set=rules)
    # Saved before limits of hours had a unit: it is read from the message, so it must be known before the words go.
    limit, words = {"type": "limit_godzin", "max_hours": 30}, "Kasia najwyżej 30 godzin w tygodniu"
    for days in (181, 179):
        ManagerInstruction.objects.create(
            location=shop["location"],
            rule_set=rules,
            employee=shop["employee"],
            data=limit,
            position=1,
            source_text=words,
            created_at=ago(days),
        )
    AssistantUsage.objects.create(
        location=shop["location"],
        kind="manager",
        message_id=old.pk,
        backend="x",
        model="x",
        calls=1,
        input_tokens=1,
        output_tokens=1,
        duration_ms=1,
    )
    with history.through_assistant(old):
        history.record("rules", company_id=shop["company"].pk, user=shop["manager"], location=shop["location"])

    assert delete_old_messages() == (1, 0)

    assert list(AssistantCommand.objects.all()) == [newer]
    assert list(ManagerInstruction.objects.order_by("created_at").values_list("data", "source_text")) == [
        ({**limit, "hours_period": "week"}, ""),
        (limit, words),
    ]
    assert AssistantUsage.objects.count() == 1
    record = ChangeRecord.objects.get()
    assert (record.via, record.command) == ("assistant", None)


def test_an_employees_answered_messages_go_and_requests_stay(shop):
    wrote(shop, "pytanie", 181)
    wrote(shop, "nie na temat", 181, S.REJECTED)
    wrote(shop, "nowsze pytanie", 179)
    wrote(shop, "odrzucona przez kierownika", 400, S.REJECTED, manager_rejected=True)
    for status in (S.INTERPRETED, S.NEEDS_MANAGER, S.SUPERSEDED):
        wrote(shop, status.value, 400, status)

    assert delete_old_messages() == (0, 2)

    kept = {"nowsze pytanie", "odrzucona przez kierownika", "interpreted", "needs_manager", "superseded"}
    assert texts() == kept
    assert delete_old_messages() == (0, 0)


def test_a_question_stays_as_long_as_the_request_it_explains(shop):
    first = wrote(shop, "nie mogę w piątek", 200, question="W który piątek?")
    second = wrote(shop, "ten za tydzień", 199, question="Cały dzień?", answer_to=first)
    wrote(shop, "tak", 198, S.INTERPRETED, answer_to=second)
    lost = wrote(shop, "wolę rano", 200, question="W jakie dni?")
    wrote(shop, "nieważne", 199, answer_to=lost)
    fresh = wrote(shop, "stare pytanie", 181, question="Kiedy?")
    wrote(shop, "nowa odpowiedź", 1, answer_to=fresh)

    assert delete_old_messages() == (0, 2)

    assert texts() == {"nie mogę w piątek", "ten za tydzień", "tak", "stare pytanie", "nowa odpowiedź"}


def test_the_models_own_answers_go_after_30_days(shop):
    answer = {"reply": "Dobrze."}
    old, new = asked(shop, 31, assistant_answer=answer, plan={"reply": "Dobrze."}), asked(shop, 29)
    AssistantCommand.objects.filter(pk=new.pk).update(assistant_answer=answer)
    request = wrote(shop, "prośba", 31, S.NEEDS_MANAGER, assistant_answer=answer)

    assert forget_model_answers() == 2

    for row in (old, new, request):
        row.refresh_from_db()
    assert (old.assistant_answer, old.plan) == (None, {"reply": "Dobrze."})
    assert request.assistant_answer is None and new.assistant_answer == answer


def test_the_nightly_job_does_both(shop):
    asked(shop, 181)
    row = asked(shop, 31, assistant_answer={"reply": "x"})

    assert job(0) == 1

    row.refresh_from_db()
    assert row.assistant_answer is None
