from django import forms
from django.contrib import admin
from django.db.models import QuerySet

from apps.tenancy.base import is_company_owned


class CompanyOwnedForm(forms.ModelForm):
    """The lists (a manager's locations, a person's positions) offer the rows of every company. One of another company
    is an error of the form: `tenancy.signals` refuses it only after the form was accepted, as an error 500."""

    def _post_clean(self):
        super()._post_clean()  # fills in the object, its company too
        for name, value in list(self.cleaned_data.items()):
            owned = isinstance(value, QuerySet) and is_company_owned(value.model)
            if owned and value.exclude(company_id=self.instance.company_id).exists():
                self.add_error(name, "Ten obiekt należy do innej firmy.")


class CompanyOwnedAdmin(admin.ModelAdmin):
    """Superadmin view of company data: always filterable by company, company shown in every list."""

    form = CompanyOwnedForm
    list_filter: tuple = ("company",)
    list_select_related = ("company",)
    list_per_page = 50
