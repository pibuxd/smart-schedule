"""Background jobs of the assistant (queue `assistant`): calls to the model never run inside an HTTP request."""

import logging

from procrastinate.contrib.django import app

from apps.assistant import retention, services

logger = logging.getLogger(__name__)


@app.task(queue="assistant", name="assistant.interpret_text_request")
def interpret_text_request(request_id: str, text: str | None = None, written_at: str | None = None) -> str:
    status = services.interpret_request(request_id, text, written_at=written_at)
    logger.info("text request %s: %s", request_id, status)
    return status


@app.task(queue="assistant", name="assistant.plan_assistant_command")
def plan_assistant_command(command_id: str) -> str:
    status = services.run_command(command_id)
    logger.info("assistant command %s: %s", command_id, status)
    return status


@app.periodic(cron="*/10 * * * *")
@app.task(queue="default", name="assistant.fail_stale_messages")
def fail_stale_messages(timestamp: int) -> int:
    """Messages whose job was lost (worker down, deploy) never stay "being read": see `services.fail_stale_messages`."""
    count = services.fail_stale_messages()
    if count:
        logger.warning("assistant: %s stale messages failed", count)
    return count


@app.periodic(cron="47 3 * * *")
@app.task(queue="default", name="assistant.delete_old_messages")
def delete_old_messages(timestamp: int) -> int:
    """Chats are kept for 180 days, the model's own answers for 30: see `retention`."""
    managers, employees = retention.delete_old_messages()
    answers = retention.forget_model_answers()
    logger.info("assistant: deleted %s + %s old messages, forgot %s answers", managers, employees, answers)
    return managers + employees
