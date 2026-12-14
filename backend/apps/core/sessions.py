"""Keeping a session alive while it is used, on the website and in the apps (Piotr, 14.12.2026: no automatic logout).

Django counts `SESSION_COOKIE_AGE` from the last time a session was saved, and it saves a session only when its data
changes. So the first request of a logged-in person on a new day writes that day into the session: `SessionMiddleware`
then saves it with its end moved to `SESSION_COOKIE_AGE` from now and sends a browser the cookie again with the new
expiry (the apps keep their key, which does not change). Whoever opens Grafikomat at least once in that time is never
logged out, at the cost of one write a day per session instead of one per request (`SESSION_SAVE_EVERY_REQUEST`).
"""

from django.http import HttpRequest
from django.utils import timezone

USED_ON_KEY = "grafikomat_used_on"


class KeepSessionAliveMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest):
        return self.get_response(request)

    def process_view(self, request: HttpRequest, view_func, view_args, view_kwargs):
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return None
        today = timezone.localdate().isoformat()
        if request.session.get(USED_ON_KEY) != today:
            request.session[USED_ON_KEY] = today
        return None
