from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("companies", "0003_sales_policy_settings"),
    ]

    operations = [
        migrations.AddField(
            model_name="companysettings",
            name="imprenta_name",
            field=models.CharField(blank=True, help_text="Razón social de la imprenta digital", max_length=255),
        ),
        migrations.AddField(
            model_name="companysettings",
            name="imprenta_tax_id",
            field=models.CharField(blank=True, help_text="RIF de la imprenta digital", max_length=30),
        ),
        migrations.AddField(
            model_name="companysettings",
            name="imprenta_authorization",
            field=models.CharField(blank=True, help_text="Nomenclatura y fecha de la Providencia de autorización", max_length=80),
        ),
        migrations.AddField(
            model_name="companysettings",
            name="control_assignment_date",
            field=models.DateField(blank=True, help_text="Fecha de asignación del número de control (DDMMAAAA)", null=True),
        ),
    ]
