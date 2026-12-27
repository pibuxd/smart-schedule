"""Employees invited before 28.12.2026 who have not answered yet: they get their profile in the location now, as
`apps/tenancy/invitations.py` has made it at the moment of inviting since then (docs/plan.md, section 69). Somebody who
already is in the company (invited to one more location, or back after a removal) still joins on acceptance."""

import uuid

from django.db import migrations


def add_invited_people(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    Membership = apps.get_model("tenancy", "Membership")
    EmployeeProfile = apps.get_model("staffing", "EmployeeProfile")
    pending = apps.get_model("tenancy", "Invitation").objects.filter(status="pending", role="employee")
    profiles = {}
    for invitation in pending.order_by("created_at", "pk"):
        key = (invitation.company_id, invitation.phone_e164)
        if Membership.objects.filter(
            company_id=invitation.company_id, user__phone_e164=invitation.phone_e164, hidden=False
        ).exists():
            continue
        if key not in profiles:
            pk = uuid.uuid4()
            stand_in = User.objects.create(
                pk=pk,
                phone_e164=f"~{pk.hex[:15]}",
                invited_phone=invitation.phone_e164,
                first_name=invitation.first_name,
                last_name=invitation.last_name,
                password="!",  # unusable
                is_active=False,
            )
            membership = Membership.objects.create(company_id=invitation.company_id, user=stand_in, role="employee")
            profiles[key] = EmployeeProfile.objects.create(
                company_id=invitation.company_id, membership=membership, home_location_id=invitation.location_id
            )
        else:
            profiles[key].extra_locations.add(invitation.location_id)
        positions = invitation.positions.filter(location_id=invitation.location_id, removed_at__isnull=True)
        profiles[key].positions.add(*positions)


class Migration(migrations.Migration):
    dependencies = [
        ("staffing", "0008_employee_extra_locations"),
        ("tenancy", "0008_data_agreement"),
        ("accounts", "0006_user_invited_phone"),
    ]

    operations = [migrations.RunPython(add_invited_people, migrations.RunPython.noop)]
