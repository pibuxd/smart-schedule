"""deploy/update.sh and deploy/ci-ready.py say why a version is not deployed instead of ending without a word."""

import importlib.util
import io
import json
import os
import shutil
import subprocess
from pathlib import Path
from urllib.error import URLError

import pytest

DEPLOY = Path(__file__).resolve().parents[2] / "deploy"
REMOTE = "https://github.com/pibuxd/smart-schedule.git"
COMMIT = "3ec6789" + "0" * 33
RUN_URL = "https://github.com/pibuxd/smart-schedule/actions/runs/1"


@pytest.fixture
def ci_ready():
    spec = importlib.util.spec_from_file_location("ci_ready", DEPLOY / "ci-ready.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(conclusion, number=1, **changes):
    return {
        "head_sha": COMMIT,
        "head_branch": "main",
        "event": "push",
        "run_number": number,
        "conclusion": conclusion,
        "html_url": RUN_URL,
        **changes,
    }


@pytest.mark.parametrize(
    ("runs", "expected"),
    [
        ([run("success")], None),
        ([run("failure", 1), run("success", 2)], None),
        ([run(None)], "jeszcze trwają"),
        ([run("success", 1), run(None, 2)], "jeszcze trwają"),
        ([run("failure")], "nie przeszły"),
        ([run("timed_out")], "nie przeszły"),
        ([run("cancelled")], "zostały przerwane"),
        ([], "jeszcze nie ruszyły"),
        ([run("success", event="pull_request")], "jeszcze nie ruszyły"),
        ([run("success", head_branch="other")], "jeszcze nie ruszyły"),
    ],
)
def test_the_reason_follows_the_newest_run_on_the_branch(ci_ready, monkeypatch, runs, expected):
    answer = json.dumps({"workflow_runs": runs}).encode()
    monkeypatch.setattr(ci_ready, "urlopen", lambda url, timeout: io.BytesIO(answer))
    reason = ci_ready.obstacle(REMOTE, "main", COMMIT)
    if expected is None:
        assert reason is None
    else:
        assert expected in reason
        assert "3ec6789" in reason
        assert (RUN_URL in reason) == ("ruszyły" not in reason)


def test_github_that_does_not_answer_is_a_reason_not_a_crash(ci_ready, monkeypatch):
    def no_network(url, timeout):
        raise URLError("no network")

    monkeypatch.setattr(ci_ready, "urlopen", no_network)
    assert "Nie udało się sprawdzić testów" in ci_ready.obstacle(REMOTE, "main", COMMIT)


def test_a_wrong_address_or_a_shortened_commit_is_named(ci_ready):
    address = "https://secret-token@example.com/a/b.git"
    assert "GitHuba" in ci_ready.obstacle(address, "main", COMMIT)
    assert "secret-token" not in ci_ready.obstacle(address, "main", COMMIT)
    assert "40 znaków" in ci_ready.obstacle(REMOTE, "main", "3ec6789")


class Vps:
    """A server's clone of a small repository, with stand-ins for docker, the backup and the check of the tests."""

    def __init__(self, folder):
        self.github, self.app, self.bin = folder / "github", folder / "app", folder / "bin"
        self.docker_calls = folder / "docker-calls"
        self.env = {
            **os.environ,
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "GRAFIKOMAT_DEPLOY_LOCK_HELD": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            **{f"GIT_{field}": "test@example.com" for field in ("AUTHOR_NAME", "AUTHOR_EMAIL")},
            **{f"GIT_{field}": "test@example.com" for field in ("COMMITTER_NAME", "COMMITTER_EMAIL")},
        }
        self.bin.mkdir()
        self.script(self.bin / "docker", f'echo "$@" >> {self.docker_calls}')
        (self.github / "deploy").mkdir(parents=True)
        shutil.copy(DEPLOY / "update.sh", self.github / "deploy")
        self.script(self.github / "deploy" / "backup.sh", "exit 0")
        self.script(self.github / "deploy" / "check-health.sh", "exit 0")
        self.tests_say("")
        self.git(self.github, "init", "--quiet", "--initial-branch=main")
        self.commit(self.github)
        self.git(folder, "clone", "--quiet", str(self.github), str(self.app))

    def script(self, path, text):
        path.write_text(f"#!/bin/sh\n{text}\n")
        path.chmod(0o755)

    def git(self, folder, *args):
        result = subprocess.run(  # noqa: S603
            ["git", *args],  # noqa: S607
            cwd=folder,
            env=self.env,
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()

    def commit(self, folder):
        self.git(folder, "add", "--all")
        self.git(folder, "commit", "--quiet", "--allow-empty", f"--message=change in {folder.name}")
        return self.git(folder, "rev-parse", "HEAD")

    def tests_say(self, reason):
        """What the server's ci-ready.py answers: nothing (the tests passed) or the reason to wait."""
        for folder in (self.github, self.app):
            if folder.exists():
                (folder / "deploy" / "ci-ready.py").write_text(f"import sys\nsys.exit({reason!r} or 0)\n")

    def update(self, *args):
        return subprocess.run(  # noqa: S603
            [self.app / "deploy" / "update.sh", *args], env=self.env, capture_output=True, text=True
        )

    def assert_refused(self, result, reason):
        assert result.returncode == 1
        assert reason in result.stderr
        assert "Nic nie wdrożono" in result.stderr
        assert not self.docker_calls.exists()


@pytest.fixture
def vps(tmp_path):
    return Vps(tmp_path)


def test_a_tested_version_is_deployed(vps):
    newest = vps.commit(vps.github)
    result = vps.update()
    assert result.returncode == 0, result.stderr
    assert "Nic nie wdrożono" not in result.stderr
    assert (vps.app / ".deployed-commit").read_text().strip() == newest
    assert "compose build api" in vps.docker_calls.read_text()


def test_unfinished_tests_stop_the_update_with_a_reason(vps):
    before = vps.git(vps.app, "rev-parse", "HEAD")
    vps.commit(vps.github)
    vps.tests_say("Testy jeszcze trwają")
    vps.assert_refused(vps.update(), "Testy jeszcze trwają")
    assert vps.git(vps.app, "rev-parse", "HEAD") == before


def test_a_commit_made_on_the_server_is_named(vps):
    vps.commit(vps.app)
    vps.commit(vps.github)
    vps.assert_refused(vps.update(), "nie jest nowsza")


def test_a_version_from_outside_the_branch_is_named(vps):
    vps.git(vps.github, "switch", "--quiet", "--create", "other")
    other = vps.commit(vps.github)
    vps.git(vps.app, "fetch", "--quiet", "origin", "other")
    vps.assert_refused(vps.update(other), "nie ma na gałęzi main")
