# Generated manually for PaymentMethod CRUD enhancements
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("treasury", "0001_initial"),
        ("sales", "0002_sale_exchange_rate_cash_session"),
    ]

    operations = [
        migrations.AddField(
            model_name="paymentmethod",
            name="description",
            field=models.CharField(blank=True, max_length=255, verbose_name="Descripción"),
        ),
        migrations.AddField(
            model_name="paymentmethod",
            name="sort_order",
            field=models.PositiveSmallIntegerField(default=0, verbose_name="Orden"),
        ),
        migrations.AddField(
            model_name="paymentmethod",
            name="is_default",
            field=models.BooleanField(
                default=False,
                help_text="Se preselecciona en POS/ventas cuando la moneda coincide.",
                verbose_name="Predeterminado",
            ),
        ),
        migrations.AddField(
            model_name="paymentmethod",
            name="financial_account",
            field=models.ForeignKey(
                blank=True,
                help_text="Cuenta donde se deposita el cobro (caja, banco, billetera).",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="payment_methods",
                to="treasury.financialaccount",
                verbose_name="Cuenta financiera destino",
            ),
        ),
        migrations.AlterField(
            model_name="paymentmethod",
            name="method_type",
            field=models.CharField(
                choices=[
                    ("cash", "Efectivo"),
                    ("transfer", "Transferencia"),
                    ("card", "Tarjeta"),
                    ("mobile", "Pago móvil"),
                    ("zelle", "Zelle"),
                    ("credit", "Crédito cliente"),
                    ("other", "Otro"),
                ],
                default="cash",
                max_length=20,
                verbose_name="Tipo",
            ),
        ),
        migrations.AlterModelOptions(
            name="paymentmethod",
            options={
                "ordering": ["sort_order", "name"],
                "verbose_name": "Método de pago",
                "verbose_name_plural": "Métodos de pago",
            },
        ),
        migrations.AddIndex(
            model_name="paymentmethod",
            index=models.Index(fields=["company", "is_active", "currency"], name="sales_payme_company_idx"),
        ),
    ]
