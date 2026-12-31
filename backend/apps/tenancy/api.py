"""Registering a company and invitations (the manager's side and the invited person's side)."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import RestrictedError
from ninja import Field, File, Form, Router, Schema, UploadedFile
from ninja.errors import HttpError
from ninja.responses import Status

from apps.accounts.login import is_shared_demo
from apps.accounts.models import is_phone_region
from apps.billing.models import Subscription
from apps.billing.services import (
    CodeRejected,
    code_attempt,
    redeem_code,
    start_trial,
)
from apps.core.http import client_ip
from apps.core.names import by_surname, polish_order
from apps.core.schemas import ErrorOut
from apps.staffing.models import EmployeeProfile, Position
from apps.staffing.removal import lock_company
from apps.staffing.setup import SetupStep, missing_steps
from apps.staffing.shortage import ExperiencedShortOut, experienced_shortage
from apps.tenancy import data_agreement, invitations, managers, people_list
from apps.tenancy.context import context_for, tenant_context
from apps.tenancy.models import (
    Company,
    DataAgreementAcceptance,
    Invitation,
    InvitationStatus,
    Location,
    LocationGroup,
    Membership,
    Role,
)

router = Router(tags=["tenancy"])

# "owner" only from the Grafikomat team, which hands a company it set up to its owner.
InvitationRole = Literal["owner", "manager", "employee"]
InvitationStatusName = Literal["pending", "accepted", "declined", "cancelled"]


class CompanyIn(Schema):
    name: str = Field(min_length=1, max_length=200)
    first_name: str = Field("", max_length=80)
    last_name: str = Field("", max_length=120)
    # Optional free-access code; without it the company gets a trial (the person's first company only),
    # and after that it is read-only until a code is entered.
    code: str = Field("", max_length=40)
    # The version of the data processing agreement accepted on the form. Required from everybody but the Grafikomat
    # team (docs/plan.md, section 66).
    agreement_version: str = Field("", max_length=10)


class CompanyOut(Schema):
    id: UUID
    name: str
    read_only: bool
    subscription_ends_at: datetime | None
    # True when access comes from the free trial (no code entered).
    trial: bool


class DataAgreementIn(Schema):
    # The version the person read (the date of the text).
    version: str = Field(max_length=10)


class DataAgreementAcceptanceOut(Schema):
    version: str
    accepted_at: datetime
    accepted_by_name: str
    company_name: str


class DataAgreementOut(Schema):
    current_version: str
    # The current version still waits for the owner.
    needed: bool
    # The newest acceptance, possibly of an earlier version.
    acceptance: DataAgreementAcceptanceOut | None


class MyInvitationOut(Schema):
    id: UUID
    company_name: str
    location_name: str
    location_address: str
    role: InvitationRole
    # Who sent it, e.g. "Teresa Gawlik", so the person recognises the invitation ("" when unknown).
    invited_by_name: str
    created_at: datetime


class InvitationIn(Schema):
    phone: str = Field(max_length=32)
    role: InvitationRole = "employee"
    first_name: str = Field("", max_length=80)
    last_name: str = Field("", max_length=120)
    # Positions of this location the person gets on acceptance (employees only).
    position_ids: list[UUID] = Field(default_factory=list, max_length=50)


class InvitationOut(Schema):
    id: UUID
    location_id: UUID
    phone: str
    first_name: str
    last_name: str
    role: InvitationRole
    status: InvitationStatusName
    position_ids: list[UUID]
    created_at: datetime
    decided_at: datetime | None


class ListedPersonIn(Schema):
    """One person of a list to invite (employees). Without `location_id`: the location in the address."""

    phone: str = Field("", max_length=40)
    first_name: str = Field("", max_length=80)
    last_name: str = Field("", max_length=120)
    position_ids: list[UUID] = Field(default_factory=list, max_length=50)
    location_id: UUID | None = None


class PeopleIn(Schema):
    people: list[ListedPersonIn] = Field(min_length=1, max_length=invitations.MAX_PEOPLE)
    # Country of the numbers written without a code ("PL", "UA"…); the list preview sends what the manager chose.
    region: str = Field("PL", max_length=2)


class ListedPersonOut(Schema):
    # E.164 (+48…, +380…) when the number is right, otherwise as written, so the manager can correct it.
    phone: str
    first_name: str
    last_name: str
    position_ids: list[UUID]
    location_id: UUID
    # Positions named in the list that this location does not have (not set; the manager may add them by hand).
    unknown_positions: list[str]
    # Why this person cannot be invited (no number, already works here…); None = ready to invite.
    problem: str | None


class PeopleListOut(Schema):
    people: list[ListedPersonOut]
    # Non-empty lines that were not a person (titles, notes, rows without a number).
    skipped_lines: int


class InvitedPeopleOut(Schema):
    invited: list[InvitationOut]
    # People who were not invited, each with the reason.
    skipped: list[ListedPersonOut]


def _my_invitation_out(invitation: Invitation) -> MyInvitationOut:
    return MyInvitationOut(
        id=invitation.id,
        company_name=invitation.company.name,
        location_name=invitation.location.name,
        location_address=invitation.location.address,
        role=invitation.role,
        invited_by_name=invitation.invited_by.shown_name if invitation.invited_by else "",
        created_at=invitation.created_at,
    )


def _invitation_out(invitation: Invitation) -> InvitationOut:
    return InvitationOut(
        id=invitation.id,
        location_id=invitation.location_id,
        phone=invitation.phone_e164,
        first_name=invitation.first_name,
        last_name=invitation.last_name,
        role=invitation.role,
        status=invitation.status,
        position_ids=[p.pk for p in invitation.positions.all()],
        created_at=invitation.created_at,
        decided_at=invitation.decided_at,
    )


def _listed_out(person: invitations.Person, unknown_positions: list[str] | None = None) -> ListedPersonOut:
    return ListedPersonOut(
        phone=person.phone_e164 or person.phone.strip(),
        first_name=person.first_name,
        last_name=person.last_name,
        position_ids=person.position_ids,
        location_id=person.location.pk if person.location else person.location_id,
        unknown_positions=unknown_positions or [],
        problem=person.problem,
    )


@router.post("/companies", response={201: CompanyOut, 400: ErrorOut, 409: ErrorOut, 429: ErrorOut})
def create_company(request, payload: CompanyIn):
    """Register a company; the logged-in person becomes its owner (the Grafikomat team: a hidden one, until it
    invites the real owner). Without the data processing agreement, or with a wrong code, nothing is created."""
    user = request.user
    name = payload.name.strip()
    if not name:
        raise HttpError(400, "Podaj nazwę firmy.")
    if is_shared_demo(user):
        raise HttpError(400, "To konto ma tylko firmę przykładową. Żeby założyć swoją, zaloguj się swoim numerem.")
    code = payload.code.strip()
    # The team registers companies for others, so it accepts nothing: the owner it invites will be asked.
    if not user.is_support:
        data_agreement.check_version(payload.agreement_version)
    first_name = user.first_name or payload.first_name.strip()
    last_name = user.last_name or payload.last_name.strip()
    if not user.is_support and not (first_name and last_name):
        raise HttpError(400, "Podaj swoje imię i nazwisko. Zapisujemy je przy umowie powierzenia danych.")

    subscription = None
    try:
        with code_attempt(user, client_ip(request)) if code else transaction.atomic():
            company = Company.objects.create(name=name, created_by=user)  # tenant-ok: a new company
            Membership.objects.create(  # tenant-ok: its first member
                company=company, user=user, role=Role.OWNER, hidden=user.is_support
            )
            subscription = redeem_code(company, user, code) if code else start_trial(company, user)
            if (first_name, last_name) != (user.first_name, user.last_name):
                user.first_name, user.last_name = first_name, last_name
                user.save(update_fields=["first_name", "last_name"])
            if not user.is_support:
                data_agreement.accept(company, user)
    except CodeRejected as exc:
        raise HttpError(400, str(exc)) from exc

    out = CompanyOut(
        id=company.id,
        name=company.name,
        read_only=subscription is None,
        subscription_ends_at=subscription.ends_at if subscription else None,
        trial=subscription is not None and subscription.source == Subscription.Source.TRIAL,
    )
    return Status(201, out)


def _owner_context(request, company_id: UUID):
    ctx = tenant_context(request, company_id)
    if ctx.role != Role.OWNER:
        raise HttpError(403, "Umowę powierzenia danych widzi i akceptuje właściciel firmy.")
    return ctx


def _data_agreement_out(ctx) -> DataAgreementOut:
    newest = ctx.qs(DataAgreementAcceptance).order_by("-version").first()
    return DataAgreementOut(
        current_version=data_agreement.CURRENT_VERSION,
        needed=newest is None or newest.version != data_agreement.CURRENT_VERSION,
        acceptance=newest and DataAgreementAcceptanceOut.from_orm(newest),
    )


@router.get("/companies/{company_id}/data-agreement", response={200: DataAgreementOut, 403: ErrorOut, 404: ErrorOut})
def company_data_agreement(request, company_id: UUID):
    """Who accepted the data processing agreement for the company, when and which version (the owner's screen)."""
    return _data_agreement_out(_owner_context(request, company_id))


@router.post(
    "/companies/{company_id}/data-agreement",
    response={200: DataAgreementOut, 400: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def accept_data_agreement(request, company_id: UUID, payload: DataAgreementIn):
    """Accept the data processing agreement for the company. Works also when the access has expired: the company's
    data is still kept, so it still needs the agreement."""
    ctx = _owner_context(request, company_id)
    if ctx.is_support:
        raise HttpError(403, "Umowę akceptuje właściciel firmy, nie zespół Grafikomatu.")
    data_agreement.check_version(payload.version)
    if not (ctx.user.first_name and ctx.user.last_name):
        raise HttpError(400, "Najpierw uzupełnij imię i nazwisko w „Twoje dane”. Zapisujemy je przy umowie.")
    data_agreement.accept(ctx.company, ctx.user)
    return _data_agreement_out(ctx)


@router.get("/me/invitations", response=list[MyInvitationOut])
def my_invitations(request):
    """Pending invitations for the logged-in phone number, from any company."""
    pending = (
        Invitation.objects.filter(  # tenant-ok: invitations addressed to my phone number
            phone_e164=request.user.phone_e164, status=InvitationStatus.PENDING
        )
        .select_related("company", "location", "invited_by")
        .order_by("created_at")
    )
    return [_my_invitation_out(invitation) for invitation in pending]


@router.post("/invitations/{invitation_id}/accept", response={200: MyInvitationOut, 404: ErrorOut, 409: ErrorOut})
def accept_invitation(request, invitation_id: UUID):
    """Join the location. Works only for the invited phone number; anyone else gets 404."""
    return _my_invitation_out(invitations.accept_invitation(invitation_id, request.user))


@router.post("/invitations/{invitation_id}/decline", response={200: MyInvitationOut, 404: ErrorOut, 409: ErrorOut})
def decline_invitation(request, invitation_id: UUID):
    return _my_invitation_out(invitations.decline_invitation(invitation_id, request.user))


@router.get("/locations/{location_id}/invitations", response={200: list[InvitationOut], 404: ErrorOut})
def location_invitations(request, location_id: UUID):
    """All invitations of a location, newest first (the manager sees who has not answered yet)."""
    ctx, location = context_for(request, Location, location_id)
    ctx.require_manager_of(location)
    rows = ctx.qs(Invitation).filter(location=location).prefetch_related("positions").order_by("-created_at")
    return [_invitation_out(invitation) for invitation in rows]


@router.post(
    "/locations/{location_id}/invitations",
    response={201: InvitationOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def invite_to_location(request, location_id: UUID, payload: InvitationIn):
    """Invite a person by phone number. No SMS is sent; they see the invitation after logging in."""
    ctx, location = context_for(request, Location, location_id)
    ctx.require_manager_of(location)
    ctx.require_writable()
    if payload.role == Role.MANAGER and ctx.role != Role.OWNER:
        raise HttpError(403, "Menedżera może zaprosić tylko właściciel firmy.")
    if payload.role == Role.OWNER and not ctx.is_support:
        raise HttpError(403, "Właściciela firmy zaprasza tylko zespół Grafikomatu.")
    try:
        phone = invitations.invitable_phone(payload.phone)
    except ValidationError as exc:
        raise HttpError(400, exc.messages[0]) from exc
    invitation = invitations.create_invitation(
        location,
        phone,
        payload.role,
        ctx.user,
        payload.first_name,
        payload.last_name,
        payload.position_ids,
    )
    return Status(201, _invitation_out(invitation))


def _check_region(region: str) -> None:
    if not is_phone_region(region):
        raise HttpError(400, "Nie znam tego kraju. Wybierz kraj z listy.")


@router.post(
    "/locations/{location_id}/invitations/read",
    response={200: PeopleListOut, 400: ErrorOut, 403: ErrorOut, 404: ErrorOut},
)
def read_people_list(
    request, location_id: UUID, text: Form[str] = "", file: File[UploadedFile] = None, region: Form[str] = "PL"
):
    """Find people in a pasted list or a file (CSV, XLSX, PDF) for a preview. Nothing is saved, the file neither.

    Read without the assistant: a row with a phone number is a person (or a header row says which column is
    what). Positions and locations are matched by name; each person says what stands in the way of inviting them.
    Numbers without a country code are from `region` (Poland unless the manager picks another country: a list of
    a Ukrainian crew, where Excel also drops the leading 0, so 050… arrives as a Polish-looking 50…).
    """
    ctx, location = context_for(request, Location, location_id)
    ctx.require_manager_of(location)
    _check_region(region)
    if file is not None:
        if file.size and file.size > people_list.MAX_FILE_BYTES:
            raise HttpError(400, people_list.TOO_BIG)
        rows = people_list.file_lines(file.name or "", file.read(people_list.MAX_FILE_BYTES + 1))
    else:
        if len(text) > people_list.MAX_TEXT:
            raise HttpError(400, "Lista jest za długa. Podziel ją na mniejsze części.")
        rows = people_list.text_lines(text)
    positions = {p.name: p.pk for p in ctx.qs(Position).filter(location=location, removed_at__isnull=True)}
    managed = {loc.name: loc.pk for loc in ctx.managed_locations().filter(archived_at__isnull=True)}
    found, skipped = people_list.find_people(rows, positions, managed, region)
    if not found:
        raise HttpError(
            400,
            "Nie znalazłem tu nikogo z numerem telefonu. Wpisz jedną osobę w wierszu: imię, nazwisko i numer.",
        )
    found = found[: invitations.MAX_PEOPLE]
    people = [
        invitations.Person(
            phone=row.phone,
            first_name=row.first_name,
            last_name=row.last_name,
            # A location found in the row has its own positions: those of this location do not apply there.
            position_ids=row.position_ids if row.location_id in (None, location.pk) else [],
            location_id=row.location_id,
        )
        for row in found
    ]
    invitations.check_people(ctx, location, people, region)
    return PeopleListOut(
        people=[_listed_out(person, row.unknown_positions) for person, row in zip(people, found, strict=True)],
        skipped_lines=skipped,
    )


@router.post(
    "/locations/{location_id}/invitations/many",
    response={200: InvitedPeopleOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut},
)
def invite_many(request, location_id: UUID, payload: PeopleIn):
    """Invite everyone on the list who can be invited (as employees); the others come back with the reason."""
    ctx, location = context_for(request, Location, location_id)
    ctx.require_manager_of(location)
    ctx.require_writable()
    _check_region(payload.region)
    people = [
        invitations.Person(
            phone=row.phone,
            first_name=row.first_name,
            last_name=row.last_name,
            position_ids=row.position_ids,
            location_id=row.location_id,
        )
        for row in payload.people
    ]
    invited, skipped = invitations.invite_people(ctx, location, people, payload.region)
    return InvitedPeopleOut(
        invited=[_invitation_out(invitation) for invitation in invited],
        skipped=[_listed_out(person) for person in skipped],
    )


@router.post(
    "/invitations/{invitation_id}/cancel",
    response={200: InvitationOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def cancel_invitation(request, invitation_id: UUID):
    """Take back an unanswered invitation: an employee's any manager of the location, a manager's only the owner, an
    owner's only the Grafikomat team, like sending them."""
    ctx, invitation = context_for(request, Invitation, invitation_id)
    ctx.require_manager_of(invitation.location)
    ctx.require_writable()
    if not invitations.may_decide(ctx, invitation.role):
        raise HttpError(403, invitations.CANCELLED_BY[invitation.role])
    return _invitation_out(invitations.cancel_invitation(invitation, ctx.user))


# --- Managers of a location: only the owner sees the list and changes it --------------------------------------


class ManagerOut(Schema):
    # The membership's id; `DELETE /locations/{id}/managers/{manager_id}` takes it.
    id: UUID
    first_name: str
    last_name: str
    phone: str
    # Their row on the location's people list, when they also work shifts here.
    employee_id: UUID | None
    # Other locations they run, and other ones they only work in: what is left once they stop running this one.
    also_manages: list[str]
    also_works_in: list[str]


class PromoteIn(Schema):
    employee_id: UUID


def _manager_out(membership: Membership, location: Location) -> ManagerOut:
    user = membership.user
    profile = getattr(membership, "employee_profile", None)
    works_in = []
    if profile is not None and profile.removed_at is None:
        works_in = [profile.home_location, *profile.extra_locations.all()]
    return ManagerOut(
        id=membership.pk,
        first_name=user.first_name,
        last_name=user.last_name,
        phone=user.shown_phone,
        employee_id=profile.pk if location in works_in else None,
        also_manages=sorted((loc.name for loc in membership.locations.all() if loc != location), key=polish_order),
        also_works_in=sorted((loc.name for loc in works_in if loc != location), key=polish_order),
    )


@router.get("/locations/{location_id}/managers", response={200: list[ManagerOut], 403: ErrorOut, 404: ErrorOut})
def location_managers(request, location_id: UUID):
    """Who runs the location besides the owner, by surname (owner only)."""
    ctx, location = context_for(request, Location, location_id)
    _require_owner(ctx)
    rows = sorted(managers.managers_of(location), key=lambda m: by_surname(m.user))
    return [_manager_out(membership, location) for membership in rows]


@router.post(
    "/locations/{location_id}/managers",
    response={201: ManagerOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def make_manager(request, location_id: UUID, payload: PromoteIn):
    """An employee of the location also runs it from now on, without another invitation (owner only)."""
    ctx, location = context_for(request, Location, location_id)
    _require_owner(ctx)
    ctx.require_writable()
    membership = managers.promote(ctx.get(EmployeeProfile, pk=payload.employee_id), location)
    return Status(201, _manager_out(membership, location))


@router.delete(
    "/locations/{location_id}/managers/{manager_id}",
    response={204: None, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def remove_manager(request, location_id: UUID, manager_id: UUID, leave: bool = False):
    """The person stops running the location (owner only); with `leave` they stop working shifts there too. Whoever
    has nothing left in the company loses access to it."""
    ctx, location = context_for(request, Location, location_id)
    _require_owner(ctx)
    ctx.require_writable()
    managers.take_role(ctx.get(Membership, pk=manager_id), location, ctx.user, leave=leave)
    return Status(204, None)


# --- The manager's panel: locations at a glance, adding and changing locations and groups ---------------------

PeriodKind = Literal["week", "month"]
PeriodStatusName = Literal["collecting", "draft", "published"]


class GroupOut(Schema):
    id: UUID
    name: str


class GroupIn(Schema):
    company_id: UUID
    name: str = Field(min_length=1, max_length=200)


class LocationIn(Schema):
    company_id: UUID
    name: str = Field(min_length=1, max_length=200)
    address: str = Field("", max_length=300)
    group_id: UUID | None = None
    schedule_period: PeriodKind = "month"
    availability_deadline_days: int = Field(7, ge=0, le=60)


class LocationUpdateIn(Schema):
    name: str | None = Field(None, min_length=1, max_length=200)
    address: str | None = Field(None, max_length=300)
    group_id: UUID | None = None
    schedule_period: PeriodKind | None = None
    availability_deadline_days: int | None = Field(None, ge=0, le=60)
    # "Przejęcie oddanej zmiany bez zatwierdzania" (a rule on the location's "Zasady" screen).
    handover_without_approval: bool | None = None
    # True archives the location (it keeps its history), False brings it back.
    archived: bool | None = None


class LocationOut(Schema):
    id: UUID
    name: str
    address: str
    group_id: UUID | None
    group_name: str | None
    schedule_period: PeriodKind
    availability_deadline_days: int
    handover_without_approval: bool
    archived: bool


class PeriodSummaryOut(Schema):
    id: UUID
    start: date
    end: date
    status: PeriodStatusName
    deadline: date
    availability_requested_at: datetime | None
    # Active employees who pressed "Gotowe" / have not yet.
    submitted: int
    missing: list[str]
    late_days: int
    # The newest schedule version (None: not arranged yet), a generation in progress, and manual changes that
    # arranging again would drop.
    latest_version_id: UUID | None
    latest_version_status: Literal["draft", "published", "superseded"] | None
    active_run_id: UUID | None
    manual_changes: int
    # Positions where one shift needs more experienced people than the location has (a warning before arranging).
    experienced_short: list[ExperiencedShortOut]


class LocationSummaryOut(LocationOut):
    employees: int
    pending_invitations: int
    # What a new location still lacks before the first schedule, in the order to do it (empty: ready).
    setup_missing: list[SetupStep]
    # The current or next period (the latest one when every period has ended); None: no period yet.
    period: PeriodSummaryOut | None


class SubscriptionSummaryOut(Schema):
    read_only: bool
    # Why it is read-only, in words for the manager ("" when it is not).
    read_only_message: str
    never_started: bool
    # Access comes from the free trial (no code entered yet).
    trial: bool
    days_left: int
    expiring_soon: bool


class ManagerOverviewOut(Schema):
    company_id: UUID
    company_name: str
    role: Literal["owner", "manager"]
    subscription: SubscriptionSummaryOut
    groups: list[GroupOut]
    locations: list[LocationSummaryOut]
    archived: list[LocationOut]


def _location_out(location: Location) -> LocationOut:
    return LocationOut(
        id=location.pk,
        name=location.name,
        address=location.address,
        group_id=location.group_id,
        group_name=location.group.name if location.group_id else None,
        schedule_period=location.schedule_period,
        availability_deadline_days=location.availability_deadline_days,
        handover_without_approval=location.handover_without_approval,
        archived=location.archived_at is not None,
    )


def _period_summary(ctx, location: Location, today: date) -> PeriodSummaryOut | None:
    from apps.availability.api import late_after
    from apps.availability.models import AvailabilityDay, AvailabilitySubmission
    from apps.scheduling.editing import latest_version, manual_changes
    from apps.scheduling.generation import ACTIVE
    from apps.scheduling.models import GenerationRun, SchedulePeriod
    from apps.staffing.models import EmployeeProfile, works_in_q

    periods = ctx.qs(SchedulePeriod).filter(location=location).select_related("location")
    period = periods.filter(end__gte=today).order_by("start").first() or periods.order_by("-start").first()
    if period is None:
        return None
    people = list(
        ctx.qs(EmployeeProfile)
        .filter(works_in_q(location), is_active=True)
        .select_related("membership__user")
        .order_by("pk")
    )
    people.sort(key=lambda p: by_surname(p.membership.user))
    latest = latest_version(period)
    done = set(ctx.qs(AvailabilitySubmission).filter(period=period).values_list("employee_id", flat=True))
    late = (
        ctx.qs(AvailabilityDay)
        .filter(employee__in=people, date__gte=period.start, date__lte=period.end, updated_at__gte=late_after(period))
        .exclude(source=AvailabilityDay.Source.MANAGER)  # the manager's own changes are no news to them
        .count()
    )
    return PeriodSummaryOut(
        id=period.pk,
        start=period.start,
        end=period.end,
        status=period.status,
        deadline=period.deadline,
        availability_requested_at=period.availability_requested_at,
        submitted=sum(1 for p in people if p.pk in done),
        missing=[p.membership.user.full_name or "Bez imienia" for p in people if p.pk not in done],
        late_days=late,
        latest_version_id=latest.pk if latest else None,
        latest_version_status=latest.status if latest else None,
        active_run_id=ctx.qs(GenerationRun)
        .filter(periods=period, status__in=ACTIVE)
        .order_by("-created_at")
        .values_list("pk", flat=True)
        .first(),
        manual_changes=manual_changes(latest),
        experienced_short=experienced_shortage(period.company_id, location.pk, period.start, period.end),
    )


@router.get("/manager/overview", response={200: ManagerOverviewOut, 403: ErrorOut, 404: ErrorOut})
def manager_overview(request, company_id: UUID):
    """The manager's start screen: every location they run, the state of its current period and who is missing."""
    from django.utils import timezone

    from apps.billing.services import subscription_state
    from apps.staffing.models import EmployeeProfile, works_in_q

    ctx = tenant_context(request, company_id)
    ctx.require_manager()
    today = timezone.localdate()
    managed = ctx.managed_locations().select_related("group")
    active = [loc for loc in managed if loc.archived_at is None]
    state = subscription_state(ctx.company.pk)
    missing = missing_steps(loc.pk for loc in active)
    summaries = []
    for location in active:
        summaries.append(
            LocationSummaryOut(
                **_location_out(location).dict(),
                employees=ctx.qs(EmployeeProfile).filter(works_in_q(location), is_active=True).count(),
                pending_invitations=ctx.qs(Invitation)
                .filter(location=location, status=InvitationStatus.PENDING)
                .count(),
                period=_period_summary(ctx, location, today),
                setup_missing=missing[location.pk],
            )
        )
    groups = ctx.qs(LocationGroup)
    if ctx.role != Role.OWNER:
        groups = groups.filter(pk__in=[loc.group_id for loc in managed if loc.group_id])
    return ManagerOverviewOut(
        company_id=ctx.company.pk,
        company_name=ctx.company.name,
        role=ctx.role,
        subscription=SubscriptionSummaryOut(
            read_only=state.read_only,
            read_only_message=state.read_only_message if state.read_only else "",
            never_started=state.ends_at is None,
            trial=state.trial,
            days_left=state.days_left,
            expiring_soon=state.expiring_soon,
        ),
        groups=[GroupOut(id=g.pk, name=g.name) for g in groups.order_by("name")],
        locations=summaries,
        archived=[_location_out(loc) for loc in managed if loc.archived_at is not None],
    )


def _require_owner(ctx) -> None:
    if ctx.role != Role.OWNER:
        raise HttpError(403, "To może zrobić tylko właściciel firmy.")


def _group_or_400(ctx, group_id: UUID | None) -> LocationGroup | None:
    if group_id is None:
        return None
    group = ctx.qs(LocationGroup).filter(pk=group_id).first()
    if group is None:
        raise HttpError(400, "Wybierz grupę z tej firmy.")
    return group


def _save_unique(obj, message: str) -> None:
    try:
        with transaction.atomic():
            obj.save()
    except IntegrityError as exc:
        raise HttpError(409, message) from exc


@router.post(
    "/groups", response={201: GroupOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut}
)
def create_group(request, payload: GroupIn):
    from apps.rules.defaults import add_good_practice_rules

    ctx = tenant_context(request, payload.company_id)
    _require_owner(ctx)
    ctx.require_writable()
    group = LocationGroup(company=ctx.company, name=payload.name.strip())
    if not group.name:
        raise HttpError(400, "Podaj nazwę grupy.")
    with transaction.atomic():
        _save_unique(group, "Grupa o tej nazwie już jest.")
        # A location created in the group gets no rules of its own, so without these nothing would hold there.
        add_good_practice_rules(group)
    return Status(201, GroupOut(id=group.pk, name=group.name))


@router.post(
    "/locations", response={201: LocationOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut}
)
def create_location(request, payload: LocationIn):
    """A new location starts with the good-practice rules switched on (or follows its group's rules)."""
    from apps.rules.defaults import add_good_practice_rules

    ctx = tenant_context(request, payload.company_id)
    _require_owner(ctx)
    ctx.require_writable()
    name = payload.name.strip()
    if not name:
        raise HttpError(400, "Podaj nazwę lokalu.")
    location = Location(
        company=ctx.company,
        name=name,
        address=payload.address.strip(),
        group=_group_or_400(ctx, payload.group_id),
        schedule_period=payload.schedule_period,
        availability_deadline_days=payload.availability_deadline_days,
    )
    with transaction.atomic():
        _save_unique(location, "Lokal o tej nazwie już jest w firmie.")
        if location.group_id is None:
            add_good_practice_rules(location)
    return Status(201, _location_out(location))


@router.get("/locations/{location_id}", response={200: LocationOut, 403: ErrorOut, 404: ErrorOut})
def location_detail(request, location_id: UUID):
    ctx, location = context_for(request, Location, location_id)
    ctx.require_manager_of(location)
    return _location_out(location)


@router.patch(
    "/locations/{location_id}",
    response={200: LocationOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def update_location(request, location_id: UUID, payload: LocationUpdateIn):
    """Name, address, group, period length, default deadline, handing over given-away shifts without approval;
    archiving (owner only) instead of deleting."""
    from django.utils import timezone

    ctx, location = context_for(request, Location, location_id)
    ctx.require_manager_of(location)
    ctx.require_writable()
    group_sent = "group_id" in payload.model_fields_set
    if payload.name is not None:
        location.name = payload.name.strip()
        if not location.name:
            raise HttpError(400, "Podaj nazwę lokalu.")
    if payload.address is not None:
        location.address = payload.address.strip()
    if group_sent:
        _require_owner(ctx)
        location.group = _group_or_400(ctx, payload.group_id)
    if payload.schedule_period is not None:
        location.schedule_period = payload.schedule_period
    if payload.availability_deadline_days is not None:
        location.availability_deadline_days = payload.availability_deadline_days
    if payload.handover_without_approval is not None:
        location.handover_without_approval = payload.handover_without_approval
    if payload.archived is not None:
        _require_owner(ctx)
        if payload.archived and location.archived_at is None:
            location.archived_at = timezone.now()
        elif not payload.archived:
            location.archived_at = None
    with transaction.atomic():
        if group_sent:
            # Locked, so two saves at once do not both copy the rules.
            before = ctx.qs(Location).select_for_update(no_key=True).get(pk=location.pk).group
            if before is not None and location.group is None:
                _leave_group(ctx, location, before)
            elif location.group is not None and location.group != before:
                if before is None:
                    _keep_switched_off(ctx, location)
                _join_group(ctx, location)
        _save_unique(location, "Lokal o tej nazwie już jest w firmie.")
    return _location_out(location)


def _leave_group(ctx, location: Location, group: LocationGroup) -> None:
    """Without the group the location keeps working as before: the group's rules and weights it was using become its
    own."""
    from apps.rules.models import RuleSetting, WeightProfile

    own = ctx.qs(RuleSetting).filter(location=location).values("rule_code")
    for rule in ctx.qs(RuleSetting).filter(group=group).exclude(rule_code__in=own):
        RuleSetting(
            company=ctx.company,
            location=location,
            rule_code=rule.rule_code,
            enabled=rule.enabled,
            is_hard=rule.is_hard,
            position=rule.position,
            # An inherited rule came after the location's own rules on the same place; keep that order.
            position_tiebreak=1000,
            params=rule.params,
        ).save()
    weights = ctx.qs(WeightProfile).filter(group=group).first()
    if weights is not None and not ctx.qs(WeightProfile).filter(location=location).exists():
        WeightProfile(
            company=ctx.company,
            location=location,
            manager_share=weights.manager_share,
            level_weights=weights.level_weights,
            rank_decay=weights.rank_decay,
            stability_penalty=weights.stability_penalty,
        ).save()


def _keep_switched_off(ctx, location: Location) -> None:
    """A location outside a group saves a rule that is off as no row at all. In a group that would mean "as in the
    group", so the starting rules its manager switched off are written down before it joins one."""
    from apps.rules.models import RuleSetting
    from engine.rules_catalog import RULES

    own = dict(ctx.qs(RuleSetting).filter(location=location).values_list("rule_code", "position"))
    shared = set(ctx.qs(RuleSetting).filter(group=location.group).values_list("rule_code", flat=True))
    off = [rule.code for rule in RULES if rule.default_enabled and rule.code in shared and rule.code not in own]
    for place, code in enumerate(off, start=max(own.values(), default=0) + 1):
        RuleSetting(company=ctx.company, location=location, rule_code=code, enabled=False, position=place).save()


def _join_group(ctx, location: Location) -> None:
    """A rule set exactly like in the new group, also its place, follows the group (as on the rules screen). So a
    location that left its group by mistake and comes back has the rules it had. The same goes for its weights."""
    from apps.rules.models import RuleSetting, WeightProfile
    from apps.rules.services import same_setting

    shared = {rule.rule_code: rule for rule in ctx.qs(RuleSetting).filter(group=location.group)}
    for own in ctx.qs(RuleSetting).filter(location=location, rule_code__in=shared):
        rule = shared[own.rule_code]
        if same_setting(rule, own) and rule.position == own.position:
            own.delete()
    weights = ("manager_share", "level_weights", "rank_decay", "stability_penalty")
    group_weights = ctx.qs(WeightProfile).filter(group=location.group).values(*weights).first()
    if group_weights is not None:
        ctx.qs(WeightProfile).filter(location=location, **group_weights).delete()


@router.delete("/groups/{group_id}", response={204: None, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut})
def delete_group(request, group_id: UUID):
    """Delete a location group (owner only). Its locations stay, without a group, and keep working as before:
    each one gets the group's rules and weights it was using as its own."""
    ctx, group = context_for(request, LocationGroup, group_id)
    _require_owner(ctx)
    ctx.require_writable()
    with transaction.atomic():
        # The company first, like everything that holds several locations at once (the assistant's plan for them).
        lock_company(ctx.company.pk)
        for location in ctx.qs(Location).select_for_update(no_key=True).filter(group=group).order_by("pk"):
            _leave_group(ctx, location, group)
        group.delete()  # locations: group -> NULL; the group's own rules and weights go with it
    return Status(204, None)


@router.delete(
    "/locations/{location_id}", response={204: None, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut}
)
def delete_location(request, location_id: UUID):
    """Delete a location added by mistake (owner only): one without employees and without any schedule period.
    A location that has worked is archived instead, so its schedules and hours stay."""
    from apps.scheduling.models import SchedulePeriod
    from apps.staffing.models import EmployeeProfile, works_in_q

    ctx, location = context_for(request, Location, location_id)
    _require_owner(ctx)
    ctx.require_writable()
    if ctx.qs(SchedulePeriod).filter(location=location).exists():
        raise HttpError(409, "Ten lokal ma już grafiki, więc nie można go usunąć. Przenieś go do archiwum.")
    if ctx.qs(EmployeeProfile).filter(works_in_q(location), removed_at__isnull=True).exists():
        raise HttpError(409, "Najpierw usuń pracowników tego lokalu (zakładka „Pracownicy”).")
    try:
        with transaction.atomic():
            location.delete()
    except RestrictedError as exc:
        raise HttpError(
            409, "Ludzie z tego lokalu mają zmiany w dawnych grafikach. Przenieś lokal do archiwum."
        ) from exc
    return Status(204, None)
