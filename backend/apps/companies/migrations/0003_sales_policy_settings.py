from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("companies", "0002_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="companysettings",
            name="require_cash_session_on_sale",
            field=models.BooleanField(
                default=False,
                verbose_name="Exigir sesión de caja abierta en venta",
            ),
        ),
        migrations.AddField(
            model_name="companysettings",
            name="max_line_discount_percent",
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal("20"),
                max_digits=7,
                verbose_name="Descuento máx. % por línea sin autorización especial",
            ),
        ),
    ]
