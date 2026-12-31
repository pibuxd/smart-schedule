from django.apps import apps
from django.contrib import admin
from django.contrib.auth import get_permission_codename

from apps.accounts.admin import PhoneCleanMixin
from apps.core.admin_base import NewestFirstAdmin, person, person_search
from apps.tenancy.admin_base import CompanyOwnedAdmin, CompanyOwnedForm
from apps.tenancy.base import is_company_owned
from apps.tenancy.models import (
    Company,
    DataAgreementAcceptance,
    Invitation,
    Location,
    LocationGroup,
    Membership,
)


@admin.register(Company)
class CompanyAdmin(NewestFirstAdmin):
    list_display = ("name", "created_at", person("created_by", "kto założył"))
    list_select_related = ("created_by",)
    search_fields = ("name", *person_search("created_by"))
    raw_id_fields = ("created_by",)

    def get_deleted_objects(self, objs, request):
        """How many rows of each kind go with the company. Django names every one of them, which took a minute for a
        company with a year of schedules, and the server gives up after 30 seconds."""
        counts, perms_needed = {self.opts.verbose_name_plural: len(objs)}, set()
        for model in filter(is_company_owned, apps.get_models()):
            meta = model._meta
            count = model.objects.filter(company__in=objs).count()
            if count:
                counts[meta.verbose_name_plural] = count
                if not request.user.has_perm(f"{meta.app_label}.{get_permission_codename('delete', meta)}"):
                    perms_needed.add(meta.verbose_name)
        return [str(company) for company in objs], counts, perms_needed, []


@admin.register(LocationGroup)
class LocationGroupAdmin(CompanyOwnedAdmin):
    list_display = ("name", "company")
    search_fields = ("name", "company__name")


@admin.register(Location)
class LocationAdmin(CompanyOwnedAdmin):
    list_display = ("name", "company", "group", "schedule_period", "availability_deadline_days")
    list_select_related = ("group",)
    search_fields = ("name", "address", "company__name")


@admin.register(Membership)
class MembershipAdmin(CompanyOwnedAdmin):
    list_display = ("created_at", person("user", "osoba"), "role", "company", "hidden")
    list_filter = ("role", "hidden", "company")
    list_select_related = ("user",)
    search_fields = (*person_search("user"), "company__name")
    raw_id_fields = ("user",)
    filter_horizontal = ("locations",)


class InvitationForm(PhoneCleanMixin, CompanyOwnedForm):
    """The number as an account has it (+48600100200): the invited person is looked up by it at login."""


@admin.register(Invitation)
class InvitationAdmin(CompanyOwnedAdmin):
    form = InvitationForm
    list_display = ("created_at", "phone_e164", "role", "status", "decided_at", "location")
    list_filter = ("status", "role", "company")
    list_select_related = ("location",)
    search_fields = ("phone_e164", "location__name", "company__name")
    raw_id_fields = ("invited_by",)


@admin.register(DataAgreementAcceptance)
class DataAgreementAcceptanceAdmin(CompanyOwnedAdmin):
    """The proof that a company accepted the data processing agreement, so not edited. Deleting one makes
    the owner accept again."""

    list_display = ("accepted_at", "company", "version", "accepted_by_name")
    list_filter = ("version",)
    search_fields = ("company_name", "accepted_by_name")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
