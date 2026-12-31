from django.contrib import admin

from apps.deletions.models import Deletion
from apps.tenancy.admin_base import CompanyOwnedAdmin


@admin.register(Deletion)
class DeletionAdmin(CompanyOwnedAdmin):
    """Who deleted what and who restored it. The copy of the deleted rows is not shown: it holds people's data."""

    list_display = ("kind", "company", "location", "via", "deleted_by", "deleted_at", "restored_by", "restored_at")
    list_filter = ("company", "kind", "via")
    exclude = ("payload", "needs")
    raw_id_fields = ("location", "employee", "deleted_by", "restored_by")

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False
