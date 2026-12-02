"""Exit successfully only for a successful CI build on the exact branch and commit."""

import json
import re
import sys
from urllib.parse import urlencode
from urllib.request import urlopen


def ready(remote, branch, commit):
    match = re.fullmatch(
        r"(?:https://github\.com/|git@github\.com:)([\w.-]+/[\w.-]+?)(?:\.git)?/?",
        remote,
    )
    if not match or not re.fullmatch(r"[a-f0-9]{40}", commit):
        return False
    query = urlencode({"head_sha": commit, "branch": branch, "per_page": 100})
    url = (
        f"https://api.github.com/repos/{match[1]}/actions/workflows/ci.yml/runs?{query}"
    )
    with urlopen(url, timeout=15) as response:
        runs = json.load(response)["workflow_runs"]
    eligible = (
        run
        for run in runs
        if run["head_sha"] == commit
        and run["head_branch"] == branch
        and run["event"] in {"push", "workflow_dispatch"}
    )
    latest = max(eligible, key=lambda run: run["run_number"], default=None)
    return bool(latest and latest["conclusion"] == "success")


if __name__ == "__main__":
    sys.exit(0 if ready(*sys.argv[1:]) else 1)
