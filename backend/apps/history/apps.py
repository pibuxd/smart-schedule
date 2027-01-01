from django.apps import AppConfig


class HistoryConfig(AppConfig):
    name = "apps.history"
    label = "history"
    verbose_name = "Historia zmian"
    default_auto_field = "django.db.models.BigAutoField"
