from django.contrib import admin

from apps.core.admin_base import column, hours, person, person_search
from apps.scheduling.models import (
    Assignment,
    AssignmentEvent,
    GenerationRun,
    SchedulePeriod,
    ScheduleVersion,
    Shift,
)
from apps.tenancy.admin_base import CompanyOwnedAdmin


@admin.register(SchedulePeriod)
class SchedulePeriodAdmin(CompanyOwnedAdmin):
    list_display = ("start", "end", "location", "status")
    list_filter = ("status", "company", "location")
    list_select_related = ("location",)
    search_fields = ("location__name", "company__name")


@admin.register(ScheduleVersion)
class ScheduleVersionAdmin(CompanyOwnedAdmin):
    list_display = ("created_at", "period", "number", "status", "is_complete", "published_at")
    list_filter = ("status", "company")
    list_select_related = ("period__location",)
    search_fields = ("period__location__name", "company__name")
    raw_id_fields = ("period", "from_run", "created_by")


def in_version(path: str):
    """The schedule version of a shift: each version has shifts of its own, so the same shift is on the lists of shifts
    and assignments once for every version."""

    @admin.display(description="wersja grafiku", ordering=f"{path}__number")
    def cell(obj):
        version = obj.shift.version if path == "shift__version" else obj.version
        return f"{version.number}, {version.get_status_display()}"

    return cell


@admin.register(Shift)
class ShiftAdmin(CompanyOwnedAdmin):
    list_ordering = ("-date", "-start_at")
    list_display = (
        "date",
        hours("start_at", "end_at"),
        column("position__name", "stanowisko"),
        "shift_type",
        in_version("version"),
        "location",
    )
    list_filter = ("version__status", "company")
    list_select_related = ("location", "shift_type", "position", "version")
    search_fields = ("position__name", "location__name", "company__name")
    raw_id_fields = ("version", "shift_type", "position")
    date_hierarchy = "date"


@admin.register(Assignment)
class AssignmentAdmin(CompanyOwnedAdmin):
    list_ordering = ("-shift__date", "-shift__start_at")
    list_display = (
        column("shift__date", "dzień"),
        hours("shift__start_at", "shift__end_at"),
        column("shift__position__name", "stanowisko"),
        person("employee__membership__user", "pracownik", empty="nikt"),
        in_version("shift__version"),
        column("shift__location", "lokal"),
    )
    list_filter = ("shift__version__status", "pinned", "borrowed", "company")
    list_select_related = (
        "shift__position",
        "shift__version",
        "shift__location",
        "employee__membership__user",
    )
    search_fields = (*person_search("employee__membership__user"), "shift__location__name", "company__name")
    raw_id_fields = ("shift", "employee")


@admin.register(AssignmentEvent)
class AssignmentEventAdmin(CompanyOwnedAdmin):
    list_display = (
        "at",
        "day",
        person("from_employee__membership__user", "kto wcześniej"),
        person("to_employee__membership__user", "kto teraz"),
        "reason",
        "location",
    )
    list_filter = ("reason", "company")
    list_select_related = ("location", "from_employee__membership__user", "to_employee__membership__user")
    search_fields = (
        *person_search("from_employee__membership__user"),
        *person_search("to_employee__membership__user"),
        "location__name",
        "company__name",
    )
    raw_id_fields = ("period", "from_employee", "to_employee", "by")

    @admin.display(description="dzień zmiany", ordering="slot_key")
    def day(self, event: AssignmentEvent) -> str:
        """The place's key starts with its date (`problem_builder.slot_key`); the whole key is on the object's page."""
        return event.slot_key[:10]


@admin.register(GenerationRun)
class GenerationRunAdmin(CompanyOwnedAdmin):
    list_display = ("created_at", "status", "solver_status", "location", "group", "company", "seconds")
    list_filter = ("status", "solver_status", "company")
    list_select_related = ("location", "group")
    search_fields = ("location__name", "group__name", "company__name")
    raw_id_fields = ("requested_by", "periods")

    @admin.display(description="czas (s)", ordering="time_ms")
    def seconds(self, run: GenerationRun) -> str | None:
        return None if run.time_ms is None else f"{run.time_ms / 1000:.1f}".replace(".", ",")
