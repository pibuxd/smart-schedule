"""Accounts deleted before 25.12.2026 left their accepted invitations behind: the phone number and the name the manager
typed. Since then `apps/accounts/deletion.py` deletes them with the account."""

from django.db import migrations


def forget_deleted_accounts(apps, schema_editor):
    # Only the person with this number could accept, so without such an account it was deleted (or got a new number).
    # No screen shows accepted invitations, but the list of a location's invitations still returned them.
    known = apps.get_model("accounts", "User").objects.values("phone_e164")
    apps.get_model("tenancy", "Invitation").objects.filter(status="accepted").exclude(phone_e164__in=known).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("tenancy", "0006_support_access"),
        ("accounts", "0005_user_is_support"),
    ]

    operations = [migrations.RunPython(forget_deleted_accounts, migrations.RunPython.noop)]
