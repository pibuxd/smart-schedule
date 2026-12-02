from django.db import migrations
from django.db.models import Q


def remove_private_copies(apps, schema_editor):
    commands = apps.get_model("assistant", "AssistantCommand")
    instructions = apps.get_model("assistant", "ManagerInstruction")
    deleted_author = Q(created_by__isnull=True) | Q(created_by__deleted_at__isnull=False)
    commands.objects.filter(deleted_author).delete()
    instructions.objects.filter(deleted_author).update(source_text="")
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("""
            UPDATE assistant_assistantcommand SET attachment = attachment - 'text'
            WHERE status <> 'queued' AND attachment ? 'text'
        """)
        cursor.execute("""
            UPDATE procrastinate_jobs SET args = args - 'text'
            WHERE task_name = 'assistant.interpret_text_request' AND args ? 'text'
        """)


class Migration(migrations.Migration):
    dependencies = [
        ("assistant", "0007_assistantcommand_processing_started_at"),
        ("procrastinate", "0042_pre_fetch_job_skip_null_lock"),
    ]
    operations = [migrations.RunPython(remove_private_copies, migrations.RunPython.noop)]
