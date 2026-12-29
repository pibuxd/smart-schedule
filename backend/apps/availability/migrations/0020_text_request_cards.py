from django.db import migrations, models


class Migration(migrations.Migration):
    """Only the name in the code changes (the column holds more kinds of cards now): the database stays as it is, so
    the previous version keeps working while a new one is being deployed."""

    dependencies = [
        ("availability", "0019_text_request_give_away"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RenameField(model_name="textrequest", old_name="give_away", new_name="cards"),
                migrations.AlterField(
                    model_name="textrequest",
                    name="cards",
                    field=models.JSONField(
                        blank=True, db_column="give_away", null=True, verbose_name="do zrobienia przyciskiem"
                    ),
                ),
            ],
        ),
    ]
