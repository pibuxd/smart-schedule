from django import forms
from django.db.models import QuerySet

from apps.core.admin_base import NewestFirstAdmin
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


class CompanyOwnedAdmin(NewestFirstAdmin):
    """Superadmin view of company data: always filterable by company, company shown in every list (the last column,
    unless the class puts it elsewhere)."""

    form = CompanyOwnedForm
    list_filter: tuple = ("company",)
    list_select_related: tuple = ()

    def get_list_display(self, request):
        columns = super().get_list_display(request)
        return columns if "company" in columns else (*columns, "company")

    def get_list_select_related(self, request):
        return ("company", *super().get_list_select_related(request))

    def get_field_queryset(self, db, db_field, request):
        """Choices named with their location ("Piekarz (Rynek)") are read together with it, not one by one."""
        related = db_field.remote_field.model
        queryset = super().get_field_queryset(db, db_field, request)
        if queryset is None and any(field.name == "location" for field in related._meta.fields):
            return related._default_manager.using(db).select_related("location")
        return queryset
