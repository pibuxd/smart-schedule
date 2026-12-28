"""What is left on the accounts Grafikomat pays from (docs/plan.md section 71): the SMS gateway and OpenRouter."""

import httpx2
import pytest

from apps.accounts.models import User
from apps.support import balances
from tests.conftest import next_phone

pytestmark = pytest.mark.django_db

ACCOUNT = "https://api.szybkisms.pl/rest/account"
CREDITS = "https://openrouter.ai/api/v1/credits"
KEY = "https://openrouter.ai/api/v1/key"
SMS_KEY, MODEL_KEY = "sms-key", "model-key"
SMS_ACCOUNT = {"login": "grafikomat", "name": "Jan Nowak", "credit": 130.44, "subcredit": None, "currency": "PLN"}


@pytest.fixture
def team():
    return User.objects.create_user(next_phone(), first_name="Piotr", is_support=True)


@pytest.fixture
def services(settings, monkeypatch):
    """The two services with their keys set; each address answers `answers[url]`: (status, body) or an exception."""
    settings.SZYBKISMS_TOKEN = SMS_KEY
    settings.SZYBKISMS_SANDBOX = False
    settings.OPENROUTER_API_KEY = MODEL_KEY
    answers = {
        ACCOUNT: (200, SMS_ACCOUNT),
        CREDITS: (200, {"data": {"total_credits": 25, "total_usage": 12.657891}}),
        KEY: (200, {"data": {"limit": None, "limit_remaining": None}}),
    }
    keys = {ACCOUNT: SMS_KEY, CREDITS: MODEL_KEY, KEY: MODEL_KEY}

    def answer(request):
        url = str(request.url)
        assert request.method == "GET"
        assert request.headers["Authorization"] == f"Bearer {keys[url]}"
        found = answers[url]
        if isinstance(found, Exception):
            raise found
        status, body = found
        return httpx2.Response(status, text=body) if isinstance(body, str) else httpx2.Response(status, json=body)

    monkeypatch.setattr(balances, "http_client", lambda: httpx2.Client(transport=httpx2.MockTransport(answer)))
    return answers


def read(api, team) -> dict:
    response = api.login(team).get("/api/support/balances")
    assert response.status_code == 200
    return response.json()


def test_the_team_sees_what_is_left(api, team, services):
    assert read(api, team) == {
        "sms": {"state": "ok", "amount": 130.44, "currency": "PLN", "key_left": None},
        "assistant": {"state": "ok", "amount": 12.34, "currency": "USD", "key_left": None},
    }


def test_only_the_team_sees_it(api, services, make_company):
    assert api.get("/api/support/balances").status_code == 401
    response = api.login(make_company("A")["manager"]).get("/api/support/balances")
    assert response.status_code == 403
    assert response.json()["detail"] == "To jest panel zespołu Grafikomatu."


def test_a_limit_of_the_key_is_shown_next_to_the_balance(api, team, services):
    """The assistant stops when either runs out, so the balance alone would promise too much."""
    services[KEY] = (200, {"data": {"limit": 5, "limit_remaining": 1.239}})
    assistant = read(api, team)["assistant"]
    assert (assistant["amount"], assistant["key_left"]) == (12.34, 1.24)


def test_an_overdrawn_account_is_below_zero(api, team, services):
    services[CREDITS] = (200, {"data": {"total_credits": 10, "total_usage": 10.42}})
    assert read(api, team)["assistant"]["amount"] == -0.42


def test_without_keys_nothing_is_asked(api, team, services, settings):
    settings.SZYBKISMS_TOKEN = ""
    settings.OPENROUTER_API_KEY = ""
    services.clear()
    assert [row["state"] for row in read(api, team).values()] == ["off", "off"]


@pytest.mark.parametrize("status", [401, 403])
def test_a_refused_key_does_not_hide_the_other_balance(api, team, services, status):
    services[CREDITS] = (status, {"error": {"code": status, "message": "No"}})
    found = read(api, team)
    assert found["assistant"] == {"state": "refused", "amount": None, "currency": "USD", "key_left": None}
    assert found["sms"]["amount"] == 130.44


@pytest.mark.parametrize(
    "trouble",
    [
        httpx2.ConnectError("no route"),
        httpx2.ReadTimeout("slow"),
        (500, {"title": "Internal"}),
        (200, "<html>przerwa techniczna</html>"),
        (200, {"unexpected": 1}),
        (200, []),
        (200, {"credit": None}),
    ],
    ids=["no connection", "timeout", "server error", "not json", "other fields", "a list", "no amount"],
)
def test_a_service_that_does_not_answer_does_not_hide_the_other(api, team, services, trouble):
    services[ACCOUNT] = trouble
    found = read(api, team)
    assert found["sms"] == {"state": "failed", "amount": None, "currency": "PLN", "key_left": None}
    assert found["assistant"]["amount"] == 12.34


def test_the_sandbox_is_asked_about_its_own_account(api, team, services, settings, monkeypatch):
    settings.SZYBKISMS_SANDBOX = True
    asked = []

    def answer(request):
        asked.append(str(request.url))
        return httpx2.Response(500)

    monkeypatch.setattr(balances, "http_client", lambda: httpx2.Client(transport=httpx2.MockTransport(answer)))
    read(api, team)
    assert "https://api.szybkisms.pl/rest-sandbox/account" in asked
