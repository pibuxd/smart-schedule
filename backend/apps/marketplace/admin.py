from django.contrib import admin

from apps.core.admin_base import column, person, person_search
from apps.marketplace.models import ShiftClaim, ShiftOffer
from apps.tenancy.admin_base import CompanyOwnedAdmin


@admin.register(ShiftOffer)
class ShiftOfferAdmin(CompanyOwnedAdmin):
    list_display = (
        "created_at",
        person("offered_by__membership__user", "kto oddaje"),
        column("assignment__shift", "zmiana", sort="assignment__shift__start_at"),
        "status",
        column("assignment__shift__location", "lokal"),
    )
    list_filter = ("status", "company")
    list_select_related = (
        "offered_by__membership__user",
        "assignment__shift__location",
        "assignment__shift__position",
    )
    search_fields = (
        *person_search("offered_by__membership__user"),
        "assignment__shift__location__name",
        "company__name",
    )
    raw_id_fields = ("assignment", "offered_by")


@admin.register(ShiftClaim)
class ShiftClaimAdmin(CompanyOwnedAdmin):
    list_display = (
        "created_at",
        person("employee__membership__user", "kto chce wziąć"),
        column("offer__assignment__shift", "zmiana", sort="offer__assignment__shift__start_at"),
        person("offer__offered_by__membership__user", "od kogo"),
        "status",
        column("offer__assignment__shift__location", "lokal"),
    )
    list_filter = ("status", "company")
    list_select_related = (
        "employee__membership__user",
        "offer__offered_by__membership__user",
        "offer__assignment__shift__location",
        "offer__assignment__shift__position",
    )
    search_fields = (
        *person_search("employee__membership__user"),
        "offer__assignment__shift__location__name",
        "company__name",
    )
    raw_id_fields = ("offer", "employee", "decided_by")
