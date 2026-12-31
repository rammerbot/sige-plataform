# Generated to align model field external_id with DB
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("invoicing", "0002_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="fiscaldocument",
            name="external_id",
            field=models.CharField(
                blank=True,
                help_text="ID del proveedor fiscal",
                max_length=80,
            ),
        ),
    ]
