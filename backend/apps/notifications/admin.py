from django.contrib import admin

from apps.core.admin_base import NewestFirstAdmin, person, person_search
from apps.notifications.models import Notification, PushDevice
from apps.tenancy.admin_base import CompanyOwnedAdmin

# A kind without a name here is shown by its code.
KINDS = {
    "account_deleted": "usunięte konto",
    "availability_requested": "prośba o dyspozycje",
    "availability_set": "dyspozycje zmienione przez kierownika",
    "bank_account_set": "numer konta zmieniony przez kierownika",
    "borrowed": "praca w innym lokalu",
    "claim_approved": "przejęcie zmiany zatwierdzone",
    "claim_rejected": "przejęcie zmiany odrzucone",
    "claim_taken": "zmiana przejęta",
    "company_taken_over": "firma ma nowego właściciela",
    "handover_done": "zmiana oddana bez zatwierdzania",
    "hours_approved": "godziny zatwierdzone",
    "hours_lost": "godziny nieaktualne",
    "hours_rejected": "godziny odrzucone",
    "hours_reported": "zgłoszone inne godziny",
    "hours_set": "godziny zmienione przez kierownika",
    "invitation_declined": "zaproszenie odrzucone",
    "leave_approved": "urlop zatwierdzony",
    "leave_auto_approved": "urlop zatwierdzony automatycznie",
    "leave_cancelled": "urlop wycofany",
    "leave_rejected": "urlop odrzucony",
    "leave_requested": "prośba o urlop",
    "made_manager": "nowy kierownik lokalu",
    "manager_role_taken": "koniec roli kierownika",
    "offer_cancelled": "oddanie zmiany cofnięte",
    "offer_claimed": "ktoś chce wziąć zmianę (do oddającego)",
    "offer_closed": "oddawanie zmiany zakończone",
    "offer_expired": "oddanie zmiany nieaktualne",
    "offer_made": "oddana zmiana (do kierownika)",
    "offer_opened_for_you": "kierownik szuka zastępstwa",
    "offer_taken": "oddana zmiana wzięta",
    "offer_taken_auto": "oddana zmiana wzięta bez zatwierdzania",
    "request_ended": "prośba na stałe zakończona",
    "request_for_manager": "prośba do kierownika",
    "request_to_assistant": "prośba przekazana asystentowi",
    "schedule_deleted": "grafik usunięty",
    "schedule_published": "grafik opublikowany",
    "schedule_restored": "grafik przywrócony",
    "shift_assigned": "wpisanie na zmianę",
    "shift_claimed": "ktoś chce wziąć zmianę (do kierownika)",
    "shift_emptied": "pusta zmiana",
    "shift_offered": "zmiana do wzięcia",
    "shift_removed": "zdjęcie ze zmiany, praca w innym lokalu",
    "shift_swapped": "zamiana zmian",
    "shift_unassigned": "zdjęcie ze zmiany",
    "shifts_freed": "wolne zmiany po osobie, która odeszła",
    "shifts_taken_off": "zdjęcie ze zmian po odejściu z lokalu",
}


@admin.register(Notification)
class NotificationAdmin(CompanyOwnedAdmin):
    list_display = ("created_at", "kind_name", person("user", "do kogo"), "company", "read_at")
    list_select_related = ("user",)
    search_fields = (*person_search("user"), "company__name")
    raw_id_fields = ("user",)

    @admin.display(description="rodzaj", ordering="kind")
    def kind_name(self, notification: Notification) -> str:
        return KINDS.get(notification.kind, notification.kind)


@admin.register(PushDevice)
class PushDeviceAdmin(NewestFirstAdmin):
    """Phones that get push notifications. Read only; deleting one unpins it until the app registers again."""

    list_ordering = ("-seen_at",)
    list_display = ("seen_at", person("user", "osoba"), "platform", "created_at")
    list_filter = ("platform",)
    list_select_related = ("user",)
    search_fields = person_search("user")
    fields = ("user", "platform", "sandbox", "created_at", "seen_at")
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
