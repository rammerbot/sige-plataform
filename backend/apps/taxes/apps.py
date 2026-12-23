from django.apps import AppConfig
class TaxesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.taxes"
    label = "taxes"
    verbose_name = "Impuestos y reglas fiscales"
