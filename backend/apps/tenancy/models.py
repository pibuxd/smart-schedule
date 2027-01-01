"""Companies, location groups, locations, memberships and invitations."""

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.tenancy.base import CompanyOwnedModel, UUIDModel


class Company(UUIDModel):
    name = models.CharField("nazwa", max_length=200)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "firma"
        verbose_name_plural = "firmy"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class LocationGroup(CompanyOwnedModel):
    name = models.CharField("nazwa", max_length=200)

    class Meta:
        verbose_name = "grupa lokali"
        verbose_name_plural = "grupy lokali"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["company", "name"], name="location_group_unique_name")]

    def __str__(self) -> str:
        return self.name


class SchedulePeriodKind(models.TextChoices):
    WEEK = "week", "tydzień"
    MONTH = "month", "miesiąc"


class Location(CompanyOwnedModel):
    company_from = "group"

    name = models.CharField("nazwa", max_length=200)
    address = models.CharField("adres", max_length=300, blank=True)
    group = models.ForeignKey(
        LocationGroup, on_delete=models.SET_NULL, null=True, blank=True, related_name="locations", verbose_name="grupa"
    )
    timezone = models.CharField("strefa czasowa", max_length=64, default="Europe/Warsaw")
    schedule_period = models.CharField(
        "okres grafiku", max_length=8, choices=SchedulePeriodKind.choices, default=SchedulePeriodKind.MONTH
    )
    availability_deadline_days = models.PositiveSmallIntegerField("termin dyspozycji (dni przed okresem)", default=7)
    # "Przejęcie oddanej zmiany bez zatwierdzania": "Weź zmianę" moves a given-away shift of this location at once
    # (still only when the validator finds no new hard problem); off = the manager approves each one.
    handover_without_approval = models.BooleanField("przejęcie oddanej zmiany bez zatwierdzania", default=False)
    # "Automatyczne zatwierdzanie urlopów": a leave of somebody whose main location this is waits for no manager, unless
    # `leave.services.why_it_waits` says otherwise. `db_default`: a version of the code from before this column, put
    # back in an emergency, can still add a location.
    leave_without_approval = models.BooleanField("automatyczne zatwierdzanie urlopów", default=False, db_default=False)
    # An archived location keeps its history but drops out of the manager's lists and of generation.
    archived_at = models.DateTimeField("zarchiwizowany", null=True, blank=True)

    class Meta:
        verbose_name = "lokal"
        verbose_name_plural = "lokale"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["company", "name"], name="location_unique_name")]

    def __str__(self) -> str:
        return self.name


class Role(models.TextChoices):
    OWNER = "owner", "właściciel"
    MANAGER = "manager", "menedżer"
    EMPLOYEE = "employee", "pracownik"


class Membership(CompanyOwnedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField("rola", max_length=16, choices=Role.choices, default=Role.EMPLOYEE)
    locations = models.ManyToManyField(
        Location,
        blank=True,
        related_name="managers",
        verbose_name="lokale menedżera",
        help_text="Lokale, którymi zarządza menedżer. Właściciel zarządza wszystkimi.",
    )
    # The Grafikomat team's access (`User.is_support`): an owner nobody in the company sees: not in lists, history
    # names ("Zespół Grafikomatu"), notifications or owner handovers. Gives access only while the account keeps
    # `is_support`; accepting an invitation makes it an ordinary membership.
    hidden = models.BooleanField("ukryte (zespół Grafikomatu)", default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "członkostwo"
        verbose_name_plural = "członkostwa"
        constraints = [models.UniqueConstraint(fields=["user", "company"], name="membership_unique_user_company")]

    def __str__(self) -> str:
        return f"{self.user} – {self.get_role_display()}"

    @property
    def is_manager(self) -> bool:
        return self.role in (Role.OWNER, Role.MANAGER)


class InvitationStatus(models.TextChoices):
    PENDING = "pending", "oczekuje"
    ACCEPTED = "accepted", "przyjęte"
    DECLINED = "declined", "odrzucone"
    CANCELLED = "cancelled", "anulowane"


class Invitation(CompanyOwnedModel):
    company_from = "location"

    location = models.ForeignKey(Location, on_delete=models.CASCADE, related_name="invitations")
    phone_e164 = models.CharField("numer telefonu", max_length=16, db_index=True)
    # Typed by the manager, so the invited person does not have to; copied to the account on acceptance
    # only when the account has no name yet.
    first_name = models.CharField("imię", max_length=80, blank=True)
    last_name = models.CharField("nazwisko", max_length=120, blank=True)
    # An owner is invited only by the Grafikomat team, which sets a new company up before handing it over.
    role = models.CharField("rola", max_length=16, choices=Role.choices, default=Role.EMPLOYEE)
    # Positions the person gets in this location on acceptance (employees only), e.g. from a list of people.
    positions = models.ManyToManyField("staffing.Position", blank=True, related_name="+", verbose_name="stanowiska")
    status = models.CharField(max_length=16, choices=InvitationStatus.choices, default=InvitationStatus.PENDING)
    invited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "zaproszenie"
        verbose_name_plural = "zaproszenia"
        constraints = [
            models.UniqueConstraint(
                fields=["location", "phone_e164"],
                condition=models.Q(status="pending"),
                name="invitation_one_pending_per_location_phone",
            ),
            models.CheckConstraint(
                condition=models.Q(status="pending", decided_at__isnull=True)
                | (~models.Q(status="pending") & models.Q(decided_at__isnull=False)),
                name="invitation_decided_at_matches_status",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.phone_e164} → {self.location} ({self.get_status_display()})"


class DataAgreementAcceptance(CompanyOwnedModel):
    """An owner accepted the data processing agreement (GDPR art. 28) for the company: the proof of who, when, which
    version and for which business. The names are copies from that moment, and the row outlives the
    person's account. Written only by `apps/tenancy/data_agreement.py`, never changed."""

    version = models.CharField("wersja umowy", max_length=10)
    accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
        verbose_name="konto, które zaakceptowało",
    )
    accepted_by_name = models.CharField("kto zaakceptował", max_length=201)
    company_name = models.CharField("nazwa firmy", max_length=200)
    accepted_at = models.DateTimeField("kiedy", default=timezone.now)

    class Meta:
        verbose_name = "akceptacja umowy powierzenia"
        verbose_name_plural = "akceptacje umowy powierzenia"
        ordering = ["-accepted_at"]
        constraints = [models.UniqueConstraint(fields=["company", "version"], name="data_agreement_once_per_version")]

    def __str__(self) -> str:
        return f"{self.company_name}, wersja {self.version}"
