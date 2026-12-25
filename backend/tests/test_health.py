import pytest


@pytest.mark.django_db
def test_health_reports_ok_with_database(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_api_docs_are_not_public_outside_development(client):
    # Tests run like production (DEBUG off): the schema is exported by a command, not served to anyone.
    assert client.get("/api/openapi.json").status_code == 404
    assert client.get("/api/docs").status_code == 404


def test_openapi_schema_can_be_exported():
    from config.api import api

    assert api.get_openapi_schema()["info"]["title"] == "Grafikomat API"


@pytest.mark.django_db
def test_data_the_api_cannot_take_gets_a_sentence_not_an_error_500(api, make_company, settings):
    company = make_company("A")
    api.login(company["manager"])

    for answer in (
        api.patch("/api/me", {"first_name": "An\0na"}),
        api.get("/api/me/notifications?company_id=a%00b"),
        api.post("/api/auth/request-code", {"phone": "\0"}),
    ):
        assert answer.status_code == 400 and "niedozwolony znak" in answer.json()["detail"]
    # The six characters themselves are ordinary text.
    assert api.patch("/api/me", {"first_name": "Ania \\u0000"}).status_code == 200

    settings.DATA_UPLOAD_MAX_MEMORY_SIZE = 1000
    too_much = api.patch("/api/me", {"first_name": "A" * 2000})
    assert too_much.status_code == 413 and "za dużo danych" in too_much.json()["detail"]
