"""Deployment check: each queue must execute a new job on its own worker."""

import time

from django.core.management.base import BaseCommand, CommandError
from procrastinate.contrib.django.models import ProcrastinateJob

from apps.core.tasks import ping


class Command(BaseCommand):
    help = "Check that the default, assistant and solver queues execute jobs."

    def handle(self, *args, **options):
        queues = ("default", "assistant", "solver")
        pending = {ping.configure(queue=q, priority=100).defer(message="deployment check"): q for q in queues}
        deadline = time.monotonic() + 300
        while pending and time.monotonic() < deadline:
            for job_id, status in ProcrastinateJob.objects.filter(pk__in=pending).values_list("pk", "status"):
                if status == "succeeded":
                    del pending[job_id]
                elif status in {"failed", "aborted", "cancelled"}:
                    raise CommandError(f"Queue {pending[job_id]}: {status}")
            if pending:
                time.sleep(2)
        if pending:
            raise CommandError(f"Queues did not respond: {', '.join(pending.values())}")
        self.stdout.write("All queues responded.")
