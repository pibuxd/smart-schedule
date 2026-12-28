"""Exit successfully only for a successful CI build on the exact branch and commit; otherwise say why, in Polish."""

import json
import re
import sys
from urllib.parse import urlencode
from urllib.request import urlopen


def obstacle(remote, branch, commit):
    """Why this version must not be deployed yet, as one sentence. None = its tests passed."""
    match = re.fullmatch(
        r"(?:https://github\.com/|git@github\.com:)([\w.-]+/[\w.-]+?)(?:\.git)?/?",
        remote,
    )
    if not match:
        # The address itself stays out of the message: it may hold a token.
        return "Nie da się sprawdzić testów: git remote get-url origin nie jest zwykłym adresem GitHuba."
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        return f"Podaj pełny numer wersji (40 znaków), a nie {commit}."
    query = urlencode({"head_sha": commit, "branch": branch, "per_page": 100})
    url = (
        f"https://api.github.com/repos/{match[1]}/actions/workflows/ci.yml/runs?{query}"
    )
    try:
        with urlopen(url, timeout=15) as response:
            runs = json.load(response)["workflow_runs"]
    except OSError as error:  # no network, a timeout or a refusal (HTTPError)
        return f"Nie udało się sprawdzić testów na GitHubie ({error})."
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
        return f"{tests} jeszcze nie ruszyły."
    if latest["conclusion"] == "success":
        return None
    if latest["conclusion"] is None:
        return f"{tests} jeszcze trwają (zwykle kilka minut): {latest['html_url']}"
    if latest["conclusion"] == "cancelled":
        return f"{tests} zostały przerwane: {latest['html_url']}"
    return f"{tests} nie przeszły: {latest['html_url']}"


if __name__ == "__main__":
    sys.exit(obstacle(*sys.argv[1:]))
