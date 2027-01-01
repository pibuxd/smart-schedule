from django.contrib import admin

from apps.core.admin_base import column, person, person_search
from apps.leave.models import LeaveRequest
from apps.tenancy.admin_base import CompanyOwnedAdmin


@admin.register(LeaveRequest)
class LeaveRequestAdmin(CompanyOwnedAdmin):
    list_display = (
        "created_at",
        person("employee__membership__user", "pracownik"),
        "first_day",
        "last_day",
        "status",
        "auto_approved",
        column("employee__home_location", "lokal główny"),
    )
    list_filter = ("status", "auto_approved", "company")
    list_select_related = ("employee__membership__user", "employee__home_location")
    search_fields = (
        *person_search("employee__membership__user"),
        "employee__home_location__name",
        "company__name",
    )
    raw_id_fields = ("employee", "decided_by")
