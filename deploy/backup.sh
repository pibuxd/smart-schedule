#!/bin/sh
# Daily database backup on the VPS: a compressed dump in BACKUP_DIR, older than KEEP_DAYS removed.
# Run from cron as the user that owns the repository (docs/deploy.md):
#   15 3 * * * /opt/grafikomat/deploy/backup.sh >> /var/log/grafikomat-backup.log 2>&1
set -eu

cd "$(dirname "$0")/.."
BACKUP_DIR="${BACKUP_DIR:-/var/backups/grafikomat}"
KEEP_DAYS="${KEEP_DAYS:-14}"

umask 077
mkdir -p "$BACKUP_DIR"
exec 8>"$BACKUP_DIR/.backup.lock"
flock 8
temp_dir="$(mktemp -d "$BACKUP_DIR/.backup-XXXXXXXX")"
trap 'rm -rf "$temp_dir"' EXIT
trap 'exit 1' HUP INT TERM
target="$BACKUP_DIR/grafikomat-$(date +%Y%m%d-%H%M%S)-${temp_dir##*-}.sql.gz"

docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner' > "$temp_dir/dump"
[ -s "$temp_dir/dump" ] || { echo "The dump is empty." >&2; exit 1; }
gzip -c "$temp_dir/dump" > "$temp_dir/dump.gz"
gzip -t "$temp_dir/dump.gz"
mv "$temp_dir/dump.gz" "$target"

find "$BACKUP_DIR" -name 'grafikomat-*.sql.gz' -mtime +"$KEEP_DAYS" -delete
find "$BACKUP_DIR" -name '*.part' -mtime +1 -delete
echo "$(date -Iseconds) backup saved: $target"
