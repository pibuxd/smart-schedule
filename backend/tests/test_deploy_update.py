"""deploy/update.sh waits for the tests of a version, it and deploy/ci-ready.py say why a version is not deployed
instead of ending without a word, and the build cache is cleaned however a deploy ends."""

import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import signal
import subprocess
import time
from pathlib import Path
from urllib.error import URLError

import pytest

DEPLOY = Path(__file__).resolve().parents[2] / "deploy"
REMOTE = "https://github.com/pibuxd/smart-schedule.git"
COMMIT = "3ec6789" + "0" * 33
RUN_URL = "https://github.com/pibuxd/smart-schedule/actions/runs/1"
# What cleans the build cache, as docker is called by update.sh and by cron.
CLEANING = "builder prune -f --max-used-space 3gb"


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


@pytest.fixture
def github(ci_ready, monkeypatch):
    """`github(answer, answer, …)`: what GitHub says at the following questions (a list of runs or an error); the last
    one stays. A minute of waiting takes no time. Returns the pauses."""
    clock, pauses = [0.0], []

    def sleep(seconds):
        clock[0] += seconds
        pauses.append(seconds)

    def says(*answers):
        left = list(answers)

        def urlopen(url, timeout):
            answer = left.pop(0) if len(left) > 1 else left[0]
            if isinstance(answer, Exception):
                raise answer
            return io.BytesIO(json.dumps({"workflow_runs": answer}).encode())

        monkeypatch.setattr(ci_ready, "urlopen", urlopen)
        return pauses

    monkeypatch.setattr(ci_ready.time, "sleep", sleep)
    monkeypatch.setattr(ci_ready.time, "monotonic", lambda: clock[0])
    return says


def test_waiting_ends_when_the_tests_pass(ci_ready, github, capsys):
    pauses = github([], [run(None)], [run(None)], [run("success")])
    assert ci_ready.wait_for_tests(REMOTE, "main", COMMIT) is None
    assert len(pauses) == 3
    said = capsys.readouterr().out.splitlines()
    assert said[0] == "Czekam na testy. Gdy przejdą, aktualizacja ruszy sama."
    assert "jeszcze nie ruszyły" in said[1]
    assert "jeszcze trwają" in said[2]
    assert said[3:] == ["Czekam dalej (2 min)."]


def test_tests_that_already_passed_are_not_waited_for(ci_ready, github, capsys):
    pauses = github([run("success")])
    assert ci_ready.wait_for_tests(REMOTE, "main", COMMIT) is None
    assert pauses == []
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(("conclusion", "reason"), [("failure", "nie przeszły"), ("cancelled", "zostały przerwane")])
def test_waiting_ends_at_once_when_the_tests_fail(ci_ready, github, conclusion, reason):
    pauses = github([run(None)], [run(conclusion)])
    assert reason in ci_ready.wait_for_tests(REMOTE, "main", COMMIT)
    assert len(pauses) == 1


@pytest.mark.parametrize(("runs", "minutes"), [([run(None)], 40), ([], 5)])
def test_waiting_does_not_last_for_ever(ci_ready, github, runs, minutes):
    pauses = github(runs)
    assert f"Minęło {minutes} min" in ci_ready.wait_for_tests(REMOTE, "main", COMMIT)
    assert sum(pauses) == minutes * 60


def test_github_that_goes_silent_is_asked_three_times(ci_ready, github):
    silence = URLError("no network")
    pauses = github([run(None)], silence, silence, [run(None)], silence, silence, [run("success")])
    assert ci_ready.wait_for_tests(REMOTE, "main", COMMIT) is None

    pauses.clear()
    github(silence)
    assert "Nie udało się sprawdzić testów" in ci_ready.wait_for_tests(REMOTE, "main", COMMIT)
    assert len(pauses) == 2


class Vps:
    """A server's clone of a small repository, with stand-ins for docker, the backup and the check of the tests."""

    def __init__(self, folder):
        self.github, self.app, self.bin = folder / "github", folder / "app", folder / "bin"
        self.docker_calls = folder / "docker-calls"
        self.docker_failures = folder / "docker-failures"
        self.env = {
            **os.environ,
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "GRAFIKOMAT_DEPLOY_LOCK_HELD": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            **{f"GIT_{field}": "test@example.com" for field in ("AUTHOR_NAME", "AUTHOR_EMAIL")},
            **{f"GIT_{field}": "test@example.com" for field in ("COMMITTER_NAME", "COMMITTER_EMAIL")},
        }
        self.bin.mkdir()
        # Every call is written down. A call that starts with the words of a line of `docker_failures` ends with
        # that line's code.
        self.script(
            self.bin / "docker",
            f'echo "$@" >> {self.docker_calls}\n'
            f"[ -f {self.docker_failures} ] || exit 0\n"
            f'while read -r code start; do case "$*" in "$start"*) exit "$code" ;; esac; done < {self.docker_failures}',
        )
        (self.github / "deploy").mkdir(parents=True)
        for name in ("update.sh", "update-background.sh"):
            shutil.copy(DEPLOY / name, self.github / "deploy")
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
        """What the server's ci-ready.py ends with: nothing (the tests passed) or why not to deploy."""
        for folder in (self.github, self.app):
            if folder.exists():
                (folder / "deploy" / "ci-ready.py").write_text(
                    f"import sys\nassert sys.argv[1] == '--wait'\nsys.exit({reason!r} or 0)\n"
                )

    def docker_fails(self, **codes):
        """`docker_fails(**{"compose build api": 7})`: such calls of docker end with that code."""
        self.docker_failures.write_text("".join(f"{code} {start}\n" for start, code in codes.items()))

    def docker_called(self):
        return self.docker_calls.read_text().splitlines()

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


def test_tests_that_did_not_pass_stop_the_update_with_a_reason(vps):
    before = vps.git(vps.app, "rev-parse", "HEAD")
    vps.commit(vps.github)
    vps.tests_say("Testy nie przeszły")
    vps.assert_refused(vps.update(), "Testy nie przeszły")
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


@pytest.fixture
def background(vps, tmp_path):
    """Starts update-background.sh like in a terminal and closes that terminal right after the script ends."""
    log = tmp_path / "update.log"
    log.write_text("yesterday\n")
    vps.env["GRAFIKOMAT_UPDATE_LOG"] = str(log)
    vps.script(vps.bin / "flock", "exit 0")
    vps.script(vps.bin / "sleep", "exec /bin/sleep 1")

    def start():
        process = subprocess.Popen(  # noqa: S603
            [vps.app / "deploy" / "update-background.sh"],
            env=vps.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,
        )
        said, _ = process.communicate(timeout=20)
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGHUP)
        return process.returncode, said, log

    return start


def test_the_update_in_the_background_goes_on_after_the_terminal_is_closed(vps, background):
    newest = vps.commit(vps.github)
    (vps.app / "deploy" / "ci-ready.py").write_text(
        "import time\nprint('Czekam na testy.', flush=True)\ntime.sleep(3)\n"
    )
    code, said, log = background()
    assert code == 0
    assert said.startswith("Czekam na testy.")
    assert "Możesz zamknąć terminal" in said
    deployed = vps.app / ".deployed-commit"
    assert not deployed.exists()
    for _ in range(100):
        if deployed.exists() and "compose ps" in vps.docker_calls.read_text():
            break
        time.sleep(0.1)
    assert deployed.read_text().strip() == newest
    assert log.read_text().startswith("yesterday\nCzekam na testy.")


def test_the_update_in_the_background_says_at_once_that_it_was_refused(vps, background):
    vps.commit(vps.github)
    vps.tests_say("Testy nie przeszły")
    code, said, _ = background()
    assert code == 1
    assert "Testy nie przeszły" in said
    assert "Nic nie wdrożono" in said
    assert "yesterday" not in said
    assert "Możesz zamknąć" not in said


def test_a_second_update_in_the_background_does_not_start(vps, background):
    vps.script(vps.bin / "flock", "exit 1")
    vps.commit(vps.github)
    code, said, log = background()
    assert code == 1
    assert "już trwa" in said
    assert log.read_text() == "yesterday\n"
    assert not vps.docker_calls.exists()


def test_the_build_cache_is_cleaned_once_when_the_deploy_ends(vps):
    vps.commit(vps.github)
    result = vps.update()
    assert result.returncode == 0, result.stderr
    assert vps.docker_called().count(CLEANING) == 1
    assert vps.docker_called()[-2:] == ["compose ps", CLEANING]


@pytest.mark.parametrize("step", ["compose build api", "compose run --rm --no-deps -T api python manage.py check"])
def test_a_deploy_that_fails_after_it_began_to_build_still_cleans_the_cache(vps, step):
    vps.commit(vps.github)
    vps.docker_fails(**{step: 7})
    result = vps.update()
    assert result.returncode == 7
    assert vps.docker_called()[-2:] == [step, CLEANING]
    # Nothing else is cleaned: the images of the version that still runs stay.
    assert "image prune -f" not in vps.docker_called()
    assert not (vps.app / ".deployed-commit").exists()


def test_a_failed_health_check_still_cleans_the_cache(vps):
    vps.script(vps.github / "deploy" / "check-health.sh", "exit 3")
    vps.commit(vps.github)
    result = vps.update()
    assert result.returncode == 3
    assert vps.docker_called()[-1] == CLEANING
    assert "image prune -f" not in vps.docker_called()


def test_cleaning_that_fails_does_not_change_how_the_deploy_ended(vps):
    newest = vps.commit(vps.github)
    vps.docker_fails(**{"builder prune": 9})
    result = vps.update()
    assert result.returncode == 0, result.stderr
    assert "The build cache could not be cleaned." in result.stderr
    assert (vps.app / ".deployed-commit").read_text().strip() == newest

    vps.commit(vps.github)
    vps.docker_fails(**{"compose build api": 7, "builder prune": 9})
    result = vps.update()
    assert result.returncode == 7
    assert "The build cache could not be cleaned." in result.stderr


def test_cron_cleans_the_cache_like_a_deploy_and_never_at_the_minute_of_the_automatic_update():
    setup = (DEPLOY / "setup-server.sh").read_text()
    [line] = [line for line in setup.splitlines() if "builder prune" in line]
    lock = re.search(r"\S+\.lock", (DEPLOY / "auto-update.sh").read_text()).group()
    assert f"root flock -n {lock} docker {CLEANING} " in line
    assert f"docker {CLEANING} " in (DEPLOY / "update.sh").read_text()
    # auto-update.sh holds that lock for a moment every fifth minute, and `flock -n` does not wait.
    assert "*/5 * * * * root $APP_DIR/deploy/auto-update.sh" in setup
    assert int(line.split()[0]) % 5
