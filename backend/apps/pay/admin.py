from django.contrib import admin
from django.db.models import F

from apps.core.admin_base import column, hours, person, person_search
from apps.pay.models import PaySupplement, PersonalRate, PositionRate
from apps.tenancy.admin_base import CompanyOwnedAdmin

# The latest change first; what has been so from the start (no date) last.
LATEST_FIRST = F("valid_from").desc(nulls_last=True)
VALID_FROM = column("valid_from", "od dnia", empty="od początku")


@admin.register(PositionRate)
class PositionRateAdmin(CompanyOwnedAdmin):
    list_ordering = (LATEST_FIRST, "company", "position")
    list_display = (
        column("position__name", "stanowisko"),
        "hourly_rate",
        VALID_FROM,
        column("position__location", "lokal"),
    )
    list_select_related = ("position__location",)
    search_fields = ("position__name", "position__location__name", "company__name")
    raw_id_fields = ("position",)


@admin.register(PersonalRate)
class PersonalRateAdmin(CompanyOwnedAdmin):
    list_ordering = (LATEST_FIRST, "company", "position")
    list_display = (
        person("employee__membership__user", "pracownik"),
        column("position__name", "stanowisko"),
        "hourly_rate",
        VALID_FROM,
        column("position__location", "lokal"),
    )
    list_select_related = ("employee__membership__user", "position__location")
    search_fields = (*person_search("employee__membership__user"), "position__location__name", "company__name")
    raw_id_fields = ("employee", "position")


@admin.register(PaySupplement)
class PaySupplementAdmin(CompanyOwnedAdmin):
    list_ordering = (LATEST_FIRST, "company", "location", "start_time")
    list_display = ("name", hours("start_time", "end_time"), "value", "kind", VALID_FROM, "valid_until", "location")
    list_select_related = ("location",)
    search_fields = ("name", "location__name", "company__name")
    raw_id_fields = ("location",)
    filter_horizontal = ("positions",)
