from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("sales", "0003_paymentmethod_crud_fields"),
        ("customers", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="sale",
            name="customer",
            field=models.ForeignKey(
                blank=True,
                help_text="Opcional en ventas a consumidor final; obligatorio a crédito o factura personalizada.",
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="sales",
                to="customers.customer",
            ),
        ),
    ]
