"""The solver's worker gives its memory back after every schedule and stops one that needs too much (docs/deploy.md)."""

import sys

import pytest

from apps.core import memory
from apps.scheduling.generation import TOO_BIG, cancel_generation, request_generation, run_generation
from apps.scheduling.models import GenerationRun, ScheduleVersion
from apps.scheduling.tasks import solve_schedule
from tests.test_generation import FAST, _ctx, shop  # noqa: F401 - a fixture


@pytest.fixture
def held(settings, monkeypatch):
    """The memory the process seems to hold, in MB; the limit is 900."""
    settings.SOLVER_MEMORY_LIMIT_MB = 900
    now = {"mb": 200}
    monkeypatch.setattr(memory, "used_mb", lambda: now["mb"])
    return now


def _queued(shop):  # noqa: F811
    return request_generation(_ctx(shop), [shop["period"]])[0]


@pytest.mark.django_db
def test_a_schedule_over_the_memory_limit_fails_with_a_clear_message(shop, held, alerts):  # noqa: F811
    held["mb"] = 901
    run = run_generation(_queued(shop).pk, **FAST)

    assert (run.status, run.error) == (GenerationRun.Status.FAILED, TOO_BIG)
    assert not ScheduleVersion.objects.exists()
    assert alerts == ["Układanie grafiku przerwane: przekroczony limit pamięci 900 MB."]

    held["mb"] = 900  # the same worker goes on with the next schedule
    assert run_generation(_queued(shop).pk, **FAST).status == GenerationRun.Status.SUCCEEDED


@pytest.mark.django_db
@pytest.mark.parametrize(("limit", "used"), [(0, 5000), (900, None)])
def test_no_limit_or_an_unknown_size_does_not_stop_anything(shop, held, settings, limit, used):  # noqa: F811
    settings.SOLVER_MEMORY_LIMIT_MB = limit
    held["mb"] = used
    assert run_generation(_queued(shop).pk, **FAST).status == GenerationRun.Status.SUCCEEDED


@pytest.mark.django_db
def test_a_run_cancelled_just_before_the_limit_stays_cancelled(shop, held, monkeypatch):  # noqa: F811
    run = _queued(shop)

    def cancelled_meanwhile():
        if GenerationRun.objects.filter(pk=run.pk, status=GenerationRun.Status.RUNNING).exists():
            cancel_generation(_ctx(shop), GenerationRun.objects.get(pk=run.pk))
        return 901

    monkeypatch.setattr(memory, "used_mb", cancelled_meanwhile)
    run = run_generation(run.pk, **FAST)
    assert (run.status, run.error) == (GenerationRun.Status.CANCELLED, "")


@pytest.mark.parametrize("crashes", [False, True])
def test_the_worker_gives_memory_back_after_every_job(monkeypatch, crashes):
    def run_generation(run_id):
        if crashes:
            raise RuntimeError("database gone")

    given_back = []
    monkeypatch.setattr("apps.scheduling.generation.run_generation", run_generation)
    monkeypatch.setattr(memory, "give_back", lambda: given_back.append(True))
    if crashes:
        with pytest.raises(RuntimeError):
            solve_schedule("some-run")
    else:
        assert solve_schedule("some-run") == "missing"
    assert given_back == [True]


@pytest.mark.skipif(sys.platform != "linux", reason="reads /proc")
def test_freed_memory_goes_back_to_the_system():
    blocks = [bytes([1]) * 50_000 for _ in range(4000)]  # about 190 MB in pieces glibc keeps after freeing
    last = bytes([1]) * 50_000  # holds the top of the heap
    full = memory.used_mb()
    del blocks
    memory.give_back()
    assert last and memory.used_mb() < full - 120


def test_a_c_library_without_malloc_trim_is_fine(monkeypatch):
    monkeypatch.setattr(memory.ctypes, "CDLL", lambda name: object())
    memory.give_back()


def test_a_system_without_proc_has_an_unknown_size(monkeypatch, tmp_path):
    monkeypatch.setattr(memory, "STATM", tmp_path / "missing")
    assert memory.used_mb() is None
