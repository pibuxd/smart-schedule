"""Login with an SMS code, logout and the logged-in person's own data."""

from typing import Literal
from uuid import UUID

from django.contrib.auth import login as django_login
from django.contrib.auth import logout as django_logout
from django.core.exceptions import ValidationError
from django.middleware.csrf import get_token
from ninja import Field, Router, Schema
from ninja.errors import HttpError
from ninja.responses import Status

from apps.accounts import deletion
from apps.accounts.login import request_login_code, verify_login_code
from apps.accounts.models import normalize_bank_account
from apps.billing.services import subscription_state
from apps.core.http import client_ip, require_csrf
from apps.core.schemas import ErrorOut
from apps.notifications import push
from apps.tenancy.data_agreement import accepted_companies
from apps.tenancy.models import Company, Invitation, InvitationStatus, Membership, Role

router = Router(tags=["auth"])


class RequestCodeIn(Schema):
    phone: str = Field(max_length=32)
    # "register" is used by the "załóż firmę" screen: a new manager has no account and no invitation yet.
    purpose: Literal["login", "register"] = "login"


class RequestCodeOut(Schema):
    phone: str
    expires_in_s: int
    resend_after_s: int


class VerifyCodeIn(Schema):
    phone: str = Field(max_length=32)
    code: str = Field(max_length=16)


class MyCompanyOut(Schema):
    id: UUID
    name: str
    role: Literal["owner", "manager", "employee"]
    read_only: bool
    # Works shifts in this company (has an active employee profile): only then "Mój grafik" makes sense.
    works_shifts: bool = False
    # Here as the Grafikomat team: an owner nobody in the company sees (docs/plan.md, section 58).
    support: bool = False
    # I own this company and nobody has accepted the current data processing agreement for it (section 64).
    agreement_needed: bool = False


class MeOut(Schema):
    id: UUID
    phone: str
    first_name: str
    last_name: str
    # My account number for pay transfers, as I wrote it (any bank), "" when not given.
    bank_account: str = ""
    companies: list[MyCompanyOut]
    pending_invitations: int
    # A Grafikomat team account: every company is in `companies`, and it may invite an owner.
    support: bool = False


class MeIn(Schema):
    # Only what is sent changes.
    first_name: str | None = Field(None, min_length=1, max_length=80)
    last_name: str | None = Field(None, min_length=1, max_length=120)
    # Spaces, dashes and "PL" are fine; "" removes the number.
    bank_account: str | None = Field(None, max_length=200)


def _works_shifts(membership) -> bool:
    try:
        return membership.employee_profile.is_active
    except Membership.employee_profile.RelatedObjectDoesNotExist:
        return False


def _removed(membership) -> bool:
    """A plain employee removed from the company by a manager (kept only for the schedule history)."""
    profile = getattr(membership, "employee_profile", None)
    return membership.role == Role.EMPLOYEE and profile is not None and profile.removed_at is not None


def _my_companies(user) -> list[MyCompanyOut]:
    """The companies the person can open. The team's account opens every company: as a hidden owner where it is
    not an ordinary member."""
    memberships = Membership.objects.filter(user=user)  # tenant-ok: the person's own memberships
    memberships = memberships.select_related("company", "employee_profile").order_by("company__name")
    owned = {m.company_id for m in memberships if m.role == Role.OWNER and not m.hidden}
    unsigned = owned - accepted_companies(owned)
    rows = [
        MyCompanyOut(
            id=m.company_id,
            name=m.company.name,
            role=m.role,
            read_only=subscription_state(m.company_id).read_only,
            works_shifts=_works_shifts(m),
            agreement_needed=m.company_id in unsigned,
        )
        for m in memberships
        if not m.hidden and not _removed(m)
    ]
    if not user.is_support:
        return rows
    joined = {row.id for row in rows}
    rows += [
        MyCompanyOut(
            id=company.pk,
            name=company.name,
            role=Role.OWNER,
            read_only=subscription_state(company.pk).read_only,
            support=True,
        )
        for company in Company.objects.exclude(pk__in=joined)  # tenant-ok: the team opens every company
    ]
    return sorted(rows, key=lambda row: (row.name.lower(), str(row.id)))


def build_me(user) -> MeOut:
    pending = Invitation.objects.filter(  # tenant-ok: invitations addressed to my phone number
        phone_e164=user.phone_e164, status=InvitationStatus.PENDING
    ).count()
    return MeOut(
        id=user.id,
        phone=user.phone_e164,
        first_name=user.first_name,
        last_name=user.last_name,
        bank_account=user.bank_account,
        companies=_my_companies(user),
        pending_invitations=pending,
        support=user.is_support,
    )


@router.post(
    "/auth/request-code", response={200: RequestCodeOut, 400: ErrorOut, 404: ErrorOut, 429: ErrorOut}, auth=None
)
def request_code(request, payload: RequestCodeIn):
    """Send a 6-digit login code by SMS (locally: written to the server console)."""
    require_csrf(request)
    issued = request_login_code(payload.phone, payload.purpose, client_ip(request))
    return RequestCodeOut(
        phone=issued.phone_e164, expires_in_s=issued.expires_in_s, resend_after_s=issued.resend_after_s
    )


@router.post("/auth/verify-code", response={200: MeOut, 400: ErrorOut, 429: ErrorOut}, auth=None)
def verify_code(request, payload: VerifyCodeIn):
    """Check the code and start a session (about 60 days). The account is created on first login."""
    require_csrf(request)
    user = verify_login_code(payload.phone, payload.code)
    django_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return build_me(user)


@router.post("/auth/logout", response={204: None})
def logout(request):
    """End the session. A phone with the app logged in with it stops getting push notifications."""
    push.forget_session(request.user, request.session.session_key)
    django_logout(request)
    return Status(204, None)


@router.get("/me", response={200: MeOut, 401: ErrorOut}, auth=None)
def me(request):
    """Who is logged in. Also sets the CSRF cookie, so the app calls it first, before the login form."""
    get_token(request)
    if not request.user.is_authenticated:
        raise HttpError(401, "Zaloguj się.")
    return build_me(request.user)


@router.patch("/me", response={200: MeOut, 400: ErrorOut})
def update_me(request, payload: MeIn):
    """My name and my bank account number (optional, for pay; managers of my locations see it)."""
    user = request.user
    changed = []
    for field_name in ("first_name", "last_name"):
        value = getattr(payload, field_name)
        if value is None:
            continue
        if not value.strip():
            raise HttpError(400, "Podaj imię i nazwisko.")
        setattr(user, field_name, value.strip())
        changed.append(field_name)
    if payload.bank_account is not None:
        try:
            user.bank_account = normalize_bank_account(payload.bank_account)
        except ValidationError as exc:
            raise HttpError(400, exc.messages[0]) from exc
        changed.append("bank_account")
    if changed:
        user.save(update_fields=changed)
    return build_me(user)


class AccountHeirOut(Schema):
    user_id: UUID
    name: str


class AccountHandoverOut(Schema):
    company_id: UUID
    company_name: str
    # Managers of the company who can take it over; empty = the account cannot be deleted yet.
    candidates: list[AccountHeirOut]


class AccountDeletionOut(Schema):
    # Companies only I own where someone else works: one of their managers must take each over.
    handovers: list[AccountHandoverOut]
    # I have shifts in saved schedules: they stay, shown as "Osoba usunięta".
    keeps_history: bool


class NewOwnerIn(Schema):
    company_id: UUID
    user_id: UUID


class DeleteAccountIn(Schema):
    new_owners: list[NewOwnerIn] = Field(default_factory=list, max_length=100)


@router.get("/me/account-deletion", response={200: AccountDeletionOut})
def account_deletion(request):
    """What deleting my account needs and keeps (shown before "Usuń konto")."""
    found = deletion.check(request.user)
    return AccountDeletionOut(
        handovers=[
            AccountHandoverOut(
                company_id=h.company.pk,
                company_name=h.company.name,
                candidates=[
                    AccountHeirOut(user_id=u.pk, name=u.full_name or "Kierownik bez nazwiska") for u in h.candidates
                ],
            )
            for h in found.handovers
        ],
        keeps_history=found.keeps_history,
    )


@router.post("/me/delete-account", response={204: None, 400: ErrorOut, 409: ErrorOut})
def delete_account(request, payload: DeleteAccountIn):
    """Delete my account for good and log out (docs/spec.md, "Usuwanie konta")."""
    deletion.delete_account(request.user, {str(o.company_id): str(o.user_id) for o in payload.new_owners})
    django_logout(request)
    return Status(204, None)
