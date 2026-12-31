from django.contrib import admin

from apps.core.admin_base import NO_VALUE
from apps.rules.models import RuleSetting, WeightProfile
from apps.tenancy.admin_base import CompanyOwnedAdmin


@admin.register(RuleSetting)
class RuleSettingAdmin(CompanyOwnedAdmin):
    list_display = (
        "rule_code",
        "position",
        "enabled",
        "is_hard",
        "settings",
        "group",
        "location",
    )
    list_filter = ("company", "enabled", "is_hard", "rule_code")
    list_select_related = ("group", "location")
    search_fields = ("group__name", "location__name", "company__name")

    @admin.display(description="ustawienia")
    def settings(self, rule: RuleSetting) -> str:
        return ", ".join(f"{name}: {value}" for name, value in rule.params.items()) or NO_VALUE


@admin.register(WeightProfile)
class WeightProfileAdmin(CompanyOwnedAdmin):
    """The only place where weights can be changed; the app itself never shows them."""

    list_ordering = ("-company__created_at", "company_id", "group", "location")
    list_display = ("__str__", "company", "manager_share", "rank_decay", "stability_penalty")
    list_select_related = ("group", "location")
