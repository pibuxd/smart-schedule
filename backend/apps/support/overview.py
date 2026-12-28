"""What the Grafikomat team's panel shows about companies (docs/plan.md section 62).

The team sees every company, so these queries read across companies on purpose; only `apps/support/api.py` calls
them, and only for an account with `User.is_support`. Everything is read in a few queries for all companies at once,
not per company, so the list stays quick with many of them.
"""

from collections import defaultdict
from collections.abc import Iterable
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from django.db.models import Count, Max
from django.utils import timezone
from ninja import Schema
from ninja.errors import HttpError

from apps.billing.models import AccessGrant, Subscription
from apps.billing.services import state_of
from apps.core.names import polish_order
from apps.scheduling.models import SchedulePeriod, ScheduleVersion
from apps.staffing.models import EmployeeProfile, Position, ShiftType, StaffingRule
from apps.staffing.setup import SetupStep, missing_steps
from apps.tenancy.models import Company, Invitation, InvitationStatus, Location, Membership, Role

AccessKind = Literal["trial", "code", "team", "none"]
# The next thing to do before the company runs on its own, in this order; None: it runs.
NextStep = Literal["add_location", "set_up_locations", "invite_owner", "first_schedule"]
PeriodStatusName = Literal["collecting", "draft", "published"]


class PersonOut(Schema):
    name: str
    phone: str


class OwnerInvitationOut(Schema):
    """An invitation to become the company's owner, not accepted yet."""

    name: str
    phone: str
    location_id: UUID
    location_name: str
    created_at: datetime


class AccessOut(Schema):
    # Where the access comes from: the free trial, a code, the team's panel; "none": the company never had any.
    kind: AccessKind
    ends_at: datetime | None
    read_only: bool
    days_left: int


class SupportCompanyOut(Schema):
    id: UUID
    name: str
    created_at: datetime
    # Registered by a team account (for a client), not by the client itself.
    created_by_team: bool
    # Active (not archived) locations, and how many of them have everything for a first schedule.
    location_names: list[str]
    ready_locations: int
    # Active people in the company's schedules, and invitations nobody has answered yet.
    people: int
    pending_invitations: int
    owners: list[PersonOut]
    owner_invitations: list[OwnerInvitationOut]
    access: AccessOut
    # The last day of the latest published schedule of an active location; None: nothing published yet.
    published_until: date | None
    next_step: NextStep | None


class SupportPeriodOut(Schema):
    start: date
    end: date
    status: PeriodStatusName


class SupportLocationOut(Schema):
    id: UUID
    name: str
    address: str
    positions: int
    shift_types: int
    staffing_rules: int
    employees: int
    pending_invitations: int
    # Managers assigned to this location (the owner runs every location anyway).
    managers: list[PersonOut]
    missing: list[SetupStep]
    # The current or next period (the latest one when every period has ended); None: no period yet.
    period: SupportPeriodOut | None
    published_until: date | None


class AccessGrantOut(Schema):
    created_at: datetime
    ends_at: datetime
    previous_ends_at: datetime | None
    by: str
    note: str


class SupportCompanyDetailOut(Schema):
    company: SupportCompanyOut
    locations: list[SupportLocationOut]
    archived_locations: int
    access_history: list[AccessGrantOut]


def find_company(company_id: UUID) -> Company:
    company = Company.objects.filter(pk=company_id).select_related("created_by").first()
    if company is None:
        raise HttpError(404, "Nie znaleziono.")
    return company


def _person(user) -> PersonOut:
    return PersonOut(name=user.full_name or "Bez imienia", phone=user.phone_e164)


def _access(subscription: tuple[datetime, str] | None, now: datetime) -> AccessOut:
    ends_at, source = subscription or (None, "")
    state = state_of(ends_at, source, now)
    kind: AccessKind = {
        Subscription.Source.TRIAL: "trial",
        Subscription.Source.TEAM: "team",
    }.get(source, "code" if source else "none")
    return AccessOut(kind=kind, ends_at=state.ends_at, read_only=state.read_only, days_left=state.days_left)


def _next_step(row: SupportCompanyOut) -> NextStep | None:
    if not row.location_names:
        return "add_location"
    if row.ready_locations < len(row.location_names):
        return "set_up_locations"
    if not row.owners and not row.owner_invitations:
        return "invite_owner"
    if row.published_until is None:
        return "first_schedule"
    return None


def company_rows(companies: Iterable[Company]) -> list[SupportCompanyOut]:
    """One row per company, in the given order."""
    companies = list(companies)
    ids = [company.pk for company in companies]
    now = timezone.now()

    locations: dict[UUID, list[Location]] = defaultdict(list)
    for location in Location.objects.filter(company_id__in=ids, archived_at__isnull=True).order_by("name"):
        locations[location.company_id].append(location)
    missing = missing_steps(location.pk for group in locations.values() for location in group)

    people = dict(
        EmployeeProfile.objects.filter(company_id__in=ids, is_active=True)
        .values("company_id")
        .annotate(n=Count("pk"))
        .values_list("company_id", "n")
    )
    pending: dict[UUID, int] = defaultdict(int)
    owner_invitations: dict[UUID, list[OwnerInvitationOut]] = defaultdict(list)
    invitations = Invitation.objects.filter(company_id__in=ids, status=InvitationStatus.PENDING)
    for invitation in invitations.select_related("location").order_by("created_at"):
        pending[invitation.company_id] += 1
        if invitation.role == Role.OWNER:
            owner_invitations[invitation.company_id].append(
                OwnerInvitationOut(
                    name=f"{invitation.first_name} {invitation.last_name}".strip(),
                    phone=invitation.phone_e164,
                    location_id=invitation.location_id,
                    location_name=invitation.location.name,
                    created_at=invitation.created_at,
                )
            )
    owners: dict[UUID, list[PersonOut]] = defaultdict(list)
    visible_owners = Membership.objects.filter(
        company_id__in=ids, role=Role.OWNER, hidden=False, user__deleted_at__isnull=True
    )
    for membership in visible_owners.select_related("user").order_by("created_at"):
        owners[membership.company_id].append(_person(membership.user))
    subscriptions = {
        company_id: (ends_at, source)
        for company_id, ends_at, source in Subscription.objects.filter(company_id__in=ids).values_list(
            "company_id", "ends_at", "source"
        )
    }
    published = dict(
        ScheduleVersion.objects.filter(
            company_id__in=ids,
            status=ScheduleVersion.Status.PUBLISHED,
            period__status=SchedulePeriod.Status.PUBLISHED,  # not only started shifts left by "Usuń grafik"
            period__location__archived_at__isnull=True,
        )
        .values("company_id")
        .annotate(until=Max("period__end"))
        .values_list("company_id", "until")
    )

    rows = []
    for company in companies:
        active = locations[company.pk]
        row = SupportCompanyOut(
            id=company.pk,
            name=company.name,
            created_at=company.created_at,
            created_by_team=bool(company.created_by and company.created_by.is_support),
            location_names=[location.name for location in active],
            ready_locations=sum(1 for location in active if not missing[location.pk]),
            people=people.get(company.pk, 0),
            pending_invitations=pending[company.pk],
            owners=owners[company.pk],
            owner_invitations=owner_invitations[company.pk],
            access=_access(subscriptions.get(company.pk), now),
            published_until=published.get(company.pk),
            next_step=None,
        )
        row.next_step = _next_step(row)
        rows.append(row)
    return rows


def all_companies() -> list[SupportCompanyOut]:
    companies = Company.objects.select_related("created_by").order_by("pk")
    return company_rows(sorted(companies, key=lambda company: polish_order(company.name)))


def _counts(model, location_ids: list[UUID], **filters) -> dict[UUID, int]:
    rows = model.objects.filter(location_id__in=location_ids, **filters).values("location_id").annotate(n=Count("pk"))
    return {row["location_id"]: row["n"] for row in rows}


def _employees(location_ids: list[UUID]) -> dict[UUID, int]:
    """Active people working in each location (main or extra), each counted once per location."""
    counts: dict[UUID, set[UUID]] = defaultdict(set)
    home = EmployeeProfile.objects.filter(home_location_id__in=location_ids, is_active=True)
    for profile_id, location_id in home.values_list("pk", "home_location_id"):
        counts[location_id].add(profile_id)
    extra = EmployeeProfile.extra_locations.through.objects.filter(
        location_id__in=location_ids, employeeprofile__is_active=True
    )
    for profile_id, location_id in extra.values_list("employeeprofile_id", "location_id"):
        counts[location_id].add(profile_id)
    return {location_id: len(profiles) for location_id, profiles in counts.items()}


def _period(location: Location, today: date) -> SupportPeriodOut | None:
    periods = SchedulePeriod.objects.filter(location=location)
    period = periods.filter(end__gte=today).order_by("start").first() or periods.order_by("-start").first()
    if period is None:
        return None
    return SupportPeriodOut(start=period.start, end=period.end, status=period.status)


def company_detail(company: Company) -> SupportCompanyDetailOut:
    [row] = company_rows([company])
    today = timezone.localdate()
    active = list(Location.objects.filter(company=company, archived_at__isnull=True).order_by("name"))
    ids = [location.pk for location in active]
    missing = missing_steps(ids)
    positions = _counts(Position, ids, removed_at__isnull=True)
    shift_types = _counts(ShiftType, ids)
    staffing = _counts(StaffingRule, ids)
    employees = _employees(ids)
    pending = _counts(Invitation, ids, status=InvitationStatus.PENDING)
    managers: dict[UUID, list[PersonOut]] = defaultdict(list)
    visible_managers = Membership.objects.filter(
        company=company, role=Role.MANAGER, hidden=False, user__deleted_at__isnull=True
    )
    for membership in visible_managers.select_related("user").prefetch_related("locations").order_by("created_at"):
        for location in membership.locations.all():
            managers[location.pk].append(_person(membership.user))
    published = dict(
        ScheduleVersion.objects.filter(
            period__location_id__in=ids,
            status=ScheduleVersion.Status.PUBLISHED,
            period__status=SchedulePeriod.Status.PUBLISHED,
        )
        .values("period__location_id")
        .annotate(until=Max("period__end"))
        .values_list("period__location_id", "until")
    )
    history = AccessGrant.objects.filter(company=company).select_related("granted_by").order_by("-created_at")
    return SupportCompanyDetailOut(
        company=row,
        locations=[
            SupportLocationOut(
                id=location.pk,
                name=location.name,
                address=location.address,
                positions=positions.get(location.pk, 0),
                shift_types=shift_types.get(location.pk, 0),
                staffing_rules=staffing.get(location.pk, 0),
                employees=employees.get(location.pk, 0),
                pending_invitations=pending.get(location.pk, 0),
                managers=managers[location.pk],
                missing=missing[location.pk],
                period=_period(location, today),
                published_until=published.get(location.pk),
            )
            for location in active
        ],
        archived_locations=Location.objects.filter(company=company, archived_at__isnull=False).count(),
        access_history=[
            AccessGrantOut(
                created_at=grant.created_at,
                ends_at=grant.ends_at,
                previous_ends_at=grant.previous_ends_at,
                by=(grant.granted_by.full_name or grant.granted_by.phone_e164) if grant.granted_by else "",
                note=grant.note,
            )
            for grant in history[:20]
        ],
    )
