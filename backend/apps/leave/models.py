"""Leave ("urlop"): days an employee marked "nie mogę" ahead of the manager's request for availability and called leave.

The calendar stays the only thing the generator reads: every day of a waiting or approved leave is "nie mogę" there
(`services.guard`, `services.release` keep it so). A leave adds what the days are and what the manager decided.
"""

from datetime import date

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.staffing.models import EmployeeProfile
from apps.tenancy.base import CompanyOwnedModel


class LeaveRequest(CompanyOwnedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "czeka na kierownika"
        APPROVED = "approved", "zatwierdzony"
        REJECTED = "rejected", "odrzucony"
        # Withdrawn by the employee, or a manager opened all its days in the calendar.
        CANCELLED = "cancelled", "wycofany"

    # A day is in at most one of these (checked under the person's lock).
    ACTIVE = (Status.PENDING, Status.APPROVED)

    company_from = "employee"

    # The constraints of `employee` and `decided_by` are written by hand in migration 0001 (`db_constraint=False` only
    # keeps Django from adding its own): the database itself deletes or empties them. So a version of the code from
    # before this table, put back in an emergency, can still remove a person or an account.
    employee = models.ForeignKey(EmployeeProfile, on_delete=models.CASCADE, db_constraint=False, related_name="leaves")
    # In order, not always one after another: "4–8 i 11–15 lutego" is one question and one decision.
    # ISO dates, as in notifications; `dates` reads them.
    days = models.JSONField("dni")
    first_day = models.DateField("pierwszy dzień", editable=False)
    last_day = models.DateField("ostatni dzień", editable=False)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(default=timezone.now)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        db_constraint=False,
        null=True,
        blank=True,
        related_name="+",
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    # Approved by the location's setting "Automatyczne zatwierdzanie urlopów", not by a person (`decided_by` is empty).
    # `db_default` for the same reason as above.
    auto_approved = models.BooleanField("zatwierdzony automatycznie", default=False, db_default=False)

    class Meta:
        verbose_name = "urlop"
        verbose_name_plural = "urlopy"
        ordering = ["first_day", "created_at"]
        indexes = [models.Index(fields=["employee", "status"])]

    @property
    def dates(self) -> list[date]:
        return [date.fromisoformat(day) for day in self.days]

    def set_dates(self, dates) -> None:
        """At least one day. The caller saves."""
        dates = sorted(set(dates))
        self.days = [day.isoformat() for day in dates]
        self.first_day, self.last_day = dates[0], dates[-1]

    def __str__(self) -> str:
        return f"{self.employee}: {self.first_day:%d.%m}–{self.last_day:%d.%m.%Y} ({self.get_status_display()})"
