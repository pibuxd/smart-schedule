"""The store reviewers' demo company (docs/mobile.md, "Konto dla recenzentów"; docs/plan.md section 53).

Apple App Review and Google Play need an account that logs in without a one-time code (`REVIEW_LOGIN_PHONE` with the
fixed `REVIEW_LOGIN_CODE`, `apps/accounts/login.py`). That account sees sample data only, never real people (Prelint on
PR #94): one bakery of its own with made-up people, a published schedule for this month, the next month collecting
availability, a given-away shift waiting for the manager and one nobody has taken yet. The reviewer is a manager who
also works shifts, so both sides of the app are there to try ("Mój grafik", "Kiedy mogę", the assistant, "Oddane
zmiany", "Godziny").

`manage.py review_account --reset` builds it again with today's dates; run it before every submission. The account is
shared (a testing service hands the number to a dozen testers at once, 3.12.2026), so when someone deletes it ("Usuń
konto"), the next login with the code makes a new one in the same company (`rejoin`) and takes over the deleted one's
shifts from today on; the reset is still the clean way back.
"""

from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts.models import LoginCode, User, normalize_phone
from apps.billing.models import Subscription
from apps.core import test_data as td
from apps.notifications.models import Notification
from apps.pay.models import PositionRate
from apps.rules.defaults import add_good_practice_rules
from apps.scheduling import editing
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion, Shift
from apps.staffing.models import EmployeeProfile, Position
from apps.tenancy.models import Company, Location, Membership, Role

REVIEW_COMPANY = uuid.UUID("7e570000-0000-4000-8000-0000000000e0")
COMPANY_NAME = "Piekarnia Przykładowa"
LOCATION_NAME = "Piekarnia Przykładowa – Rynek"
LOCATION_ADDRESS = "Rynek 1, 30-001 Kraków"
REVIEWER_NAME = ("Alicja", "Nowicka")
ACCESS_DAYS = 365
SOLVER_SECONDS = 20
REVIEWER_SHIFTS = 4  # the reviewer's own shifts from today on, at least (fewer near the end of the month)

# Made-up people. Their numbers are Słupsk landlines with an empty exchange ("59 000 …"): no phone gets an SMS meant
# for them, and nobody logs in as them.
PEOPLE = [
    td.Person("p1", "Anna", "Wiśniewska", ["Sprzedawca"], td.E),
    td.Person("p2", "Marta", "Kowalczyk", ["Sprzedawca"], td.S),
    td.Person("p3", "Katarzyna", "Lis", ["Sprzedawca"], td.S),
    td.Person("p4", "Julia", "Mazur", ["Sprzedawca"], td.B),
    td.Person("p5", "Tomasz", "Wójcik", ["Sprzedawca"], td.S),
    td.Person("p6", "Zofia", "Krawczyk", ["Sprzedawca"], td.S),
    td.Person("p7", "Stanisław", "Nowak", ["Piekarz"], td.E),
    td.Person("p8", "Marek", "Zając", ["Piekarz"], td.S),
    td.Person("p9", "Paweł", "Jabłoński", ["Piekarz"], td.S),
    td.Person("p10", "Ewa", "Majewska", ["Piekarz", "Sprzedawca"], td.S),
]
PHONES = {p.key: f"+485900000{i:02d}" for i, p in enumerate(PEOPLE, start=1)}
RATES = {"Sprzedawca": Decimal("31.50"), "Piekarz": Decimal("34.00")}


@dataclass
class Built:
    reviewer: User
    published: SchedulePeriod
    next: SchedulePeriod
    lines: list[str] = field(default_factory=list)


def exists() -> bool:
    return Company.objects.filter(pk=REVIEW_COMPANY).exists()


def delete(phone: str | None) -> bool:
    """Remove the demo company, its made-up people and the reviewer's account (with its login codes). Real people who
    were in the demo (the Grafikomat team, someone a reviewer invited) only leave it."""
    found = exists()
    # "Osoba usunięta": demo accounts deleted in the app, kept only for their shifts here.
    anonymous = set(User.objects.filter(deleted_at__isnull=False, memberships__company_id=REVIEW_COMPANY))
    Company.objects.filter(pk=REVIEW_COMPANY).delete()
    demo = Q(pk__in=[user.pk for user in anonymous]) | Q(phone_e164__in=[*PHONES.values(), phone or ""])
    team = Q(is_staff=True) | Q(is_superuser=True) | Q(is_support=True)
    User.objects.filter(demo, memberships__isnull=True).exclude(team).delete()
    if phone:
        LoginCode.objects.filter(phone_e164=phone).delete()
    return found


def rejoin(phone: str) -> User | None:
    """A new account for the demo number after someone deleted it: the demo company's manager who works seller shifts
    again, with the deleted account's shifts from today on (they stayed with "Osoba usunięta"), so the people who
    share the number find the demo as it was. None, and no account, when the company or its location is gone."""
    location = Location.objects.filter(company_id=REVIEW_COMPANY, archived_at__isnull=True).order_by("name").first()
    if location is None:
        return None
    first, last = REVIEWER_NAME
    reviewer = User.objects.create_user(phone, first_name=first, last_name=last)
    membership = Membership.objects.create(company_id=REVIEW_COMPANY, user=reviewer, role=Role.MANAGER)
    membership.locations.add(location)
    own = EmployeeProfile.objects.create(membership=membership, home_location=location, experience=td.S)
    own.positions.set(Position.objects.filter(location=location, name="Sprzedawca", removed_at__isnull=True))
    Assignment.objects.filter(
        employee__membership__company_id=REVIEW_COMPANY,
        employee__membership__user__deleted_at__isnull=False,
        shift__date__gte=timezone.localdate(),
    ).update(employee=own)
    return reviewer


def conflicts(phone: str) -> list[str]:
    """Numbers the demo needs that belong to someone outside it (the reviewer's number in a real company would let
    reviewers into that company, and the Grafikomat team's into the admin panel or every company)."""
    people = User.objects.filter(phone_e164__in=[phone, *PHONES.values()])
    others = Membership.objects.exclude(company_id=REVIEW_COMPANY).filter(user__in=people)
    team = people.filter(Q(is_staff=True) | Q(is_superuser=True) | Q(is_support=True))
    return sorted({*others.values_list("user__phone_e164", flat=True), *team.values_list("phone_e164", flat=True)})


@transaction.atomic
def create_base(phone: str, today=None) -> Built:
    """Everything but the arranged schedule (`build` arranges and publishes it)."""
    today = today or timezone.localdate()
    rng = random.Random(1712)  # noqa: S311 - sample data, not security
    periods = td.Periods.around(today)
    phone = normalize_phone(phone, mobile=False)

    company = Company.objects.create(id=REVIEW_COMPANY, name=COMPANY_NAME)
    Subscription.objects.create(company=company, ends_at=timezone.now() + timedelta(days=ACCESS_DAYS))
    location, positions, _ = td._simple_location(
        company,
        LOCATION_NAME,
        LOCATION_ADDRESS,
        positions=["Sprzedawca", "Piekarz"],
        shifts=[("Ranna", 6, 14, False), ("Popołudniowa", 14, 21, True), ("Nocna", 22, 6, False)],
        staffing=lambda d: [
            ("Ranna", "Sprzedawca", 2, 1),
            ("Popołudniowa", "Sprzedawca", 2 if d >= 4 else 1, 0),
            ("Nocna", "Piekarz", 2, 1),
        ],
    )
    add_good_practice_rules(location)
    for name, rate in RATES.items():
        PositionRate.objects.create(position=positions[name], hourly_rate=rate)

    first, last = REVIEWER_NAME
    reviewer = User.objects.filter(phone_e164=phone).first()
    if reviewer is None:
        reviewer = User.objects.create_user(phone, first_name=first, last_name=last)
    membership = Membership.objects.create(company=company, user=reviewer, role=Role.MANAGER)
    membership.locations.add(location)
    own = EmployeeProfile.objects.create(membership=membership, home_location=location, experience=td.S)
    own.positions.set([positions["Sprzedawca"]])

    profiles = td._staff(company, location, PEOPLE, PHONES)
    published = SchedulePeriod.objects.create(location=location, start=periods.published[0], end=periods.published[1])
    td._availability(rng, profiles, PEOPLE, published, submitted_only=False)

    asked = timezone.now() - timedelta(days=1)
    nxt = SchedulePeriod.objects.create(
        location=location, start=periods.next[0], end=periods.next[1], availability_requested_at=asked
    )
    # Some people have answered for next month already; the reviewer has not, so "Kiedy mogę" is theirs to try.
    answered = [p for p in PEOPLE if int(p.key[1:]) % 3]
    td._availability(rng, profiles, answered, nxt, submitted_only=True)
    td._ask(company, nxt, [*profiles.values(), own], read_by=set(), profiles=profiles)
    return Built(reviewer, published, nxt)


def build(phone: str, *, seconds: float = SOLVER_SECONDS, today=None) -> Built:
    """The whole demo company: base data, this month arranged and published, given-away shifts."""
    built = create_base(phone, today)

    def own_shifts(version: ScheduleVersion) -> str | None:
        return reviewer_shifts(version, built.reviewer, today=today)

    built.lines.append(
        td.generate(built.published, publish_it=True, user=built.reviewer, seconds=seconds, adjust=own_shifts)
    )
    built.lines += _offers(built)
    # Notifications about the publishing and the offers are for real people; the demo starts with a quiet bell
    # except the request for next month's availability.
    Notification.objects.filter(company_id=REVIEW_COMPANY).exclude(kind="availability_requested").update(
        read_at=timezone.now()
    )
    return built


def reviewer_shifts(version: ScheduleVersion, reviewer: User, *, today=None) -> str | None:
    """Reviewers must find their own shifts in "Mój grafik", but the generator only weighs that against everything
    else: with little time (a busy server, a short test limit) it can leave them out. In the draft, before it is
    published, put them on seller places from today on until they have `REVIEWER_SHIFTS`, one a day and the morning
    first, through the manager's own edit (`editing.apply_changes`, which refuses a change that breaks a hard rule).
    Returns a note for the status line, or None when the generator already gave them enough."""
    today = today or timezone.localdate()
    profile = EmployeeProfile.objects.get(company_id=REVIEW_COMPANY, membership__user=reviewer)
    rows = Assignment.objects.filter(shift__version=version, employee=profile)
    worked = set(rows.values_list("shift__date", flat=True))
    missing = REVIEWER_SHIFTS - sum(1 for day in worked if day >= today)
    if missing <= 0:
        return None
    seats = (
        Shift.objects.filter(version=version, date__gte=today, position__in=profile.positions.all())
        .exclude(date__in=worked)
        .order_by("date", "start_at", "slot_key")
    )
    by_day: dict = {}
    for seat in seats:
        by_day.setdefault(seat.date, []).append(seat)
    added = 0
    for day_seats in by_day.values():
        for seat in day_seats:  # another seat the same day when this one would break a rule (experience, rest)
            try:
                editing.apply_changes(version, {str(seat.pk): str(profile.pk)}, reviewer, today=today)
            except HttpError:
                continue
            added += 1
            break
        if added == missing:
            break
    return f"recenzentowi dopisano zmiany: {added}" if added else "nie udało się dopisać recenzentowi zmian"


@transaction.atomic
def _offers(built: Built) -> list[str]:
    """A seller's shift someone took, waiting for the manager (the reviewer), and one nobody has taken yet."""
    profiles = {
        p.membership.user.phone_e164: p
        for p in EmployeeProfile.objects.filter(company_id=REVIEW_COMPANY).select_related("membership__user")
    }
    sellers = [profiles[PHONES[k]] for k in ("p1", "p2", "p3", "p4", "p5", "p6")]
    soon = timezone.now() + timedelta(days=2)
    lines = []
    waiting = td._offer(sellers[1], soon, "Sprzedawca")
    claim = waiting and td._claim(waiting, [s for s in sellers if s != sellers[1]])
    lines.append("oddana zmiana czeka na kierownika" if claim else "oddana zmiana bez chętnych")
    if td._offer(sellers[4], soon + timedelta(days=3), "Sprzedawca"):
        lines.append("druga oddana zmiana czeka na chętnych")
    return lines
