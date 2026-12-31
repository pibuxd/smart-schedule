import os

# Tests run with DEBUG on so that a SECRET_KEY default is available locally and in CI.
os.environ.setdefault("DJANGO_DEBUG", "1")

import itertools
from concurrent.futures import ThreadPoolExecutor
from datetime import time
from threading import Barrier
from time import sleep

import pytest

_phone_numbers = itertools.count(1)


def next_phone() -> str:
    return f"+48601{next(_phone_numbers):06d}"


@pytest.fixture
def make_company(db):
    """Create a company with one location, one position, one shift type and one employee."""
    from apps.accounts.models import User
    from apps.staffing.models import EmployeeProfile, Position, ShiftType
    from apps.tenancy.models import Company, Location, Membership, Role

    def factory(name: str = "Firma"):
        company = Company.objects.create(name=name)
        location = Location.objects.create(company=company, name=f"{name} – lokal")
        position = Position.objects.create(location=location, name="Sprzedawca")
        shift_type = ShiftType.objects.create(location=location, name="Ranna", start_time=time(6), end_time=time(14))
        manager = User.objects.create_user(next_phone(), first_name="Menedżer")
        Membership.objects.create(company=company, user=manager, role=Role.OWNER)
        worker = User.objects.create_user(next_phone(), first_name="Pracownik")
        membership = Membership.objects.create(company=company, user=worker)
        employee = EmployeeProfile.objects.create(membership=membership, home_location=location)
        return {
            "company": company,
            "location": location,
            "position": position,
            "shift_type": shift_type,
            "manager": manager,
            "worker": worker,
            "employee": employee,
        }

    return factory


@pytest.fixture(autouse=True)
def no_assistant_key(settings):
    """Tests never reach a real model: the assistant is off unless a test sets a fake key (`with_key`)."""
    settings.OPENROUTER_API_KEY = ""
    settings.ANTHROPIC_API_KEY = ""


@pytest.fixture(autouse=True)
def alerts(settings, monkeypatch):
    """Messages to the operator "sent" during a test, as texts; none leaves the computer."""
    from apps.core import alerts

    sent = []

    def post(url, *, content, headers, timeout):
        sent.append(content.decode())
        return alerts.httpx2.Response(200, request=alerts.httpx2.Request("POST", url))

    settings.DEPLOY_ALERT_URL = "https://alerts.example/topic"
    monkeypatch.setattr(alerts.httpx2, "post", post)
    monkeypatch.setattr(alerts, "_quiet_until", {})
    return sent


@pytest.fixture(autouse=True)
def no_solver_memory_limit(settings):
    """All tests share one process, so its size says nothing about a single schedule."""
    settings.SOLVER_MEMORY_LIMIT_MB = 0


@pytest.fixture(autouse=True)
def no_waiting_between_tries(monkeypatch):
    """A failed model call is sent again at once in tests."""
    from apps.assistant import llm

    monkeypatch.setattr(llm, "RETRY_DELAYS", (0, 0))


@pytest.fixture(autouse=True)
def sms_outbox(settings):
    """Login codes "sent" during a test; the last one is `sms_outbox[-1]` as (phone, text)."""
    from apps.accounts.sms import MemorySmsSender

    settings.SMS_BACKEND = "apps.accounts.sms.MemorySmsSender"
    MemorySmsSender.outbox.clear()
    return MemorySmsSender.outbox


@pytest.fixture
def api(client):
    """JSON calls to the API: `api.post("/api/...", {...})`, `api.login(user)`."""

    class Api:
        def __init__(self, django_client):
            self.client = django_client

        def login(self, user):
            self.client.force_login(user)
            return self

        def logout(self):
            self.client.logout()
            return self

        def get(self, path, **extra):
            return self.client.get(path, **extra)

        def post(self, path, data=None, **extra):
            return self.client.post(path, data or {}, content_type="application/json", **extra)

        def patch(self, path, data=None, **extra):
            return self.client.patch(path, data or {}, content_type="application/json", **extra)

    return Api(client)


@pytest.fixture
def subscribe(db):
    """Give a company active access for a number of days (negative = expired that long ago)."""
    from datetime import timedelta

    from django.utils import timezone

    from apps.billing.models import Subscription

    def factory(company, days: float = 30):
        subscription, _ = Subscription.objects.update_or_create(
            company=company, defaults={"ends_at": timezone.now() + timedelta(days=days)}
        )
        return subscription

    return factory


def at_once(*calls):
    """Run the calls at the same moment, each on its own database connection (the test needs `transaction=True`).
    A refusal (`HttpError`) is returned as its status code."""
    from django.db import connections
    from ninja.errors import HttpError

    start = Barrier(len(calls), timeout=10)

    def run(call):
        try:
            start.wait()
            return call()
        except HttpError as exc:
            return exc.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return list(pool.map(run, calls))


def behind(first, second):
    """Run `second` when `first` has made its change but not saved it yet: `second` waits for the rows that `first`
    holds and goes on once they are saved (the test needs `transaction=True`). Both results; a refusal is its code."""
    from django.db import connection, connections, transaction
    from ninja.errors import HttpError

    def run():
        try:
            return second()
        except HttpError as exc:
            return exc.status_code
        finally:
            connections.close_all()

    waiting = """SELECT count(*) FROM pg_stat_activity
                 WHERE datname = current_database() AND pg_backend_pid() = ANY(pg_blocking_pids(pid))"""
    with ThreadPoolExecutor(max_workers=1) as pool:
        with transaction.atomic():
            result = first()
            later = pool.submit(run)
            with connection.cursor() as cursor:
                for _ in range(500):
                    if later.done() or cursor.execute(waiting).fetchone()[0]:
                        break
                    sleep(0.01)
            assert not later.done(), "the second one did not wait for the first one"
        return result, later.result(timeout=20)
