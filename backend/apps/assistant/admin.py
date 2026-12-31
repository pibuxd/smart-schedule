from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import path
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.text import Truncator

from apps.assistant import costs
from apps.assistant.models import AssistantCommand, AssistantUsage, ManagerInstruction
from apps.core.admin_base import NO_VALUE, column, person, person_search
from apps.core.csv_file import csv_file
from apps.tenancy.admin_base import CompanyOwnedAdmin


@admin.register(ManagerInstruction)
class ManagerInstructionAdmin(CompanyOwnedAdmin):
    list_display = ("created_at", person("employee__membership__user", "kogo dotyczy"), "position", "location")
    list_select_related = ("location", "employee__membership__user")
    search_fields = (*person_search("employee__membership__user"), "location__name", "company__name")
    raw_id_fields = ("location", "rule_set", "employee", "created_by")


@admin.register(AssistantCommand)
class AssistantCommandAdmin(CompanyOwnedAdmin):
    list_display = ("created_at", column("text", "polecenie", chars=100), "reply", "status", "location")
    list_filter = ("status", "company")
    list_select_related = ("location",)
    search_fields = ("text", "location__name", "company__name")
    raw_id_fields = ("location", "rule_set", "screen_period", "generation_run", "created_by")
    readonly_fields = ("assistant_answer",)

    @admin.display(description="odpowiedź asystenta")
    def reply(self, command: AssistantCommand) -> str:
        """The assistant's own words to the manager, to sample real answers (wrong data, promised shifts)."""
        return Truncator((command.plan or {}).get("reply") or NO_VALUE).chars(140)


@admin.register(AssistantUsage)
class AssistantUsageAdmin(CompanyOwnedAdmin):
    """What each message cost (read only), and the month's summary per company, location and person."""

    list_display = (
        "created_at",
        "kind",
        person("user", "kto"),
        "location",
        "company",
        "cost",
        "outcome",
    )
    list_filter = ("kind", "failed", "backend", "company")
    list_select_related = ("location", "user")
    search_fields = (*person_search("user"), "location__name", "company__name")
    date_hierarchy = "created_at"

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    @admin.display(description="koszt (USD)", ordering="cost_usd")
    def cost(self, usage: AssistantUsage) -> str:
        return "bez ceny" if usage.cost_usd is None else f"{usage.cost_usd:.5f}"

    @admin.display(description="wynik", ordering="failed")
    def outcome(self, usage: AssistantUsage) -> str:
        return "nieudana" if usage.failed else "udana"

    def get_urls(self):
        summary = path(
            "summary/", self.admin_site.admin_view(self.summary_view), name="assistant_assistantusage_summary"
        )
        return [summary, *super().get_urls()]

    def summary_view(self, request):
        if not self.has_view_permission(request):
            raise PermissionDenied
        try:
            month = costs.parse_month(request.GET["month"])
        except (KeyError, ValueError):
            month = timezone.localdate().replace(day=1)
        by = request.GET.get("csv")
        if by in costs.BY_CHOICES:
            response = HttpResponse(csv_file(costs.csv_rows(month, by)), content_type="text/csv; charset=utf-8")
            response["Content-Disposition"] = f'attachment; filename="koszty-asystenta-{month:%Y-%m}-{by}.csv"'
            return response
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": f"Koszty asystenta: {date_format(month, 'F Y').lower()}",
            "month_value": f"{month:%Y-%m}",
            "total": costs.total(month),
            "tables": [
                {"by": "company", "title": "Firmy", "rows": costs.summary(month, "company")},
                {"by": "location", "title": "Lokale", "rows": costs.summary(month, "location")},
                {"by": "person", "title": "Osoby", "rows": costs.summary(month, "person")},
            ],
        }
        return render(request, "admin/assistant/assistantusage/summary.html", context)
