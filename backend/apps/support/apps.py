from django.apps import AppConfig


class SupportConfig(AppConfig):
    """The Grafikomat team's panel ("Panel zespołu"): every company and how far its setup has got."""

    name = "apps.support"
    label = "support"
    verbose_name = "Zespół Grafikomatu"
    default_auto_field = "django.db.models.BigAutoField"
