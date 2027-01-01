"""Hours of published shifts are written into the schedule itself (docs/plan.md, section 98).

Until now an approved change counted beside the schedule, which kept the planned hours. Every shift that counted with
other hours gets them here, in the published version and in the drafts made from it, and the change remembers what the
schedule said. Sums and pay stay the same. An older version of the application reads the result correctly too.
"""

from django.db import migrations, models


def _published(apps, change):
    """The published assignment the change is about, while the same person has the shift."""
    return (
        apps.get_model("scheduling", "Assignment")
        .objects.filter(
            employee_id=change.employee_id,
            shift__slot_key=change.slot_key,
            shift__version__period_id=change.period_id,
            shift__version__status="published",
        )
        .select_related("shift__version")
        .first()
    )


def _give_hours(apps, change, assignment, start_at, end_at, own_hours):
    """The shift in the published version and, with the same person and hours, in the newer ones."""
    Assignment, Shift = apps.get_model("scheduling", "Assignment"), apps.get_model("scheduling", "Shift")
    shift = assignment.shift
    rows = Assignment.objects.filter(
        employee_id=change.employee_id,
        shift__slot_key=change.slot_key,
        shift__version__period_id=change.period_id,
        shift__version__number__gte=shift.version.number,
        shift__start_at=shift.start_at,
        shift__end_at=shift.end_at,
    )
    shifts = list(rows.values_list("shift_id", flat=True))
    if own_hours:
        rows.update(pinned=True)
    Shift.objects.filter(pk__in=shifts).update(start_at=start_at, end_at=end_at)
    Shift.objects.filter(pk__in=shifts, shift_type__isnull=False).update(own_hours=own_hours)
    # Hours somebody approved are no longer the ones "Ułóż z widełkami" moved (section 97).
    for version in apps.get_model("scheduling", "ScheduleVersion").objects.filter(shifts__pk__in=shifts):
        moved = (version.scores or {}).get("moved", [])
        if change.slot_key in moved:
            version.scores = {**version.scores, "moved": [key for key in moved if key != change.slot_key]}
            version.save(update_fields=["scores"])


def into_the_schedule(apps, schema_editor):
    HoursChange = apps.get_model("worktime", "HoursChange")
    for change in HoursChange.objects.filter(status="approved"):
        assignment = _published(apps, change)
        if assignment is None:
            continue
        shift = assignment.shift
        if (shift.start_at, shift.end_at) == (change.start_at, change.end_at):
            continue
        change.planned_start_at, change.planned_end_at = shift.start_at, shift.end_at
        change.save(update_fields=["planned_start_at", "planned_end_at"])
        _give_hours(apps, change, assignment, change.start_at, change.end_at, True)


def beside_the_schedule(apps, schema_editor):
    HoursChange = apps.get_model("worktime", "HoursChange")
    for change in HoursChange.objects.filter(status="approved"):
        assignment = _published(apps, change)
        if assignment is not None:
            _give_hours(apps, change, assignment, change.planned_start_at, change.planned_end_at, False)
    HoursChange.objects.filter(status="plan").update(status="replaced")


class Migration(migrations.Migration):
    dependencies = [
        ("worktime", "0001_initial"),
        ("scheduling", "0013_shift_own_hours"),
    ]

    operations = [
        migrations.AlterField(
            model_name="hourschange",
            name="status",
            field=models.CharField(
                choices=[
                    ("pending", "czeka na kierownika"),
                    ("approved", "zatwierdzone"),
                    ("plan", "zmiana w grafiku"),
                    ("rejected", "odrzucone"),
                    ("cancelled", "wycofane"),
                    ("replaced", "zastąpione"),
                    ("expired", "wygasłe"),
                ],
                default="pending",
                max_length=16,
            ),
        ),
        migrations.RunPython(into_the_schedule, beside_the_schedule),
    ]
