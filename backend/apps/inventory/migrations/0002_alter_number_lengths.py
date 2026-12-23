# Generated manually for Phase 3/4 fix
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="stockdocument",
            name="number",
            field=models.CharField(max_length=64, verbose_name="Número"),
        ),
        migrations.AlterField(
            model_name="stocktransfer",
            name="number",
            field=models.CharField(max_length=64, verbose_name="Número"),
        ),
    ]
