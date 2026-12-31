from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("invoicing", "0004_merge_fiscaldocument_content_hash_external_id"),
    ]

    operations = [
        migrations.AddField(
            model_name="documentseries",
            name="control_identifier",
            field=models.CharField(default="00", help_text="Identificador de 2 dígitos (SENIAT)", max_length=2),
        ),
        migrations.AddField(
            model_name="documentseries",
            name="control_number_from",
            field=models.PositiveIntegerField(blank=True, help_text="Inicio del rango asignado", null=True),
        ),
        migrations.AddField(
            model_name="documentseries",
            name="control_number_to",
            field=models.PositiveIntegerField(blank=True, help_text="Fin del rango asignado", null=True),
        ),
    ]
