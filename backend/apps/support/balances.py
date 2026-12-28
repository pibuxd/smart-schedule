"""What is left on the two accounts Grafikomat pays from (docs/plan.md section 71): the szybkisms.pl gateway, which
sends the login codes, and OpenRouter, which the assistant runs on.

Read at the moment the team looks. Each service answers for itself: one that
is down or refuses the key does not hide the other. Only the amounts leave this module, never the account's name.
"""

import logging
from typing import Literal

import httpx2
from django.conf import settings
from ninja import Schema

from apps.accounts.sms import gateway_url
from apps.assistant.llm import OPENROUTER_URL

logger = logging.getLogger(__name__)

TIMEOUT_S = 5


class BalanceOut(Schema):
    # ok: `amount` is known; off: the server has no key; refused: the service does not show the balance to this key;
    # failed: no answer, or one that cannot be read.
    state: Literal["ok", "off", "refused", "failed"]
    amount: float | None = None
    currency: str


class BalancesOut(Schema):
    sms: BalanceOut
    assistant: BalanceOut


class Refused(Exception):
    """The service does not accept the key, or does not show the balance to it."""


def http_client() -> httpx2.Client:
    """Tests replace this function."""
    return httpx2.Client(timeout=TIMEOUT_S)


def _get(url: str, token: str) -> dict:
    with http_client() as client:
        response = client.get(url, headers={"Authorization": f"Bearer {token}"})
    if response.status_code in (401, 403):
        raise Refused(f"status {response.status_code}")
    response.raise_for_status()
    return response.json()


def _money(value: float) -> float:
    return round(value, 2) + 0.0  # + 0.0: never "-0,00"


def _sms(token: str) -> BalanceOut:
    account = _get(f"{gateway_url()}/account", token)
    return BalanceOut(state="ok", amount=_money(account["credit"]), currency=account["currency"])


def _assistant(token: str) -> BalanceOut:
    credits = _get(f"{OPENROUTER_URL}/credits", token)["data"]
    return BalanceOut(state="ok", amount=_money(credits["total_credits"] - credits["total_usage"]), currency="USD")


def _ask(service: str, read, token: str, currency: str) -> BalanceOut:
    if not token:
        return BalanceOut(state="off", currency=currency)
    try:
        return read(token)
    except Refused as exc:
        logger.warning("balance of %s refused: %s", service, exc)
        return BalanceOut(state="refused", currency=currency)
    except (httpx2.HTTPError, ValueError, KeyError, TypeError) as exc:
        logger.warning("balance of %s not read: %s: %s", service, type(exc).__name__, exc)
        return BalanceOut(state="failed", currency=currency)


def all_balances() -> BalancesOut:
    return BalancesOut(
        sms=_ask("szybkisms.pl", _sms, settings.SZYBKISMS_TOKEN, "PLN"),
        # OpenRouter may refuse the balance to a key that runs models, so there is a key that only reads it.
        assistant=_ask("OpenRouter", _assistant, settings.OPENROUTER_BALANCE_KEY or settings.OPENROUTER_API_KEY, "USD"),
    )
