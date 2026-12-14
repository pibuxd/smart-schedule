"""Nobody who keeps using Grafikomat is logged out (Piotr, 14.12.2026): on the website, as in the apps, a day of use
moves the end of the session to SESSION_COOKIE_AGE from then (`apps/core/sessions.py`)."""

from datetime import timedelta

import pytest
from django.contrib.sessions.models import Session
from django.utils import timezone

from apps.accounts.models import User
from apps.core.sessions import USED_ON_KEY

pytestmark = pytest.mark.django_db

PHONE = "+48601900200"


def _logged_in(client, settings) -> str:
    client.force_login(User.objects.create_user(PHONE))
    return client.cookies[settings.SESSION_COOKIE_NAME].value


def _last_used(key: str, *, day, ends_at) -> None:
    row = Session.objects.get(session_key=key)
    data = row.get_decoded()
    data[USED_ON_KEY] = day.isoformat()
    Session.objects.filter(pk=row.pk).update(session_data=Session.objects.encode(data), expire_date=ends_at)


def test_using_the_website_on_a_new_day_moves_the_end_of_the_session(client, settings):
    key = _logged_in(client, settings)
    # Logged in almost 60 days ago, last here yesterday: two days left.
    _last_used(key, day=timezone.localdate() - timedelta(days=1), ends_at=timezone.now() + timedelta(days=2))

    response = client.get("/api/me")

    assert response.status_code == 200
    cookie = response.cookies[settings.SESSION_COOKIE_NAME]
    assert cookie.value == key  # same session, the person stays logged in
    assert int(cookie["max-age"]) == settings.SESSION_COOKIE_AGE
    row = Session.objects.get(session_key=key)
    assert row.expire_date > timezone.now() + timedelta(seconds=settings.SESSION_COOKIE_AGE - 60)
    assert row.get_decoded()[USED_ON_KEY] == timezone.localdate().isoformat()


def test_the_session_is_saved_once_a_day(client, settings):
    _logged_in(client, settings)
    assert settings.SESSION_COOKIE_NAME in client.get("/api/me").cookies

    assert settings.SESSION_COOKIE_NAME not in client.get("/api/me").cookies


def test_a_session_left_unused_for_too_long_still_ends(client, settings):
    key = _logged_in(client, settings)
    _last_used(key, day=timezone.localdate() - timedelta(days=61), ends_at=timezone.now() - timedelta(minutes=1))

    assert client.get("/api/me").status_code == 401


def test_a_visitor_who_is_not_logged_in_gets_no_session(client, settings):
    response = client.get("/api/me")

    assert response.status_code == 401
    assert settings.SESSION_COOKIE_NAME not in response.cookies
    assert not Session.objects.exists()
