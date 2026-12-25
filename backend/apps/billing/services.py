"""Subscription state of a company and redeeming free-access codes."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from math import ceil

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts.models import User
from apps.billing.codes import hash_code, normalize_code
from apps.billing.models import AccessCode, AccessGrant, CodeAttempt, CodeRedemption, Subscription
from apps.tenancy.models import Company

EXPIRED_MESSAGE = "Dostęp tej firmy wygasł, więc dane można tylko oglądać. Kierownik może wpisać nowy kod w „Dostęp”."
TRIAL_ENDED_MESSAGE = (
    "Okres próbny tej firmy minął, więc dane można tylko oglądać. Kierownik może wpisać kod w „Dostęp”."
)
NOT_STARTED_MESSAGE = (
    "Ta firma nie ma jeszcze kodu dostępu, więc niczego nie można zmieniać. Kierownik wpisuje kod w „Dostęp”."
)


@dataclass(frozen=True)
class SubscriptionState:
    ends_at: datetime | None
    is_active: bool
    days_left: int
    expiring_soon: bool
    # True while (or after) the company uses the free trial and has not entered a code yet.
    trial: bool = False

    @property
    def read_only(self) -> bool:
        return not self.is_active

    @property
    def read_only_message(self) -> str:
        """Access that never started is not "expired": a new manager must be told to enter a code."""
        if self.ends_at is None:
            return NOT_STARTED_MESSAGE
        return TRIAL_ENDED_MESSAGE if self.trial else EXPIRED_MESSAGE


def subscription_state(company_id, now: datetime | None = None) -> SubscriptionState:
    """A company without a subscription row (registered without a code) is read-only, like an expired one."""
    now = now or timezone.now()
    row = Subscription.objects.for_company(company_id).values_list("ends_at", "source").first()
    ends_at, source = row if row else (None, "")
    return state_of(ends_at, source, now)


def state_of(ends_at: datetime | None, source: str, now: datetime) -> SubscriptionState:
    """The state from a subscription's end and source, already read (the team's panel reads them for all
    companies at once)."""
    trial = source == Subscription.Source.TRIAL
    if ends_at is None or ends_at <= now:
        return SubscriptionState(ends_at=ends_at, is_active=False, days_left=0, expiring_soon=False, trial=trial)
    days_left = ceil((ends_at - now) / timedelta(days=1))
    # A code takes a person to make and send, so it warns earlier than the trial (Piotr, 26.11.2026).
    banner_days = settings.TRIAL_BANNER_DAYS if trial else settings.SUBSCRIPTION_BANNER_DAYS
    return SubscriptionState(ends_at, True, days_left, days_left <= banner_days, trial)


def start_trial(company: Company, user, now: datetime | None = None) -> Subscription | None:
    """Full access for `TRIAL_DAYS` for a company registered without a code (decision of 12.11.2026).

    Only the first company a person registers gets it, so registering again does not give endless free access. The
    Grafikomat team sets companies up for others, so each one it registers gets its trial.
    Call it inside the transaction that creates the company. Returns None when no trial is given.
    """
    if settings.TRIAL_DAYS <= 0:
        return None
    # Two companies registered at once wait for each other, so only one of them is the first.
    User.objects.select_for_update(no_key=True).filter(pk=user.pk).first()
    earlier = Company.objects.filter(created_by=user).exclude(pk=company.pk)  # tenant-ok: the person's own companies
    if earlier.exists() and not user.is_support:
        return None
    now = now or timezone.now()
    return Subscription.objects.create(
        company=company, ends_at=now + timedelta(days=settings.TRIAL_DAYS), source=Subscription.Source.TRIAL
    )


# How far ahead the team may set access at once.
MAX_ACCESS_DAYS = 3 * 366


class AccessRejected(Exception):
    """The team's date of access cannot be used; the message is shown in its panel."""


def access_end(day: date) -> datetime:
    """Access "do 31 marca" lasts through that whole day in Poland, so the manager's "Dostęp" shows that same day."""
    return timezone.make_aware(datetime.combine(day, time(23, 59, 59)))


def set_access(company: Company, user, until: date, note: str = "", now: datetime | None = None) -> Subscription:
    """The Grafikomat team sets how long a company has access, without a code (after a payment outside the app, or
    a longer trial). It may also shorten it. The change is kept as an `AccessGrant`. Call it inside
    `transaction.atomic()`."""
    now = now or timezone.now()
    today = timezone.localdate(now)
    if until < today:
        raise AccessRejected("Wybierz dzisiejszy albo późniejszy dzień.")
    if until > today + timedelta(days=MAX_ACCESS_DAYS):
        raise AccessRejected("Dostęp ustawisz najwyżej na 3 lata naprzód.")
    # The company row is the lock for its subscription, as in `redeem_code` (no key: the lock order of plan.md 61).
    Company.objects.select_for_update(no_key=True).get(pk=company.pk)
    subscription = Subscription.objects.for_company(company).first()
    previous = subscription.ends_at if subscription else None
    ends_at = access_end(until)
    if subscription is None:
        subscription = Subscription(company=company, ends_at=ends_at)
    subscription.ends_at = ends_at
    subscription.source = Subscription.Source.TEAM
    subscription.save()
    AccessGrant.objects.create(
        company=company, ends_at=ends_at, previous_ends_at=previous, note=note.strip(), granted_by=user, created_at=now
    )
    return subscription


class CodeRejected(Exception):
    """The code cannot be used; the message is shown to the manager."""


def redeem_code(company: Company, user, raw_code: str) -> Subscription:
    """Use a code for a company: extends access from the current end date (or from now, if it has passed).

    Call it inside `transaction.atomic()`. Raises CodeRejected; counting failed attempts is the caller's job
    (see `code_attempts`), because a rejected code usually rolls the surrounding transaction back.
    """
    now = timezone.now()
    normalized = normalize_code(raw_code)
    # The company row is the lock for its subscription, also when the subscription does not exist yet.
    Company.objects.select_for_update().get(pk=company.pk)
    code = (
        AccessCode.objects.select_for_update().filter(code_hash=hash_code(normalized)).first() if normalized else None
    )
    if code is None:
        raise CodeRejected("Nie ma takiego kodu. Sprawdź, czy jest dobrze przepisany.")
    if code.valid_until is not None and code.valid_until <= now:
        raise CodeRejected("Ten kod stracił ważność.")
    if CodeRedemption.objects.for_company(company).filter(code=code).exists():
        raise CodeRejected("Ten kod był już użyty w tej firmie.")
    if code.uses >= code.max_uses:
        raise CodeRejected("Ten kod został już wykorzystany.")

    subscription = Subscription.objects.for_company(company).first()
    if subscription is None:
        subscription = Subscription(company=company, ends_at=now)
    subscription.ends_at = max(subscription.ends_at, now) + timedelta(days=code.days)
    subscription.source = Subscription.Source.CODE
    subscription.save()

    code.uses += 1
    code.save(update_fields=["uses"])
    CodeRedemption.objects.create(company=company, code=code, user=user, redeemed_at=now, days_added=code.days)
    return subscription


def check_code_attempt_limit(user, ip: str | None) -> None:
    hour_ago = timezone.now() - timedelta(hours=1)
    failures = CodeAttempt.objects.filter(success=False, at__gt=hour_ago)
    too_many = failures.filter(user=user).count() >= settings.ACCESS_CODE_FAILURES_PER_USER_PER_HOUR or (
        ip is not None and failures.filter(ip=ip).count() >= settings.ACCESS_CODE_FAILURES_PER_IP_PER_HOUR
    )
    if too_many:
        raise HttpError(429, "Za dużo błędnych kodów. Spróbuj ponownie za godzinę.")


def record_code_attempt(user, ip: str | None, success: bool) -> None:
    CodeAttempt.objects.create(user=user, ip=ip, success=success)


def _lock(key: str) -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [key])


@contextmanager
def code_attempt(user, ip: str | None) -> Iterator[None]:
    """One try of a free-access code: checked against the limit, counted, and serialised per person and per IP,
    so parallel requests cannot all pass the limit before any failure is written. The body runs in a savepoint;
    a rejected code is undone, recorded, and re-raised after the transaction (so the failure is kept)."""
    rejected: CodeRejected | None = None
    with transaction.atomic():
        _lock(f"access-code-user:{user.pk}")
        if ip is not None:
            _lock(f"access-code-ip:{ip}")
        check_code_attempt_limit(user, ip)
        try:
            with transaction.atomic():
                yield
        except CodeRejected as exc:
            rejected = exc
            record_code_attempt(user, ip, success=False)
        else:
            record_code_attempt(user, ip, success=True)
    if rejected is not None:
        raise rejected
