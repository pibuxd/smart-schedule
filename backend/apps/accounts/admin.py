from django import forms
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm

from apps.accounts.models import LoginCode, User, normalize_bank_account, normalize_phone
from apps.core.admin_base import NewestFirstAdmin
from apps.tenancy.models import Invitation, InvitationStatus


class PhoneCleanMixin:
    def clean_phone_e164(self):
        # Any valid number: the superadmin may let in a foreign mobile that the number data calls something else.
        return normalize_phone(self.cleaned_data["phone_e164"], mobile=False)


class UserCreateForm(PhoneCleanMixin, AdminUserCreationForm):
    class Meta:
        model = User
        fields = ("phone_e164", "first_name", "last_name")


class UserEditForm(PhoneCleanMixin, UserChangeForm):
    # Longer than the stored 100 characters, so extra spaces reach `clean_bank_account`, which tidies them.
    bank_account = forms.CharField(label="Numer konta", max_length=200, required=False)

    def clean_bank_account(self):
        return normalize_bank_account(self.cleaned_data.get("bank_account"))

    class Meta:
        model = User
        fields = "__all__"
        field_classes: dict[str, type[forms.Field]] = {}


@admin.register(User)
class UserAdmin(NewestFirstAdmin, BaseUserAdmin):
    form = UserEditForm
    add_form = UserCreateForm
    ordering = ()  # Django's class sorts by `username`
    list_ordering = ("-date_joined",)
    list_display = ("person", "phone", "date_joined", "state")
    list_filter = ("is_active", "is_support", "is_staff", "is_superuser")
    search_fields = ("phone_e164", "invited_phone", "first_name", "last_name", "memberships__company__name")
    search_help_text = "Imię, nazwisko, numer telefonu albo firma"
    # Filled in = not an account yet, only a person some company invited (`User.invited_phone`).
    readonly_fields = ("invited_phone",)
    fieldsets = (
        (None, {"fields": ("phone_e164", "invited_phone", "password")}),
        ("Dane osobowe", {"fields": ("first_name", "last_name", "bank_account")}),
        (
            "Uprawnienia",
            {"fields": ("is_active", "is_support", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Daty", {"fields": ("last_login", "date_joined", "deleted_at")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("phone_e164", "first_name", "last_name", "usable_password", "password1", "password2"),
            },
        ),
    )

    @admin.display(description="osoba", ordering="last_name")
    def person(self, user: User) -> str:
        return user.full_name or "bez imienia"

    @admin.display(description="numer telefonu", ordering="phone_e164")
    def phone(self, user: User) -> str:
        return user.shown_phone

    @admin.display(description="stan")
    def state(self, user: User) -> str:
        if user.deleted_at:
            return "usunięte"
        if user.invited_phone:
            return "zaproszenie, jeszcze bez konta"
        also = [user.is_support and "zespół Grafikomatu", user.is_staff and "panel admina"]
        return ", ".join(["aktywne" if user.is_active else "wyłączone", *filter(None, also)])

    def save_model(self, request, obj, form, change):
        """Changing the phone number moves the whole account (memberships, schedule history) to the new number.

        Sessions of the account end by themselves (see `User._get_session_auth_hash`). Invitations are tied
        to a number, not to an account, so pending ones for the old number have to be sent again.
        """
        old_phone = form.initial.get("phone_e164") if change and "phone_e164" in form.changed_data else None
        super().save_model(request, obj, form, change)
        if old_phone:
            pending = Invitation.objects.filter(phone_e164=old_phone, status=InvitationStatus.PENDING).count()
            text = f"Numer zmieniony z {old_phone} na {obj.phone_e164}. Ta osoba musi zalogować się ponownie."
            if pending:
                text += f" Oczekujące zaproszenia na stary numer: {pending}. Menedżer musi wysłać je ponownie na nowy."
            self.message_user(request, text, messages.WARNING)


@admin.register(LoginCode)
class LoginCodeAdmin(NewestFirstAdmin):
    list_display = ("created_at", "phone_e164", "used_at", "attempts", "expires_at", "ip")
    search_fields = ("phone_e164",)
    readonly_fields = ("phone_e164", "code_hash", "created_at", "expires_at", "attempts", "used_at", "ip")

    def has_add_permission(self, request):
        return False
