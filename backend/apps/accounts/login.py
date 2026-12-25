"""Login with a 6-digit SMS code: who may get a code, rate limits, and checking the code.

Rules (docs/spec.md, "Logowanie i zaproszenia"):
- a code goes only to a number that has an account or a pending invitation, or when a new manager registers
  a company with a Polish (+48) number; numbers from other countries work once a manager invites them (or, during the
  closed test, join the testers' location from any country);
- the code lives 5 minutes and allows 5 wrong tries; only its hash is stored;
- a few codes per phone number per hour and a limit per IP address, where codes that ended with a login do not count.

Two switches for the store test (Piotr, 28.11.2026; docs/plan.md sections 53 and 56): while the closed test is on
(`apps/tenancy/testers.py`) a new number may log in and joins the test location (a Polish one from the start, any
country's mobile since 3.12.2026, with a daily cap on codes sent abroad), and the store reviewers' number
(`REVIEW_LOGIN_PHONE`) logs in with a fixed code (`REVIEW_LOGIN_CODE`) that is never sent. That demo account is shared
(the stores' reviewers, testing services with many people at once), so its code works for everyone at the same time
and its number only ever leads to the demo company.
"""

import logging
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Literal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from ninja.errors import HttpError

from apps.accounts.models import NOT_MOBILE, POLISH_PREFIX, LoginCode, User, normalize_phone
from apps.accounts.sms import get_sms_sender
from apps.tenancy.models import Invitation, InvitationStatus

logger = logging.getLogger(__name__)

Purpose = Literal["login", "register"]

UNKNOWN_PHONE = (
    "Nie znamy tego numeru. Sprawdź, czy jest wpisany dobrze. "
    "Jeśli tak, poproś kierownika o zaproszenie. Prowadzisz lokal? Załóż firmę."
)
FOREIGN_REGISTRATION = (
    "Nową firmę zakładasz polskim numerem (+48). Masz tylko numer z innego kraju? Poproś administratora "
    "Grafikomatu, żeby dodał Twój numer, a potem załóż firmę. Pracujesz w lokalu? Poproś kierownika o zaproszenie."
)
TOO_MANY_CODES = "Za dużo kodów w krótkim czasie. Spróbuj ponownie za godzinę."
TOO_MANY_FROM_ADDRESS = (
    "Z tej sieci było za dużo próśb o kod. Spróbuj później albo z innej sieci, na przykład z internetu w telefonie."
)
TOO_MANY_REGISTRATIONS = (
    "Z tej sieci w ostatniej godzinie zakładano już kilka nowych kont. "
    "Spróbuj za godzinę albo z innej sieci, na przykład z internetu w telefonie."
)
BAD_CODE = "Ten kod jest nieprawidłowy."
NO_ACTIVE_CODE = "Kod wygasł. Poproś o nowy."
TOO_MANY_ATTEMPTS = "Za dużo błędnych prób. Poproś o nowy kod."
TESTERS_FULL = "Miejsca dla testerów są już zajęte. Napisz do osoby, która zaprosiła Cię do testów."
FOREIGN_UNKNOWN = (
    "Nie znamy tego numeru. Sprawdź, czy jest wpisany dobrze. Numer spoza Polski działa po zaproszeniu od kierownika."
)
TESTERS_ABROAD_FULL = (
    "Na dziś skończyły się SMS-y z kodem za granicę. Spróbuj jutro albo napisz do osoby, która zaprosiła Cię do testów."
)
INVITED_ABROAD_FULL = "Na dziś skończyły się SMS-y z kodem za granicę. Spróbuj jutro."


@dataclass(frozen=True)
class IssuedCode:
    phone_e164: str
    expires_in_s: int
    resend_after_s: int


def parse_phone(raw: str, *, mobile: bool = True) -> str:
    try:
        return normalize_phone(raw, mobile=mobile)
    except ValidationError as exc:
        raise HttpError(400, exc.messages[0]) from exc


def hash_login_code(phone_e164: str, code: str) -> str:
    # A keyed hash: with only 10^6 possible codes a plain hash could be reversed from a database dump.
    return salted_hmac("apps.accounts.login_code", f"{phone_e164}:{code}", algorithm="sha256").hexdigest()


# Why a number may get a code (`may_receive_code`).
ACCOUNT, INVITED, REGISTERING, JOINING_TESTERS = "account", "invited", "registering", "joining_testers"
CREW_ALLOWANCE = 5  # all requests from one address: this many times the limit of those without a login

REVIEWER = "reviewer"  # the shared demo number while its account is gone (someone tapped "Usuń konto")


def review_phone() -> str | None:
    """The store reviewers' number in E.164, or None when their login is off (both settings are needed, and the
    code must be 6 digits; `checks.review_login_is_complete` warns about a half-set one)."""
    raw, code = settings.REVIEW_LOGIN_PHONE, settings.REVIEW_LOGIN_CODE
    if not raw or not (len(code) == 6 and code.isdigit()):
        return None
    try:
        return normalize_phone(raw, mobile=False)
    except ValidationError:
        return None


def is_shared_demo(user: User) -> bool:
    """The store reviewers' account in the demo company: many strangers use it, with a code that is public. Never the
    Grafikomat team's account, nor one the demo was not made for (REVIEW_LOGIN_PHONE is the number of somebody real)."""
    from apps.core import review_data

    if user.phone_e164 != review_phone() or user.is_staff or user.is_superuser or user.is_support:
        return False
    return user.memberships.filter(company_id=review_data.REVIEW_COMPANY).exists()


def _has_public_code(phone_e164: str) -> bool:
    """Whether this number logs in with the fixed code: the demo account, or none yet (`_back_to_demo`)."""
    if phone_e164 != review_phone():
        return False
    user = User.objects.filter(phone_e164=phone_e164).first()
    return user is None or is_shared_demo(user)


def may_receive_code(phone_e164: str, purpose: Purpose) -> str | None:
    """Why this number may get a code (ACCOUNT, INVITED, REGISTERING, JOINING_TESTERS, REVIEWER), or None when it
    may not."""
    from apps.core import review_data
    from apps.tenancy import testers

    user = User.objects.filter(phone_e164=phone_e164).first()
    if user is not None:
        return ACCOUNT if user.is_active else None
    if phone_e164 == review_phone():
        # Its code is in the stores' forms and with the testing services, so once someone deleted the account the
        # number never registers a company or joins the testers (real people): it goes back to the demo company.
        return REVIEWER if review_data.exists() else None
    if Invitation.objects.filter(phone_e164=phone_e164, status=InvitationStatus.PENDING).exists():
        return INVITED
    polish = phone_e164.startswith(POLISH_PREFIX)
    # Registering sends a code to a number nobody vouched for, so only to a Polish one: an SMS abroad costs more and is
    # what SMS fraud is after. Foreign numbers get codes once a manager has invited them.
    if purpose == "register":
        return REGISTERING if polish else None
    # The closed test lets new numbers in from the plain login screen. Since 3.12.2026 from any country (Piotr: the
    # testing service's testers are in India), but abroad only a mobile, and `_too_many_abroad` caps the codes.
    if testers.may_join() and (polish or _is_mobile(phone_e164)):
        return JOINING_TESTERS
    return None


def _is_mobile(phone_e164: str) -> bool:
    try:
        normalize_phone(phone_e164, mobile=True)
    except ValidationError:
        return False
    return True


def _lock(key: str) -> None:
    """Serialize requests for one phone number or one IP, so two parallel requests cannot both pass a limit."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [key])


def request_login_code(raw_phone: str, purpose: Purpose, ip: str | None) -> IssuedCode:
    phone = parse_phone(raw_phone, mobile=False)  # codes go only to known numbers (new ones: `may_receive_code`)
    now = timezone.now()
    hour_ago = now - timedelta(hours=1)

    unsent: tuple[LoginCode, str] | None = None
    with transaction.atomic():
        if ip:
            _lock(f"login-ip:{ip}")
            if _too_many_from(ip, hour_ago):
                raise HttpError(429, TOO_MANY_FROM_ADDRESS)
        # The IP limit is checked before we say whether a number is known, and refused numbers count
        # against it too, so the answer cannot be used to test a long list of numbers.
        reason = may_receive_code(phone, purpose)
        allowed = reason is not None
        over_limit: str | None = None
        # A new number (no account, no invitation) gets a real SMS nobody vouched for; the demo number gets none.
        if ip and reason in (REGISTERING, JOINING_TESTERS) and _too_many_new_numbers(phone, ip, hour_ago):
            over_limit = TOO_MANY_REGISTRATIONS
        elif reason in (INVITED, JOINING_TESTERS) and not phone.startswith(POLISH_PREFIX):
            over_limit = _too_many_abroad(phone, reason, now)
        if allowed and over_limit is None:
            unsent = _issue_code(phone, ip, for_testers=reason == JOINING_TESTERS, reviewer=_has_public_code(phone))
        elif ip:
            # A row without a code (empty hash, already "used"): it can never log anyone in.
            LoginCode.objects.create(
                phone_e164=phone,
                code_hash="",
                created_at=now,
                expires_at=now + timedelta(seconds=1),
                used_at=now,
                ip=ip,
            )
    # Raised after the block, so the row above is kept.
    if over_limit is not None:
        raise HttpError(429, over_limit)
    if not allowed:
        polish = phone.startswith(POLISH_PREFIX)
        if purpose == "register" and not polish:
            raise HttpError(400, FOREIGN_REGISTRATION)
        if purpose == "login" and phone != review_phone() and _is_new_number(phone):
            from apps.tenancy import testers

            if testers.is_full():
                raise HttpError(404, TESTERS_FULL)
            if not polish and testers.testers_location() is not None:
                raise HttpError(400, NOT_MOBILE)  # the test would let it in, but an SMS reaches only a mobile
        raise HttpError(404, UNKNOWN_PHONE if polish else FOREIGN_UNKNOWN)
    if unsent is not None:
        _send_code(*unsent)
    return IssuedCode(phone, settings.LOGIN_CODE_TTL_S, settings.LOGIN_CODE_RESEND_AFTER_S)


def _too_many_from(ip: str, hour_ago) -> bool:
    """Whether an address has used up its limit. Requests that ended with a login do not count: the limit is there
    against testing a list of numbers (refused ones count) and codes sent to strangers' phones (nobody uses them), not
    against a crew logging in on the venue's Wi-Fi or people behind one address of a mobile network. Registering and
    deleting the account in turns still counts (its rows lose the code), and so does the demo number, whose code is
    public. All requests together have a higher ceiling (`CREW_ALLOWANCE`): somebody who can read the codes, of numbers
    they rent, would otherwise send as many SMS as they like."""
    limit = settings.LOGIN_CODES_PER_IP_PER_HOUR
    asked = LoginCode.objects.filter(ip=ip, created_at__gt=hour_ago)
    logged_in = Q(used_at__isnull=False) & ~Q(code_hash="") & ~Q(phone_e164=review_phone())
    return asked.exclude(logged_in).count() >= limit or asked.count() >= limit * CREW_ALLOWANCE


def _too_many_abroad(phone: str, reason: str, now) -> str | None:
    """Codes sent abroad to numbers without an account are capped per day for the whole server: SMS pumping fraud asks
    for codes to many foreign numbers from many addresses, which the limit per address does not stop, and nobody logs
    in with them. Two caps, 0 = none: new numbers while the closed test lets any country in
    (`TESTERS_CODES_ABROAD_PER_DAY`), and invited ones (`INVITED_CODES_ABROAD_PER_DAY`: whoever registers a company
    can invite hundreds of numbers at once), where numbers that have logged in no longer count. Returns what to tell
    the person, or None."""
    testers = reason == JOINING_TESTERS
    limit = settings.TESTERS_CODES_ABROAD_PER_DAY if testers else settings.INVITED_CODES_ABROAD_PER_DAY
    if not limit:
        return None
    _lock("testers-abroad" if testers else "invited-abroad")
    sent = (
        LoginCode.objects.filter(for_testers=testers, created_at__gt=now - timedelta(days=1))
        .exclude(code_hash="")
        .exclude(phone_e164__startswith=POLISH_PREFIX)
    )
    if testers:
        return TESTERS_ABROAD_FULL if sent.count() >= limit else None
    if sent.exclude(phone_e164__in=User.objects.values("phone_e164")).count() < limit:
        return None
    logger.warning("the day's limit of login codes abroad for invited numbers is used up (%s)", limit)
    return INVITED_ABROAD_FULL


def _is_new_number(phone: str) -> bool:
    """A number with no account and no invitation: only registering a company or the closed test send codes to it."""
    return (
        not User.objects.filter(phone_e164=phone).exists()
        and not Invitation.objects.filter(phone_e164=phone, status=InvitationStatus.PENDING).exists()
    )


def _too_many_new_numbers(phone: str, ip: str, hour_ago) -> bool:
    """Registering sends an SMS to any +48 number, so one address may do it only a few times an hour
    (protects the SMS budget and strangers' phones). Numbers that became accounts no longer count, and a number that
    already got a code here may ask for the next one."""
    recent = (
        LoginCode.objects.filter(ip=ip, created_at__gt=hour_ago)
        .exclude(code_hash="")
        .exclude(phone_e164=phone)
        .exclude(phone_e164__in=User.objects.values("phone_e164"))
        .exclude(phone_e164__in=Invitation.objects.filter(status=InvitationStatus.PENDING).values("phone_e164"))
        .values("phone_e164")
        .distinct()
        .count()
    )
    return recent >= settings.REGISTER_NUMBERS_PER_IP_PER_HOUR


def _issue_code(
    phone: str, ip: str | None, *, for_testers: bool = False, reviewer: bool = False
) -> tuple[LoginCode, str] | None:
    """Save a code for the number. Returns what `_send_code` sends once it is saved; the demo number gets no SMS."""
    _lock(f"login-phone:{phone}")
    now = timezone.now()
    if reviewer:
        # The demo number is shared (a testing service hands it to a dozen people at once) and its code is fixed and
        # never sent, so there is no SMS to save and no wait between codes; the limit per address still holds.
        _save_code(phone, settings.REVIEW_LOGIN_CODE, ip, now, for_testers=False)
        return None
    recent = list(
        LoginCode.objects.filter(phone_e164=phone, created_at__gt=now - timedelta(hours=1))
        .exclude(code_hash="")
        .order_by("-created_at")
        .values_list("created_at", flat=True)
    )
    if len(recent) >= settings.LOGIN_CODES_PER_PHONE_PER_HOUR:
        raise HttpError(429, TOO_MANY_CODES)
    if recent:
        wait = settings.LOGIN_CODE_RESEND_AFTER_S - int((now - recent[0]).total_seconds())
        if wait > 0:
            raise HttpError(429, f"Kod został już wysłany. Kolejny możesz dostać za {wait} s.")

    code = f"{secrets.randbelow(10**6):06d}"
    return _save_code(phone, code, ip, now, for_testers=for_testers), code


def _send_code(login_code: LoginCode, code: str) -> None:
    """Send the SMS when the code is saved and the locks are gone: a gateway that does not answer for 10 s must not
    keep the next person on the same Wi-Fi waiting."""
    text = f"Grafikomat: kod logowania {code}. Ważny 5 minut. Nie podawaj go nikomu."
    try:
        get_sms_sender().send(login_code.phone_e164, text)
    except Exception as exc:
        logger.exception("sending the login code failed")
        login_code.delete()  # a failed delivery does not use up the person's limits
        raise HttpError(503, "Nie udało się wysłać SMS-a z kodem. Spróbuj ponownie za chwilę.") from exc


def _save_code(phone: str, code: str, ip: str | None, now, *, for_testers: bool) -> LoginCode:
    return LoginCode.objects.create(
        phone_e164=phone,
        code_hash=hash_login_code(phone, code),
        created_at=now,
        expires_at=now + timedelta(seconds=settings.LOGIN_CODE_TTL_S),
        ip=ip,
        for_testers=for_testers,
    )


def verify_login_code(raw_phone: str, raw_code: str) -> User:
    """Check the code and return the account (created on first login). Raises HttpError when the code is wrong."""
    phone = parse_phone(raw_phone, mobile=False)  # codes go only to known numbers (or +48 registering)
    submitted = "".join(ch for ch in str(raw_code) if not ch.isspace())
    # The shared demo code is not used up by one login: people who asked for it at the same time all get in.
    reviewer = _has_public_code(phone)
    error: HttpError | None = None
    user: User | None = None

    # Errors are raised after the block: raising inside would roll back the attempt counter.
    with transaction.atomic():
        _lock(f"login-phone:{phone}")
        now = timezone.now()
        login_code = (
            LoginCode.objects.select_for_update()
            .filter(phone_e164=phone)
            .exclude(code_hash="")
            .order_by("-created_at")
            .first()
        )
        if login_code is None or (login_code.used_at is not None and not reviewer) or login_code.expires_at <= now:
            error = HttpError(400, NO_ACTIVE_CODE)
        elif login_code.attempts >= settings.LOGIN_CODE_MAX_ATTEMPTS:
            error = HttpError(429, TOO_MANY_ATTEMPTS)
        elif not constant_time_compare(login_code.code_hash, hash_login_code(phone, submitted)):
            login_code.attempts += 1
            login_code.save(update_fields=["attempts"])
            left = settings.LOGIN_CODE_MAX_ATTEMPTS - login_code.attempts
            error = HttpError(400, f"{BAD_CODE} Pozostało prób: {left}." if left else TOO_MANY_ATTEMPTS)
        else:
            login_code.used_at = now
            login_code.save(update_fields=["used_at"])
            user = User.objects.filter(phone_e164=phone).first()
            if user is None and reviewer:
                # The demo account was deleted: a new one in the demo company (None when that is gone too).
                user = _back_to_demo(phone)
                if user is None:
                    error = HttpError(404, UNKNOWN_PHONE)
            elif user is None:
                # First login of an invited person, of a manager who is registering, or of a tester.
                user = _create_account(phone, login_code.for_testers)
                if user is None:
                    error = HttpError(400, TESTERS_FULL)
            elif not user.is_active:
                error = HttpError(403, "To konto jest wyłączone.")

    if error is not None:
        raise error
    assert user is not None  # noqa: S101 - narrowing for the type checker
    return user


class _NoPlace(Exception):
    pass


def _back_to_demo(phone: str) -> User | None:
    from apps.core import review_data

    return review_data.rejoin(phone)


def _create_account(phone: str, for_testers: bool) -> User | None:
    """The new account; a tester's also joins the test location. None (and no account) when the test filled up
    between the code and the login."""
    if not for_testers:
        return User.objects.create_user(phone)
    from apps.tenancy import testers

    try:
        with transaction.atomic():
            user = User.objects.create_user(phone)
            if not testers.join(user):
                raise _NoPlace
    except _NoPlace:
        return None
    return user
