"""Exit successfully only for a successful CI build on the exact branch and commit; otherwise say why, in Polish.

With `--wait` first: tests that have not finished are waited for; anything else ends it at once.
"""

import json
import re
import sys
import time
from http.client import HTTPException
from urllib.parse import urlencode
from urllib.request import urlopen

# What `check` found out.
PASSED, RUNNING, NOT_STARTED, NO_ANSWER, REFUSED = range(5)

# Seconds between two questions to GitHub: without a login it answers 60 an hour.
PAUSE = 60
# How long `--wait` lasts at most. The tests take about 9 minutes; on a branch other than main they start only by hand.
LONGEST = {RUNNING: 40 * 60, NOT_STARTED: 5 * 60}
# So many times in a row GitHub may leave a question without an answer.
NO_ANSWERS = 3


def obstacle(remote, branch, commit):
    """Why this version must not be deployed yet, as one sentence. None = its tests passed."""
    return check(remote, branch, commit)[1]


def wait_for_tests(remote, branch, commit):
    """Like `obstacle`, but asks again while the tests have not finished."""
    began = time.monotonic()
    said = None
    unanswered = 0
    while True:
        found, reason = check(remote, branch, commit)
        minutes = round((time.monotonic() - began) / 60)
        unanswered = unanswered + 1 if found == NO_ANSWER else 0
        if found in (PASSED, REFUSED) or unanswered == NO_ANSWERS:
            return reason
        if found in LONGEST and minutes * 60 >= LONGEST[found]:
            return f"{reason}\nMinęło {minutes} min, nie czekam dłużej."
        if said is None:
            print("Czekam na testy. Gdy przejdą, aktualizacja ruszy sama.", flush=True)
        print(
            reason if reason != said else f"Czekam dalej ({minutes} min).", flush=True
        )
        said = reason
        time.sleep(PAUSE)


def check(remote, branch, commit):
    """What GitHub says about the tests of this version, and the sentence for the person (None = they passed)."""
    match = re.fullmatch(
        r"(?:https://github\.com/|git@github\.com:)([\w.-]+/[\w.-]+?)(?:\.git)?/?",
        remote,
    )
    if not match:
        # The address itself stays out of the message: it may hold a token.
        return (
            REFUSED,
            "Nie da się sprawdzić testów: git remote get-url origin nie jest zwykłym adresem GitHuba.",
        )
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        return REFUSED, f"Podaj pełny numer wersji (40 znaków), a nie {commit}."
    query = urlencode({"head_sha": commit, "branch": branch, "per_page": 100})
    url = (
        f"https://api.github.com/repos/{match[1]}/actions/workflows/ci.yml/runs?{query}"
    )
    try:
        with urlopen(url, timeout=15) as response:
            runs = json.load(response)["workflow_runs"]
    # No network, a timeout or a refusal (HTTPError); the other two are half an answer.
    except (OSError, HTTPException, ValueError) as error:
        return NO_ANSWER, f"Nie udało się sprawdzić testów na GitHubie ({error})."
    eligible = (
        run
        for run in runs
        if run["head_sha"] == commit
        and run["head_branch"] == branch
        and run["event"] in {"push", "workflow_dispatch"}
    )
    latest = max(eligible, key=lambda run: run["run_number"], default=None)
    tests = f"Testy wersji {commit[:7]} na GitHubie"
    if latest is None:
        return NOT_STARTED, f"{tests} jeszcze nie ruszyły."
    if latest["conclusion"] == "success":
        return PASSED, None
    if latest["conclusion"] is None:
        return (
            RUNNING,
            f"{tests} jeszcze trwają (zwykle kilka minut): {latest['html_url']}",
        )
    if latest["conclusion"] == "cancelled":
        return REFUSED, f"{tests} zostały przerwane: {latest['html_url']}"
    return REFUSED, f"{tests} nie przeszły: {latest['html_url']}"


if __name__ == "__main__":
    arguments = sys.argv[1:]
    answer = obstacle
    if arguments[:1] == ["--wait"]:
        answer, arguments = wait_for_tests, arguments[1:]
    try:
        sys.exit(answer(*arguments))
    except KeyboardInterrupt:
        sys.exit("Przerwano czekanie na testy.")
