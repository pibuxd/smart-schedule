"""The worker must pick up a job that was saved together with other data in one transaction, and tidy up at night."""

from datetime import timedelta

import pytest
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.models import Session
from django.db import connection, transaction
from django.utils import timezone
from procrastinate.contrib.django import app
from procrastinate.contrib.django.models import ProcrastinateJob

from apps.core.tasks import delete_ended_sessions, delete_finished_jobs, ping


def run_worker():
    # Same connector as `manage.py procrastinate worker` uses in the worker container.
    worker_app = app.with_connector(app.connector.get_worker_connector())
    worker_app.run_worker(queues=["default"], wait=False, install_signal_handlers=False, listen_notify=False)


@pytest.mark.django_db(transaction=True)
def test_deferred_job_is_executed_by_worker():
    with transaction.atomic():
        job_id = ping.defer(message="dzień dobry")

    assert ProcrastinateJob.objects.get(id=job_id).status == "todo"

    run_worker()

    assert ProcrastinateJob.objects.get(id=job_id).status == "succeeded"


@pytest.mark.django_db(transaction=True)
def test_job_is_not_queued_when_transaction_rolls_back():
    class Boom(Exception):
        pass

    jobs_before = ProcrastinateJob.objects.count()

    with pytest.raises(Boom), transaction.atomic():
        ping.defer(message="nie zapisze się")
        raise Boom

    assert ProcrastinateJob.objects.count() == jobs_before


@pytest.mark.django_db(transaction=True)
def test_jobs_finished_a_month_ago_are_deleted_and_waiting_ones_stay():
    def happened(job_id: int, days_ago: int) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE procrastinate_events SET at = now() - make_interval(days => %s) WHERE job_id = %s",
                [days_ago, job_id],
            )

    old = ping.defer(message="stare")
    recent = ping.defer(message="niedawne")
    run_worker()
    happened(old, 31)
    happened(recent, 29)
    waiting = ping.configure(queue="solver").defer(message="czeka")
    happened(waiting, 31)

    cleaning = delete_finished_jobs.defer(timestamp=0)
    run_worker()

    assert ProcrastinateJob.objects.get(id=cleaning).status == "succeeded"
    assert set(ProcrastinateJob.objects.values_list("id", flat=True)) >= {recent, waiting}
    assert not ProcrastinateJob.objects.filter(id=old).exists()


@pytest.mark.django_db
def test_sessions_that_ran_out_are_deleted():
    ended, live = SessionStore(), SessionStore()
    ended.create()
    live.create()
    Session.objects.filter(pk=ended.session_key).update(expire_date=timezone.now() - timedelta(minutes=1))

    delete_ended_sessions(0)

    assert list(Session.objects.values_list("pk", flat=True)) == [live.session_key]
