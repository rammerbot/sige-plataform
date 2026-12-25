from decimal import Decimal
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("cash_registers", "0001_initial"),
        ("sales", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="sale",
            name="exchange_rate",
            field=models.DecimalField(
                decimal_places=6,
                default=Decimal("0"),
                help_text="Tasa USD→VES aplicada (CA-10).",
                max_digits=18,
            ),
        ),
        migrations.AddField(
            model_name="sale",
            name="cash_session",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="sales",
                to="cash_registers.cashsession",
            ),
        ),
    ]
