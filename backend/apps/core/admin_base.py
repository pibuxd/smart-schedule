"""What every list of the Django admin has in common (docs/plan.md section 85): the newest rows on top, with the date
they are sorted by as a column and the first filter."""

from datetime import datetime
from typing import ClassVar

from django.contrib import admin
from django.contrib.admin.utils import get_fields_from_path
from django.contrib.admin.views.main import ChangeList
from django.db.models import DateField, DateTimeField
from django.db.models.expressions import OrderBy
from django.utils import timezone
from django.utils.text import Truncator, capfirst

NO_VALUE = "-"  # as Django shows it


def _path(order) -> str:
    """The field an item of an ordering sorts by: "-created_at" or `F("valid_from").desc()`."""
    return order.expression.name if isinstance(order, OrderBy) else order.removeprefix("-")


def newest_first(model) -> tuple:
    """`created_at`, else the first date every row has; rows of the same day go in the model's own order. Without any
    date: the rows of the newest companies first, in the model's own order."""
    own_order = tuple(model._meta.ordering)
    dates = {f.name: f for f in model._meta.fields if isinstance(f, DateField) and not f.null}
    if dates:
        date = "created_at" if "created_at" in dates else next(iter(dates))
        if isinstance(dates[date], DateTimeField):
            return (f"-{date}",)
        return (f"-{date}", *(order for order in own_order if _path(order) != date))
    if any(f.name == "company" for f in model._meta.fields):
        return ("-company__created_at", "company_id", *own_order)
    return own_order


class NewestFirstChangeList(ChangeList):
    """Sorted by the admin's `list_ordering`. Django's own `ordering` would also sort the choices of filters and forms,
    which people look up by name."""

    def __init__(self, request, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        if not self.is_popup:
            self.title = capfirst(self.opts.verbose_name_plural)  # Django: "Wybierz prośba do zmiany"

    def _get_default_ordering(self):
        return self.model_admin.get_list_ordering()


class NewestFirstAdmin(admin.ModelAdmin):
    """The base of every admin class here (`CompanyOwnedAdmin` for company data). Django adds the primary key to the
    ordering, so rows with the same date never change places between pages."""

    # Empty: `newest_first(model)`.
    list_ordering: tuple = ()
    list_per_page = 50

    class Media:
        css: ClassVar = {"all": ("grafikomat/admin.css",)}

    def get_changelist(self, request, **kwargs):
        return NewestFirstChangeList

    def get_list_ordering(self) -> tuple:
        return self.list_ordering or newest_first(self.model)

    def list_date(self) -> str | None:
        """The date the list is sorted by; None when its rows have none (settings, sorted by their company)."""
        first = _path(next(iter(self.get_list_ordering()), "pk"))
        if first == "pk" or first.startswith("company__"):
            return None
        return first if isinstance(get_fields_from_path(self.model, first)[-1], DateField) else None

    def get_list_display(self, request):
        columns = tuple(super().get_list_display(request))
        date = self.list_date()
        return columns if date is None or date in map(self._sorts_by, columns) else (date, *columns)

    def get_list_filter(self, request):
        filters = tuple(super().get_list_filter(request))
        date = self.list_date()
        return filters if date is None or date in filters else (date, *filters)

    def _sorts_by(self, column):
        shown = column if callable(column) else getattr(self, column, None)
        return getattr(shown, "admin_order_field", column)


def column(path: str, label: str, *, sort: str | None = None, chars: int = 0, empty: str = NO_VALUE):
    """A column of a list for a field behind foreign keys ("assignment__shift"), or for a long text, cut to `chars`
    (the whole of it is on the object's page)."""

    @admin.display(description=label, ordering=sort or path, empty_value=empty)
    def cell(obj):
        for name in path.split("__"):
            obj = getattr(obj, name, None)
        return Truncator(" ".join(obj.split())).chars(chars) if chars and obj else obj

    if chars:
        cell.__name__ = "long_text"  # its class in the page (`admin.css`)
    return cell


def person(path: str, label: str, *, empty: str = NO_VALUE):
    """A column with a person (`path` leads to the `User`), sorted by surname."""
    return column(path, label, sort=f"{path}__last_name", empty=empty)


def person_search(path: str) -> tuple[str, ...]:
    return tuple(f"{path}__{field}" for field in ("first_name", "last_name", "phone_e164", "invited_phone"))


def clock(value) -> str:
    value = timezone.localtime(value) if isinstance(value, datetime) else value
    return f"{value.hour}:{value:%M}"


def span(start, end) -> str | None:
    """ "6:00–14:00" from two times or moments (shown in Polish time); either may be missing."""
    if start and end:
        return f"{clock(start)}–{clock(end)}"
    return f"od {clock(start)}" if start else f"do {clock(end)}" if end else None


def hours(start: str, end: str, label: str = "godziny"):
    """A column with the hours between two fields."""

    @admin.display(description=label, ordering=start, empty_value=NO_VALUE)
    def cell(obj):
        for name in start.split("__")[:-1]:
            obj = getattr(obj, name)
        return span(*(getattr(obj, path.split("__")[-1]) for path in (start, end)))

    cell.__name__ = "hours"
    return cell
