#!/bin/sh
# Daily database backup on the VPS: a compressed dump in BACKUP_DIR, removed before it is KEEP_DAYS old. With the
# BACKUP_* settings in .env an encrypted copy also goes to Cloudflare R2, which deletes it by itself.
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

setting() { sed -n "s/^$1=//p" .env 2>/dev/null | head -n 1; }

# DEPLOY_ALERT_URL in .env (the same as in deploy/auto-update.sh) gets a message when a backup fails.
problem="Kopia bazy nie udała się."
finish() {
  code=$?
  rm -rf "$temp_dir"
  [ "$code" -eq 0 ] && exit 0
  echo "$(date -Iseconds) BACKUP FAILED" >&2
  url="$(setting DEPLOY_ALERT_URL)"
  [ -z "$url" ] || curl -fsS --max-time 15 -H "Title: Grafikomat" \
    -d "$problem Sprawdź serwer: tail -n 20 /var/log/grafikomat-backup.log" "$url" >/dev/null 2>&1 ||
    echo "The alert could not be sent." >&2
  exit "$code"
}
trap finish EXIT
trap 'exit 1' HUP INT TERM
target="$BACKUP_DIR/grafikomat-$(date +%Y%m%d-%H%M%S)-${temp_dir##*-}.sql.gz"

docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner' > "$temp_dir/dump"
[ -s "$temp_dir/dump" ] || { echo "The dump is empty." >&2; exit 1; }
gzip -c "$temp_dir/dump" > "$temp_dir/dump.gz"
gzip -t "$temp_dir/dump.gz"
mv "$temp_dir/dump.gz" "$target"

# `-mtime +12` = 13 full days or more: with one run a day no file gets older than the 14 days the privacy policy gives.
find "$BACKUP_DIR" -name 'grafikomat-*.sql.gz' -mtime +"$((KEEP_DAYS - 2))" -delete
find "$BACKUP_DIR" -name '*.part' -mtime +1 -delete
echo "$(date -Iseconds) backup saved: $target"

# The copy outside the server. deploy/update.sh skips it (GRAFIKOMAT_OFFSITE=0): a deploy must not wait for it.
[ "${GRAFIKOMAT_OFFSITE:-1}" = 1 ] || exit 0
recipient="$(setting BACKUP_AGE_RECIPIENT)"
bucket="$(setting BACKUP_R2_URL)"
key_id="$(setting BACKUP_R2_KEY_ID)"
secret="$(setting BACKUP_R2_SECRET)"
if [ -z "$recipient$bucket$key_id$secret" ]; then
  echo "No copy outside the server: BACKUP_* in .env are empty (docs/deploy.md)."
  exit 0
fi
problem="Kopia bazy jest na serwerze, ale nie trafiła do Cloudflare R2."
flock -u 8
[ -n "$bucket" ] && [ -n "$key_id" ] && [ -n "$secret" ] || { echo "Some BACKUP_R2_* in .env are empty." >&2; exit 1; }
case "$recipient" in
  age1*) ;;
  *) echo "BACKUP_AGE_RECIPIENT must be the public key (age1...)." >&2; exit 1 ;;
esac
command -v age >/dev/null || { echo "age is missing: apt-get install -y age" >&2; exit 1; }
age -r "$recipient" -o "$temp_dir/dump.age" "$target"
# The key goes in through standard input, so it is not in the list of processes. R2 refuses a file that does not match
# its Content-MD5.
printf 'user = "%s:%s"\n' "$key_id" "$secret" |
  curl -K - -sS --fail-with-body --aws-sigv4 "aws:amz:auto:s3" --connect-timeout 30 --max-time 1800 \
    --retry 5 --retry-all-errors -H "Content-MD5: $(openssl md5 -binary "$temp_dir/dump.age" | openssl base64)" \
    -T "$temp_dir/dump.age" "${bucket%/}/$(basename "$target").age"
echo "$(date -Iseconds) copied to Cloudflare R2: $(basename "$target").age"
