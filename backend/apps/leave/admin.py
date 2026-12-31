from django.contrib import admin

from apps.leave.models import LeaveRequest
from apps.tenancy.admin_base import CompanyOwnedAdmin


@admin.register(LeaveRequest)
class LeaveRequestAdmin(CompanyOwnedAdmin):
    list_display = ("employee", "first_day", "last_day", "status", "created_at")
    list_filter = ("company", "status")
    raw_id_fields = ("employee", "decided_by")
