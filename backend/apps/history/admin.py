from django.contrib import admin

from apps.history.models import ChangeRecord
from apps.tenancy.admin_base import CompanyOwnedAdmin


@admin.register(ChangeRecord)
class ChangeRecordAdmin(CompanyOwnedAdmin):
    """Only for reading: the history is never corrected."""

    list_display = ("at", "kind", "company", "location", "by", "by_role", "via")
    list_filter = ("company", "kind", "via")
    list_select_related = ("company", "location", "by")
    raw_id_fields = ("location", "group", "employee", "invitation", "command", "by")

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False
