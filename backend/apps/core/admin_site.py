"""The Django admin of Grafikomat (docs/plan.md section 85): lists grouped by what they are for, and "Co nowego"."""

from django.contrib import admin
from django.contrib.admin.apps import AdminConfig
from django.urls import reverse

# The menu, most watched first. A model that is on no list goes to `OTHER`.
GROUPS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "na-biezaco",
        "Na bieżąco",
        (
            "assistant.AssistantCommand",
            "availability.TextRequest",
            "marketplace.ShiftOffer",
            "marketplace.ShiftClaim",
            "worktime.HoursChange",
            "leave.LeaveRequest",
            "deletions.Deletion",
            "availability.AvailabilitySubmission",
            "notifications.Notification",
            "assistant.AssistantUsage",
        ),
    ),
    (
        "firmy-i-ludzie",
        "Firmy i ludzie",
        (
            "tenancy.Company",
            "tenancy.Location",
            "tenancy.LocationGroup",
            "accounts.User",
            "tenancy.Membership",
            "staffing.EmployeeProfile",
            "tenancy.Invitation",
            "tenancy.DataAgreementAcceptance",
        ),
    ),
    (
        "grafiki",
        "Grafiki i dyspozycje",
        (
            "scheduling.GenerationRun",
            "scheduling.ScheduleVersion",
            "scheduling.SchedulePeriod",
            "scheduling.Shift",
            "scheduling.Assignment",
            "scheduling.AssignmentEvent",
            "availability.AvailabilityDay",
            "availability.AvailabilityPattern",
        ),
    ),
    (
        "dostep",
        "Dostęp i kody",
        (
            "billing.Subscription",
            "billing.AccessGrant",
            "billing.AccessCode",
            "billing.CodeRedemption",
            "billing.CodeAttempt",
        ),
    ),
    (
        "ustawienia-lokali",
        "Ustawienia lokali",
        (
            "staffing.Position",
            "staffing.ShiftType",
            "staffing.StaffingRule",
            "staffing.SpareStaffingRule",
            "staffing.DaySetChoice",
            "staffing.StaffingException",
            "staffing.LocationClosure",
            "rules.RuleSetting",
            "assistant.ManagerInstruction",
            "rules.WeightProfile",
            "pay.PositionRate",
            "pay.PersonalRate",
            "pay.PaySupplement",
            "history.ChangeRecord",
        ),
    ),
    (
        "techniczne",
        "Techniczne",
        (
            "accounts.LoginCode",
            "notifications.PushDevice",
            "procrastinate.ProcrastinateJob",
            "auth.Group",
        ),
    ),
)
OTHER = ("pozostale", "Pozostałe")


class GrafikomatAdminSite(admin.AdminSite):
    site_header = "Grafikomat"
    site_title = "Grafikomat – panel admina"
    index_title = "Panel admina"
    index_template = "admin/grafikomat_index.html"

    def get_app_list(self, request, app_label=None):
        """The menu in `GROUPS` instead of Django apps. The page of one app (a link in the breadcrumbs) stays."""
        app_list = super().get_app_list(request, app_label)
        if app_label is not None:
            return app_list
        left = {entry["model"]._meta.label: entry for app in app_list for entry in app["models"]}
        groups = [(slug, name, [left.pop(label) for label in labels if label in left]) for slug, name, labels in GROUPS]
        groups.append((*OTHER, list(left.values())))
        index = reverse("admin:index", current_app=self.name)
        return [
            {
                "name": name,
                "app_label": slug,
                "app_url": f"{index}#{slug}",
                "has_module_perms": True,
                "models": models,
            }
            for slug, name, models in groups
            if models
        ]

    def index(self, request, extra_context=None):
        from apps.core.admin_news import latest  # needs the models, and this module is read before them

        return super().index(request, {"news": latest(self, request), **(extra_context or {})})


class GrafikomatAdminConfig(AdminConfig):
    default_site = "apps.core.admin_site.GrafikomatAdminSite"

    def ready(self):
        from apps.core.admin_labels import name_fields

        super().ready()
        name_fields()
