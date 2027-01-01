#!/bin/sh
# Deploys the newest code from GitHub on the VPS: waits for its tests, then backup, pull, rebuild, restart.
# Migrations run when the api container starts. Run as root: /opt/grafikomat/deploy/update.sh
set -eu

# Says in Polish, for the person at the terminal, why nothing was deployed.
refuse() {
  echo "$1" >&2
  echo "Nic nie wdrożono, działa dotychczasowa wersja." >&2
  exit 1
}

# At most 3 GB of build cache besides the layers of the current images; the longest unused go first. A limit by age
# was not enough: with frequent deploys nothing got old and the cache took 8 GB of a 20 GB disk (31.12.2026).
# Only the build cache: images, containers and volumes stay. For builds made outside this script cron runs the same
# command once a day (/etc/cron.d/grafikomat-build-cache, written by deploy/setup-server.sh).
clean_build_cache() {
  docker builder prune -f --max-used-space 3gb >/dev/null || echo "The build cache could not be cleaned." >&2
}

# Inside main() so the whole file is read before it runs: `git pull` may replace this script mid-run.
main() {
cd "$(dirname "$0")/.."
if [ "${GRAFIKOMAT_DEPLOY_LOCK_HELD:-0}" != 1 ]; then
  exec 9>/var/lock/grafikomat-update.lock
  flock -n 9 || { echo "Trwa inna aktualizacja, czekam, aż się skończy." >&2; flock 9; }
fi
branch="$(git rev-parse --abbrev-ref HEAD)"
git fetch --quiet origin "$branch"
revision="${1:-$(git rev-parse "origin/$branch")}"
git merge-base --is-ancestor HEAD "$revision" ||
  refuse "Wersja $(printf %.7s "$revision") nie jest nowsza od tej na serwerze ($(git rev-parse --short=7 HEAD)): jest starsza albo na serwerze są commity, których nie ma na GitHubie."
git merge-base --is-ancestor "$revision" "origin/$branch" ||
  refuse "Wersji $(printf %.7s "$revision") nie ma na gałęzi $branch na GitHubie."
# Tests that still run are waited for, under the lock, so nothing else deploys meanwhile. Failed tests, or GitHub that
# does not answer, end it here.
python3 deploy/ci-ready.py --wait "$(git remote get-url origin)" "$branch" "$revision" ||
  refuse "Gdy testy będą zielone, uruchom ten skrypt jeszcze raz."
GRAFIKOMAT_OFFSITE=0 ./deploy/backup.sh
git merge --ff-only "$revision"
# From the first build on, the build cache is cleaned when this script ends, however it ends: a deploy that failed
# after building used to leave its layers behind. The exit code stays the one the script ended with, also when the
# cleaning itself fails.
trap 'code=$?; clean_build_cache || true; exit "$code"' EXIT
# One build at a time keeps memory use down on the small server, which still runs the old version meanwhile: the
# backend first (the workers' images then come from its cache), then the website.
docker compose build api
docker compose build
# Validate the new production settings while the old containers still serve traffic.
docker compose run --rm --no-deps -T api python manage.py check
# The API first, with the old Caddy still running: it shows the website and lets requests wait for the new API
# (`lb_try_duration` in deploy/Caddyfile). The workers stop before that, so old code never meets the new tables.
docker compose stop worker assistant solver
docker compose up -d api || echo "Starting the API failed; checking whether it answers anyway." >&2

# The update counts only when the API answers again. Right after a build the small server may need minutes
# (14.12.2026: over 2), and `up` would give up on the other containers, so they start only after this wait.
tries=0
until docker compose exec -T api python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')" >/dev/null 2>&1; do
  tries=$((tries + 1))
  if [ "$tries" -gt 180 ]; then
    echo "The API did not come back after the update. Check: docker compose logs api" >&2
    exit 1
  fi
  sleep 2
done
docker compose up -d --remove-orphans

sh deploy/check-health.sh

docker image prune -f >/dev/null
# Remember what is running, for deploy/auto-update.sh.
git rev-parse HEAD > .deployed-commit
docker compose ps
}

main "$@"
