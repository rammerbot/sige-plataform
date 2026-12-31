from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("invoicing", "0002_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="fiscaldocument",
            name="content_hash",
            field=models.CharField(
                blank=True,
                help_text="SHA-256 del snapshot emitido (integridad / auditoría).",
                max_length=64,
            ),
        ),
    ]
