"""Background tasks of the core app: the queue's smoke test, and the nightly clean-up of rows nobody reads again."""

import logging
from importlib import import_module

from asgiref.sync import async_to_sync
from django.conf import settings
from procrastinate.contrib.django import app

logger = logging.getLogger(__name__)

# Long enough to look into what a job did last month.
KEEP_FINISHED_JOBS_DAYS = 30


@app.task(queue="default", name="core.ping")
def ping(message: str) -> str:
    """Smoke-test task proving that the worker picks up jobs from the queue."""
    logger.info("ping task received: %s", message)
    return message


@app.periodic(cron="27 3 * * *")
@app.task(queue="default", name="core.delete_finished_jobs")
def delete_finished_jobs(timestamp: int) -> None:
    """The two tasks that run every ten minutes alone leave 100 000 finished jobs a year, with their events."""
    async_to_sync(app.job_manager.delete_old_jobs)(
        nb_hours=KEEP_FINISHED_JOBS_DAYS * 24, include_failed=True, include_cancelled=True, include_aborted=True
    )


@app.periodic(cron="37 3 * * *")
@app.task(queue="default", name="core.delete_ended_sessions")
def delete_ended_sessions(timestamp: int) -> None:
    """Django never removes the sessions that ran out by themselves (60 days without use)."""
    import_module(settings.SESSION_ENGINE).SessionStore.clear_expired()
