"""Background jobs in the admin: Procrastinate's own list is in English, in no order and prints every argument."""

from django.apps import apps
from django.contrib import admin
from procrastinate.contrib.django.admin import ProcrastinateJobAdmin
from procrastinate.contrib.django.models import ProcrastinateJob

from apps.core.admin_base import NO_VALUE, NewestFirstAdmin

apps.get_app_config("procrastinate").verbose_name = "Techniczne"
ProcrastinateJob._meta.verbose_name = "zadanie w tle"
ProcrastinateJob._meta.verbose_name_plural = "zadania w tle"

STATUSES = {
    "todo": "czeka",
    "doing": "w trakcie",
    "succeeded": "gotowe",
    "failed": "nie udało się",
    "cancelled": "anulowane",
    "aborted": "przerwane",
}


class StatusFilter(admin.SimpleListFilter):
    title = "stan"
    parameter_name = "status"

    def lookups(self, request, model_admin):
        return STATUSES.items()

    def queryset(self, request, queryset):
        return queryset.filter(status=self.value()) if self.value() else queryset


admin.site.unregister(ProcrastinateJob)


@admin.register(ProcrastinateJob)
class JobAdmin(NewestFirstAdmin, ProcrastinateJobAdmin):
    """Jobs have no date of their own (it is on their events), but their numbers grow."""

    list_ordering = ("-id",)
    list_display = ("added", "task_name", "state", "changed", "queue_name", "attempts")
    list_filter = (StatusFilter, "queue_name", "task_name")
    search_fields = ("task_name",)

    @admin.display(description="stan", ordering="status")
    def state(self, job: ProcrastinateJob) -> str:
        return STATUSES.get(job.status, job.status)

    # `ProcrastinateJobAdmin.get_queryset` reads the events with the jobs, the newest first.
    @admin.display(description="kiedy", ordering="id", empty_value=NO_VALUE)
    def added(self, job: ProcrastinateJob):
        return min((event.at for event in job.procrastinateevent_set.all() if event.at), default=None)

    @admin.display(description="ostatnia zmiana", empty_value=NO_VALUE)
    def changed(self, job: ProcrastinateJob):
        return max((event.at for event in job.procrastinateevent_set.all() if event.at), default=None)
