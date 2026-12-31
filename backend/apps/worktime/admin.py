from django.contrib import admin

from apps.core.admin_base import hours, person, person_search
from apps.tenancy.admin_base import CompanyOwnedAdmin
from apps.worktime.models import HoursChange


@admin.register(HoursChange)
class HoursChangeAdmin(CompanyOwnedAdmin):
    list_display = (
        "created_at",
        person("employee__membership__user", "pracownik"),
        "date",
        hours("planned_start_at", "planned_end_at", "w grafiku"),
        hours("start_at", "end_at", "naprawdę"),
        "status",
        "location",
    )
    list_filter = ("status", "by_manager", "company")
    list_select_related = ("employee__membership__user", "location")
    search_fields = (*person_search("employee__membership__user"), "location__name", "company__name")
    raw_id_fields = ("location", "period", "employee", "requested_by", "decided_by", "source_request")
