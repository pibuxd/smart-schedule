"""How long the chats with the assistant are kept (docs/plan.md 92; the privacy policy says the same in "Jak długo").

Nothing that counts depends on a message: agreements, rules, shifts and the change log are rows of their own, and a
request an employee's message became is part of the schedule's history, so it stays together with the questions the
assistant asked about it."""

from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from apps.assistant import readings
from apps.assistant.models import AssistantCommand, ManagerInstruction
from apps.availability.models import TextRequest

KEEP_MESSAGES_DAYS = 180
# What the model answered word for word: only for looking into what it got wrong (`assistant_misses`).
KEEP_MODEL_ANSWERS_DAYS = 30

# An employee's messages that ended with words alone. A request the manager turned down is not one of them.
ONLY_TALK = (TextRequest.Status.ANSWERED, TextRequest.Status.REJECTED)


def delete_old_messages(now=None) -> tuple[int, int]:
    """Delete the messages older than `KEEP_MESSAGES_DAYS`; returns how many of managers and of employees."""
    before = (now or timezone.now()) - timedelta(days=KEEP_MESSAGES_DAYS)
    commands = AssistantCommand.objects.filter(created_at__lt=before)  # periodic job over all companies
    managers = commands.count()
    commands.delete()
    # An agreement keeps what was read from the message, not its words.
    for row in ManagerInstruction.objects.filter(created_at__lt=before).exclude(source_text=""):  # over all companies
        ManagerInstruction.objects.filter(pk=row.pk).update(
            data=readings.saved_reading(row.data, row.source_text), source_text=""
        )
    # A question explains the message that answers it (`answer_to`), so the newest of an exchange goes first: when that
    # one stays, because it is a saved request or not old yet, the questions before it stay too.
    talk = TextRequest.objects.filter(  # periodic job over all companies
        created_at__lt=before, status__in=ONLY_TALK, manager_rejected=False, answers__isnull=True
    )
    employees = 0
    while pks := list(talk.values_list("pk", flat=True)):
        TextRequest.objects.filter(pk__in=pks).delete()
        employees += len(pks)
    return managers, employees


def forget_model_answers(now=None) -> int:
    """Drop the model's own answers older than `KEEP_MODEL_ANSWERS_DAYS`; the messages and their plans stay."""
    before = (now or timezone.now()) - timedelta(days=KEEP_MODEL_ANSWERS_DAYS)
    return sum(
        model.objects.filter(created_at__lt=before, assistant_answer__isnull=False).update(assistant_answer=None)
        for model in (AssistantCommand, TextRequest)
    )
