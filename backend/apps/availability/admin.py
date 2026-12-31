from django.contrib import admin

from apps.availability.models import AvailabilityDay, AvailabilityPattern, AvailabilitySubmission, TextRequest
from apps.core.admin_base import NO_VALUE, column, hours, person, person_search, span
from apps.tenancy.admin_base import CompanyOwnedAdmin

EMPLOYEE = person("employee__membership__user", "pracownik")
EMPLOYEE_SEARCH = (*person_search("employee__membership__user"), "company__name")
HOME_LOCATION = column("employee__home_location", "lokal główny")


@admin.register(AvailabilityDay)
class AvailabilityDayAdmin(CompanyOwnedAdmin):
    # A mark changed now is what is new, not the furthest day somebody marked.
    list_ordering = ("-updated_at", "-date")
    list_display = (
        "updated_at",
        EMPLOYEE,
        "date",
        "state",
        "hours",
        "source",
        HOME_LOCATION,
    )
    list_filter = ("state", "source", "company")
    list_select_related = ("employee__membership__user", "employee__home_location")
    search_fields = EMPLOYEE_SEARCH
    raw_id_fields = ("employee",)
    date_hierarchy = "date"

    @admin.display(description="godziny", ordering="from_time", empty_value=NO_VALUE)
    def hours(self, day: AvailabilityDay) -> str | None:
        windows = (span(day.from_time, day.to_time), span(day.from_time_2, day.to_time_2))
        return (" albo " if day.one_shift else " lub ").join(filter(None, windows)) or None


@admin.register(AvailabilityPattern)
class AvailabilityPatternAdmin(CompanyOwnedAdmin):
    list_display = (
        "created_at",
        EMPLOYEE,
        "weekday",
        "state",
        hours("from_time", "to_time"),
        "repeat_until",
        HOME_LOCATION,
    )
    list_select_related = ("employee__membership__user", "employee__home_location")
    search_fields = EMPLOYEE_SEARCH
    raw_id_fields = ("employee",)


@admin.register(AvailabilitySubmission)
class AvailabilitySubmissionAdmin(CompanyOwnedAdmin):
    list_display = ("submitted_at", EMPLOYEE, "period", "by_manager")
    list_select_related = ("employee__membership__user", "period__location")
    search_fields = (*EMPLOYEE_SEARCH, "period__location__name")
    raw_id_fields = ("employee", "period")


@admin.register(TextRequest)
class TextRequestAdmin(CompanyOwnedAdmin):
    list_display = (
        "created_at",
        EMPLOYEE,
        column("text", "treść", chars=100),
        column("reply", "odpowiedź asystenta", chars=140),
        "status",
        column("location", "lokal", sort="employee__home_location"),
    )
    list_filter = ("status", "unread_reason", "manager_priority", "manager_rejected", "company")
    readonly_fields = ("assistant_answer",)
    list_select_related = ("employee__membership__user", "employee__home_location", "period__location")
    search_fields = ("text", *EMPLOYEE_SEARCH)
    # Selects of other requests would hold every message of every company.
    raw_id_fields = ("employee", "period", "answer_to", "supersedes", "pauses", "ended_by")
