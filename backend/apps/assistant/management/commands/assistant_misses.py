"""Everything the assistant could not turn into settings, as CSV: to see which kinds of requests and commands
are missing from the closed lists (and to improve the prompts).

    python manage.py assistant_misses [--days 30] > misses.csv

Rows: employee requests left to the manager (assistant off, unsure, failed, "not what I meant", or an answer
the person forwarded: `forwarded_answer`, to see how often plain questions reach the manager), messages it
refused as unrelated to work, and manager commands that failed, asked a question, dropped something (notes) or
proposed nothing. Answers to questions and the assistant's questions back are not misses; an answer to such a
question is listed with the first message and the question. `assistant_answer` also lists the tools it read. The
text is what people wrote, so the file is for the superadmin only.
"""

import json
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.assistant.models import AssistantCommand
from apps.assistant.services import exchange
from apps.availability.models import TextRequest
from apps.core.csv_file import csv_file

COLUMNS = ("created_at", "kind", "company", "location", "text", "reason", "assistant_answer")


class Command(BaseCommand):
    help = "CSV of employee requests and manager commands the assistant could not turn into settings."

    def add_arguments(self, parser):
        parser.add_argument(
            "--days", type=int, default=30, help="How many days back (default 30; answers are kept for 30)."
        )

    def handle(self, *args, days: int, **options):
        since = timezone.now() - timedelta(days=days)
        self.stdout.write(csv_file([COLUMNS, *misses(since)]), ending="")


def misses(since):
    rows = []
    requests = (
        TextRequest.objects.filter(  # superadmin
            created_at__gte=since, status__in=[TextRequest.Status.NEEDS_MANAGER, TextRequest.Status.REJECTED]
        )
        .select_related("company", "period__location", "employee__home_location", "answer_to__answer_to__answer_to")
        .order_by("created_at")
    )
    for r in requests:
        text = r.text
        if r.answer_to:
            # An answer to the assistant's question makes sense only with the earlier messages and the questions.
            text = " | ".join(
                [*(f"{m.text} | pytanie: {m.question}" for m in exchange(r.answer_to)), f"odpowiedź: {r.text}"]
            )
        if r.status == TextRequest.Status.REJECTED:
            reason = "unrelated"
        elif r.employee_corrected and not r.unread_reason and r.interpretation is None:
            reason = "forwarded_answer"  # an answered question the person handed to the manager
        elif r.employee_corrected and not r.unread_reason:
            reason = "employee_said_wrong"
        else:
            reason = r.unread_reason
        rows.append(
            (
                r.created_at.isoformat(timespec="seconds"),
                "request",
                r.company.name,
                r.location.name,
                text,
                reason,
                _json(r.assistant_answer),
            )
        )
    commands = (
        AssistantCommand.objects.filter(created_at__gte=since)  # superadmin: all companies
        .exclude(status=AssistantCommand.Status.QUEUED)
        .select_related("company", "location")
        .order_by("created_at")
    )
    for c in commands:
        reason = _command_reason(c)
        if reason:
            rows.append(
                (
                    c.created_at.isoformat(timespec="seconds"),
                    "command",
                    c.company.name,
                    c.location.name,
                    c.text,
                    reason,
                    _json(c.assistant_answer),
                )
            )
    return sorted(rows)


def _command_reason(command: AssistantCommand) -> str:
    if command.status == AssistantCommand.Status.UNAVAILABLE:
        return "off"
    if command.status == AssistantCommand.Status.FAILED:
        return "failed"
    plan = command.plan or {}
    if plan.get("out_of_scope"):
        return "out_of_scope"
    if plan.get("blocked"):
        return "rejected_plan: " + " | ".join(str(n) for n in plan.get("notes", []))
    if plan.get("informational") and not plan.get("question"):
        return ""
    if plan.get("question"):
        return "question"
    if plan.get("notes"):
        return "notes: " + " | ".join(str(n) for n in plan["notes"])
    if not (plan.get("lines") or plan.get("leaves")):
        return "no_changes"
    return ""


def _json(value) -> str:
    return "" if value is None else json.dumps(value, ensure_ascii=False)
