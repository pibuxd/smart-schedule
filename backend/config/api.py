import json

from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from ninja import NinjaAPI
from ninja.errors import AuthenticationError, HttpError
from ninja.parser import Parser
from ninja.security import django_auth

from apps.accounts.api import router as accounts_router
from apps.assistant.api import router as assistant_router
from apps.availability.api import router as availability_router
from apps.billing.api import router as billing_router
from apps.core.api import router as core_router
from apps.deletions.api import router as deletions_router
from apps.history.api import router as history_router
from apps.leave.api import router as leave_router
from apps.marketplace.api import router as marketplace_router
from apps.notifications.api import router as notifications_router
from apps.pay.api import router as pay_router
from apps.reports.api import router as reports_router
from apps.rules.api import router as rules_router
from apps.scheduling.api import router as scheduling_router
from apps.staffing.api import router as staffing_router
from apps.support.api import router as support_router
from apps.tenancy.api import router as tenancy_router
from apps.worktime.api import router as worktime_router


class CleanTextParser(Parser):
    """Refuses text with a NUL character: PostgreSQL cannot store it, so it would end as an error 500."""

    def parse_body(self, request):
        data = json.loads(request.body)
        if b"\\u0000" in request.body and _has_nul(data):
            raise HttpError(400, NUL_TEXT)
        return data

    def parse_querydict(self, data, list_fields, request):
        result = super().parse_querydict(data, list_fields, request)
        if _has_nul(result):
            raise HttpError(400, NUL_TEXT)
        return result


NUL_TEXT = "W tekście jest niedozwolony znak. Usuń go i spróbuj jeszcze raz."


def _has_nul(value) -> bool:
    if isinstance(value, str):
        return "\0" in value
    if isinstance(value, dict):
        return any(_has_nul(part) for item in value.items() for part in item)
    return isinstance(value, list) and any(_has_nul(item) for item in value)


class GrafikomatAPI(NinjaAPI):
    def get_openapi_operation_id(self, operation) -> str:
        # Short, stable ids so the generated frontend client reads well (e.g. `useHealth`).
        return operation.view_func.__name__


# Every endpoint needs a logged-in session (with a CSRF check on unsafe methods) unless it says `auth=None`.
# The interactive docs and the schema are served only in development; the frontend reads the committed openapi.json.
api = GrafikomatAPI(
    title="Grafikomat API",
    version="0.1.0",
    urls_namespace="api",
    auth=django_auth,
    parser=CleanTextParser(),
    docs_url="/docs" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
)
api.add_router("/", core_router)
api.add_router("/", accounts_router)
api.add_router("/", tenancy_router)
api.add_router("/", billing_router)
api.add_router("/", scheduling_router)
api.add_router("/", availability_router)
api.add_router("/", staffing_router)
api.add_router("/", rules_router)
api.add_router("/", reports_router)
api.add_router("/", marketplace_router)
api.add_router("/", notifications_router)
api.add_router("/", assistant_router)
api.add_router("/", worktime_router)
api.add_router("/", leave_router)
api.add_router("/", pay_router)
api.add_router("/", deletions_router)
api.add_router("/", history_router)
api.add_router("/", support_router)


@api.exception_handler(AuthenticationError)
def not_logged_in(request, exc):
    return api.create_response(request, {"detail": "Zaloguj się."}, status=401)


@api.exception_handler(HttpError)
def http_error(request, exc):
    # Ninja wraps whatever the parser raises into its own English "Cannot parse request body".
    if str(exc).startswith("Cannot parse request body") and isinstance(exc.__cause__, HttpError):
        exc = exc.__cause__
    return api.create_response(request, {"detail": str(exc)}, status=exc.status_code)


@api.exception_handler(RequestDataTooBig)
def too_much_data(request, exc):
    detail = "To za dużo danych naraz. Podziel je na mniejsze części."
    return api.create_response(request, {"detail": detail}, status=413)
