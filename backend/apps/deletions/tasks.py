"""The hourly clean-up of what was deleted more than a day ago."""

import logging

from procrastinate.contrib.django import app

from apps.deletions.services import empty_old

logger = logging.getLogger(__name__)


@app.periodic(cron="7 * * * *")
@app.task(queue="default", name="deletions.empty_old_deletions")
def empty_old_deletions(timestamp: int) -> int:
    """After 24 hours a deleted thing cannot come back, so its copy goes for good. `restore` checks the time itself:
    a late run never makes anything restorable for longer."""
    emptied = empty_old()
    logger.info("emptied %s old deletions", emptied)
    return emptied
