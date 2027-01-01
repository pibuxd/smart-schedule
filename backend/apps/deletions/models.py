"""What was deleted in a company and can still come back ("Usunięte", docs/plan.md, section 87).

A deletion really deletes: the live tables never hold rows that are "deleted but kept", so no screen and no query has
to know about this. What went is copied here first, in one row per deletion, and stays for `KEEP`. Restoring puts the
rows back with the ids they had (`snapshot.py`), unless something newer is in the way. After `KEEP` the copy is erased
and only the entry stays: what kind of thing, where, who deleted it, who restored it.
"""

from datetime import timedelta

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.utils import timezone

from apps.staffing.models import EmployeeProfile
from apps.tenancy.base import CompanyOwnedModel
from apps.tenancy.models import Location

# How long a deleted thing can be restored.
KEEP = timedelta(hours=24)
# How long the entry without the data stays on the list (who deleted what, who restored it).
KEEP_ENTRY = timedelta(days=365)


def _expiry():
    return timezone.now() + KEEP


class Deletion(CompanyOwnedModel):
    class Via(models.TextChoices):
        SCREEN = "screen", "na ekranie"
        ASSISTANT = "assistant", "przez asystenta"

    kind = models.CharField("co", max_length=32)
    # Whose managers may restore it. Empty (the location itself is gone, or the thing belongs to the whole company):
    # only the owner.
    location = models.ForeignKey(
        Location, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="lokal"
    )
    # The person it is about (their own rate). Their name is read from the profile when the list is shown, never
    # stored here, so it follows "Osoba usunięta".
    employee = models.ForeignKey(
        EmployeeProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="osoba"
    )
    # What the list says about it: dates, numbers, names of positions. Never a person's name or words.
    facts = models.JSONField("opis", default=dict, encoder=DjangoJSONEncoder)
    # What restoring needs (`snapshot.py`); None once restored or after `KEEP`.
    payload = models.JSONField("dane", null=True, blank=True, encoder=DjangoJSONEncoder)
    # Ids of rows outside the payload that it cannot come back without (a position of the deleted shifts).
    needs = models.JSONField("potrzebuje", default=list)
    via = models.CharField("jak", max_length=16, choices=Via.choices, default=Via.SCREEN)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+", verbose_name="usunął"
    )
    deleted_at = models.DateTimeField("usunięto", default=timezone.now)
    expires_at = models.DateTimeField("do przywrócenia do", default=_expiry)
    restored_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="przywrócił",
    )
    restored_at = models.DateTimeField("przywrócono", null=True, blank=True)

    class Meta:
        verbose_name = "usunięta rzecz"
        verbose_name_plural = "usunięte rzeczy"
        ordering = ["-deleted_at"]
        indexes = [models.Index(fields=["company", "-deleted_at"])]

    def __str__(self) -> str:
        return f"{self.kind} ({self.deleted_at:%d.%m.%Y %H:%M})"

    def restorable(self, now=None) -> bool:
        return self.restored_at is None and self.payload is not None and self.expires_at > (now or timezone.now())
