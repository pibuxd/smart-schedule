from django.db import migrations, models
from django.db.models import F

CODE = "one_shift_a_day"
# What a new location starts with, in this order (`apps.rules.defaults` on 28.12.2026): code -> "no exceptions".
STARTING = {
    "min_rest_between_shifts": False,
    "max_consecutive_days": False,
    "fair_weekends": False,
    "fair_closings": False,
    "experience_mix": False,
    "target_hours": False,
    "personal_max_hours": True,
    "max_hours_per_day": False,
    "min_weekly_rest": False,
}


def give_missing_rules(apps):
    """A new group of locations used to start without a single rule, and so did the locations created in it: the
    generator had nothing to keep to there (no rest, no target of hours). The rules screen saves the whole list of a
    group, so a group without a row has never been set. A location outside a group has none only after leaving such a
    group."""
    RuleSetting = apps.get_model("rules", "RuleSetting")
    LocationGroup = apps.get_model("tenancy", "LocationGroup")
    Location = apps.get_model("tenancy", "Location")

    def start(**scope):
        RuleSetting.objects.bulk_create(
            RuleSetting(rule_code=code, is_hard=hard, position=place, **scope)
            for place, (code, hard) in enumerate(STARTING.items(), start=1)
        )

    ruled = RuleSetting.objects.filter(group__isnull=False).values("group")
    for group in LocationGroup.objects.exclude(pk__in=ruled):
        start(company_id=group.company_id, group=group)
        for location in Location.objects.filter(group=group):
            own = {row.rule_code: row for row in RuleSetting.objects.filter(location=location)}
            if not own:
                continue  # follows the group
            # A location that joined with rules of its own keeps them as they are. One set exactly as in the group
            # follows it (as in `tenancy.api._join_group`); one that is missing was switched off by the manager.
            last = max(row.position for row in own.values())
            for place, (code, hard) in enumerate(STARTING.items(), start=1):
                row = own.get(code)
                if row is None:
                    last += 1
                    RuleSetting.objects.create(
                        company_id=location.company_id, location=location, rule_code=code, enabled=False, position=last
                    )
                elif (row.enabled, row.is_hard, row.position, not row.params) == (True, hard, place, True):
                    row.delete()
    ruled = RuleSetting.objects.filter(location__isnull=False).values("location")
    for location in Location.objects.filter(group__isnull=True).exclude(pk__in=ruled):
        start(company_id=location.company_id, location=location)


def switch_on(apps, schema_editor):
    """Piotr, 28.12.2026: giving one person two shifts in a day has to be avoided much more strongly by itself. Every
    group, and every location outside a group (a location in a group inherits the rule), gets the new rule first on
    its list; the order of the others stays."""
    RuleSetting = apps.get_model("rules", "RuleSetting")
    LocationGroup = apps.get_model("tenancy", "LocationGroup")
    Location = apps.get_model("tenancy", "Location")
    give_missing_rules(apps)
    RuleSetting.objects.update(position=F("position") + 1)
    RuleSetting.objects.bulk_create(
        [
            *(
                RuleSetting(company_id=group.company_id, group=group, rule_code=CODE, position=1)
                for group in LocationGroup.objects.all()
            ),
            *(
                RuleSetting(company_id=location.company_id, location=location, rule_code=CODE, position=1)
                for location in Location.objects.filter(group__isnull=True)
            ),
        ]
    )


def switch_off(apps, schema_editor):
    """The rules given to a group that had none stay: without them the generator would keep to nothing again."""
    RuleSetting = apps.get_model("rules", "RuleSetting")
    RuleSetting.objects.filter(rule_code=CODE).delete()
    RuleSetting.objects.filter(position__gt=1).update(position=F("position") - 1)


class Migration(migrations.Migration):
    dependencies = [
        ("rules", "0006_preserve_inherited_rule_order"),
        ("tenancy", "0008_data_agreement"),
    ]

    operations = [
        migrations.AlterField(
            model_name="rulesetting",
            name="rule_code",
            field=models.CharField(
                choices=[
                    ("one_shift_a_day", "Jedna zmiana dziennie"),
                    ("min_rest_between_shifts", "Odpoczynek między zmianami"),
                    ("max_consecutive_days", "Dni pracy z rzędu"),
                    ("fair_weekends", "Równy podział weekendów"),
                    ("fair_closings", "Równy podział zamknięć"),
                    ("experience_mix", "Początkujący z doświadczonymi"),
                    ("target_hours", "Cel godzin"),
                    ("personal_max_hours", "Osobiste maksimum godzin"),
                    ("preferred_shift_type_for_position", "Stała pora dla stanowiska"),
                    ("min_position_on_closing", "Ktoś odpowiedzialny na zamknięciu"),
                    ("same_shift_type_in_week", "Ta sama pora przez cały tydzień"),
                    ("max_shifts_per_week", "Zmiany w tygodniu"),
                    ("max_hours_per_day", "Godziny pracy w ciągu dnia"),
                    ("min_weekly_rest", "Wolne w tygodniu"),
                ],
                max_length=64,
                verbose_name="zasada",
            ),
        ),
        migrations.RunPython(switch_on, switch_off),
    ]
