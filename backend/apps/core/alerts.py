"""Short messages to the person who runs Grafikomat about something only they can fix (Piotr, 25.12.2026).

They go to `DEPLOY_ALERT_URL`, the address that also hears about failed updates and backups (docs/deploy.md): an HTTP
POST with plain text, as ntfy takes it. No names, phone numbers or keys belong in them.
"""

import logging
import time

import httpx2
from django.conf import settings

logger = logging.getLogger(__name__)

TIMEOUT_S = 5
# The same trouble is reported again after this long, not with every message to the assistant.
REPEAT_AFTER_S = 6 * 3600
# An address that does not answer is not tried with every message either.
TRY_AGAIN_AFTER_S = 600
_quiet_until: dict[str, float] = {}  # per process: after a restart the trouble may be reported once more


def alert(topic: str, text: str) -> bool:
    """Send `text` unless `topic` was reported lately. Never raises: the work that failed goes on without it."""
    url, now = settings.DEPLOY_ALERT_URL, time.monotonic()
    if not url or now < _quiet_until.get(topic, now):
        return False
    try:
        httpx2.post(url, content=text.encode(), headers={"Title": "Grafikomat"}, timeout=TIMEOUT_S).raise_for_status()
    except (httpx2.HTTPError, httpx2.InvalidURL) as exc:
        logger.error("the alert about %s could not be sent: %s", topic, type(exc).__name__)  # the address is private
        _quiet_until[topic] = now + TRY_AGAIN_AFTER_S
        return False
    _quiet_until[topic] = now + REPEAT_AFTER_S
    return True
