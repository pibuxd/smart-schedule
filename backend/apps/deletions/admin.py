from django.contrib import admin

from apps.core.admin_base import person, person_search
from apps.deletions.models import Deletion
from apps.tenancy.admin_base import CompanyOwnedAdmin

# A kind without a name here is shown by its code.
KIND_NAMES = {
    "schedule": "grafik",
    "period": "okres grafiku",
    "position_rate": "stawka stanowiska",
    "personal_rate": "własna stawka osoby",
    "supplement": "dodatek do stawki",
    "position": "stanowisko",
    "shift_type": "rodzaj zmiany",
    "closure": "dzień zamknięcia",
    "shift_set": "zestaw zapasowy zmian",
    "group": "grupa lokali",
    "location": "lokal",
    "person": "osoba usunięta z lokalu",
    "manager": "rola kierownika",
}


class KindFilter(admin.SimpleListFilter):
    title = "co"
    parameter_name = "kind"

    def lookups(self, request, model_admin):
        return KIND_NAMES.items()

    def queryset(self, request, queryset):
        return queryset.filter(kind=self.value()) if self.value() else queryset


@admin.register(Deletion)
class DeletionAdmin(CompanyOwnedAdmin):
    """Who deleted what and who restored it. The copy of the deleted rows is not shown: it holds people's data."""

    list_ordering = ("-deleted_at",)
    list_display = (
        "deleted_at",
        "kind_name",
        person("deleted_by", "kto usunął"),
        "via",
        "restored_at",
        person("restored_by", "kto przywrócił"),
        "location",
    )
    list_filter = (KindFilter, "via", "company")
    list_select_related = ("location", "deleted_by", "restored_by")
    search_fields = (*person_search("deleted_by"), "location__name", "company__name")
    exclude = ("payload", "needs")
    raw_id_fields = ("location", "employee", "deleted_by", "restored_by")

    @admin.display(description="co", ordering="kind")
    def kind_name(self, deletion: Deletion) -> str:
        return KIND_NAMES.get(deletion.kind, deletion.kind)

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False
