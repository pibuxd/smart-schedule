#!/bin/sh
# Run from the repository after the API is ready inside the container.
set -eu
site="$(docker compose exec -T caddy printenv SITE_ADDRESS)"
site="${site%%,*}"
curl --fail --silent --show-error --retry 6 --retry-all-errors --max-time 10 "https://$site/api/health" >/dev/null
docker compose exec -T api python manage.py check_queues
