"""The Grafikomat team's panel ("Panel zespołu", docs/plan.md section 62): every company, how far its setup has got,
and its access. Only for accounts with `User.is_support`; the reads across companies live in `overview.py`, what is
left on the SMS and OpenRouter accounts in `balances.py`."""

from datetime import date
from uuid import UUID

from django.db import transaction
from ninja import Field, Router, Schema
from ninja.errors import HttpError

from apps.billing.services import AccessRejected, set_access
from apps.core.schemas import ErrorOut
from apps.support import balances, overview
from apps.support.balances import BalancesOut
from apps.support.overview import AccessOut, SupportCompanyDetailOut, SupportCompanyOut

router = Router(tags=["support"])


class AccessIn(Schema):
    # The last day of access (the whole day counts).
    until: date
    note: str = Field("", max_length=200)


def require_support(request) -> None:
    if not request.user.is_support:
        raise HttpError(403, "To jest panel zespołu Grafikomatu.")


@router.get("/support/balances", response={200: BalancesOut, 403: ErrorOut})
def support_balances(request):
    """What is left on the SMS gateway's account and on OpenRouter, read from them now."""
    require_support(request)
    return balances.all_balances()


@router.get("/support/companies", response={200: list[SupportCompanyOut], 403: ErrorOut})
def support_companies(request):
    """Every company, with what its setup still lacks and its access."""
    require_support(request)
    return overview.all_companies()


@router.get("/support/companies/{company_id}", response={200: SupportCompanyDetailOut, 403: ErrorOut, 404: ErrorOut})
def support_company(request, company_id: UUID):
    """One company's setup, location by location, and who set its access when."""
    require_support(request)
    return overview.company_detail(overview.find_company(company_id))


@router.post(
    "/support/companies/{company_id}/access",
    response={200: AccessOut, 400: ErrorOut, 403: ErrorOut, 404: ErrorOut},
)
def set_company_access(request, company_id: UUID, payload: AccessIn):
    """Set the last day of a company's access, without a code (also when it has expired or never started)."""
    require_support(request)
    company = overview.find_company(company_id)
    try:
        with transaction.atomic():
            set_access(company, request.user, payload.until, payload.note)
    except AccessRejected as exc:
        raise HttpError(400, str(exc)) from exc
    return overview.company_rows([company])[0].access
