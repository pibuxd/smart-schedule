#!/bin/sh
# Runs deploy/update.sh in the background, so the terminal (and the computer) can be closed at once: it waits for the
# tests and deploys by itself. Run as root: /opt/grafikomat/deploy/update-background.sh
# What it writes goes to the log of the automatic update.
set -eu

# Inside main() so the whole file is read before it runs: the update may replace this script meanwhile.
main() {
cd "$(dirname "$0")/.."
log="${GRAFIKOMAT_UPDATE_LOG:-/var/log/grafikomat-update.log}"

# A second one would wait for the first and then deploy the same version again. 10 seconds, because auto-update.sh
# takes the lock for a moment every 5 minutes.
flock -w 10 /var/lock/grafikomat-update.lock true || {
  echo "Aktualizacja już trwa albo czeka na testy, więc nie zaczynam drugiej. Podgląd: tail -n 50 $log" >&2
  exit 1
}

touch "$log"
written="$(wc -c < "$log")"
nohup ./deploy/update.sh "$@" >> "$log" 2>&1 < /dev/null &
update=$!

# The first seconds show whether it started: what it waits for, or why it refused.
sleep 5
tail -c "+$((written + 1))" "$log"
case "$(ps -o stat= -p "$update")" in
  "" | Z*)
    wait "$update"
    exit
    ;;
esac
echo
echo "Aktualizacja działa w tle. Możesz zamknąć terminal i komputer."
echo "Wynik: tail -n 50 $log"
}

main "$@"
