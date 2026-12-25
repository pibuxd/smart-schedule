from django.conf import settings
from ninja import NinjaAPI
from ninja.errors import AuthenticationError
from ninja.security import django_auth

from apps.accounts.api import router as accounts_router
from apps.assistant.api import router as assistant_router
from apps.availability.api import router as availability_router
from apps.billing.api import router as billing_router
from apps.core.api import router as core_router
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
api.add_router("/", pay_router)
api.add_router("/", support_router)


@api.exception_handler(AuthenticationError)
def not_logged_in(request, exc):
    return api.create_response(request, {"detail": "Zaloguj się."}, status=401)
