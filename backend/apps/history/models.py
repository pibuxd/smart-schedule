"""Who changed what in a company, one row per change ("Historia zmian", docs/plan.md 91). Rows are only ever added:
nothing in the app changes or removes one, whether the change came from a screen or from an accepted plan of the
assistant."""

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.utils import timezone

from apps.staffing.models import EmployeeProfile
from apps.tenancy.base import CompanyOwnedModel
from apps.tenancy.models import Invitation, Location, LocationGroup


class ChangeRecord(CompanyOwnedModel):
    class Via(models.TextChoices):
        SCREEN = "screen", "na ekranie"
        ASSISTANT = "assistant", "przez asystenta"

    class ByRole(models.TextChoices):
        OWNER = "owner", "właściciel"
        MANAGER = "manager", "kierownik"
        SUPPORT = "support", "Zespół Grafikomatu"

    at = models.DateTimeField("kiedy", default=timezone.now)
    by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+", verbose_name="kto"
    )
    # At that moment: a manager may be an owner later.
    by_role = models.CharField("jako", max_length=16, choices=ByRole.choices, blank=True, default="")
    via = models.CharField("skąd", max_length=16, choices=Via.choices, default=Via.SCREEN)
    # The message of the chat whose plan was accepted. The messages go after their time, the record stays.
    command = models.ForeignKey(
        "assistant.AssistantCommand", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    kind = models.CharField("rodzaj", max_length=32)
    # Whose managers may see it: of the location, or of the locations of the group. Both empty: only the owner.
    location = models.ForeignKey(
        Location, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="lokal"
    )
    group = models.ForeignKey(
        LocationGroup, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="grupa"
    )
    # The person it is about. The name is read when the list is shown, never written here, so it goes together with
    # a deleted account.
    employee = models.ForeignKey(
        EmployeeProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="osoba"
    )
    invitation = models.ForeignKey(Invitation, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    # What the title needs (`words.title`): names of positions, dates. Never a person's name or number.
    facts = models.JSONField("opis", default=dict, blank=True, encoder=DjangoJSONEncoder)
    # [{"what", "before", "after"}], in the words of that moment.
    changes = models.JSONField("zmiany", default=list, blank=True, encoder=DjangoJSONEncoder)

    class Meta:
        verbose_name = "zmiana"
        verbose_name_plural = "historia zmian"
        ordering = ["-at"]
        indexes = [models.Index(fields=["company", "-at"]), models.Index(fields=["location", "-at"])]

    def __str__(self) -> str:
        return f"{self.kind} ({self.at:%d.%m.%Y %H:%M})"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError("Wpisu w historii zmian nie da się zmienić.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("Wpisu w historii zmian nie da się usunąć.")
