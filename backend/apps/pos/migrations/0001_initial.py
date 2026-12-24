# Generated manually for Bloque A
import uuid
import django.core.validators
import django.db.models.deletion
from decimal import Decimal
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        ("companies", "0002_initial"),
        ("branches", "0002_initial"),
        ("warehouses", "0002_initial"),
        ("cash_registers", "0001_initial"),
        ("customers", "0001_initial"),
        ("catalog", "0001_initial"),
        ("sales", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("tenants", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="POSTerminal",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("is_active", models.BooleanField(default=True)),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("code", models.CharField(max_length=30)),
                ("name", models.CharField(max_length=120)),
                ("is_open", models.BooleanField(default=False)),
                ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="pos_terminals", to="branches.branch")),
                ("cash_register", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="pos_terminals", to="cash_registers.cashregister")),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="%(class)s_set", to="companies.company")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="%(class)s_set", to="tenants.tenant")),
                ("warehouse", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="pos_terminals", to="warehouses.warehouse")),
            ],
            options={"verbose_name": "Terminal POS", "unique_together": {("company", "code")}},
        ),
        migrations.CreateModel(
            name="POSSession",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("is_active", models.BooleanField(default=True)),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("status", models.CharField(choices=[("open", "Abierta"), ("closed", "Cerrada")], default="open", max_length=20)),
                ("opened_at", models.DateTimeField(auto_now_add=True)),
                ("closed_at", models.DateTimeField(blank=True, null=True)),
                ("opening_float", models.DecimalField(decimal_places=4, default=Decimal("0"), max_digits=18)),
                ("closing_amount", models.DecimalField(blank=True, decimal_places=4, max_digits=18, null=True)),
                ("expected_amount", models.DecimalField(blank=True, decimal_places=4, max_digits=18, null=True)),
                ("difference", models.DecimalField(blank=True, decimal_places=4, max_digits=18, null=True)),
                ("notes", models.TextField(blank=True)),
                ("cashier", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="pos_sessions", to=settings.AUTH_USER_MODEL)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="%(class)s_set", to="companies.company")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="%(class)s_set", to="tenants.tenant")),
                ("terminal", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="sessions", to="pos.posterminal")),
            ],
            options={"verbose_name": "Sesión POS", "ordering": ["-opened_at"]},
        ),
        migrations.CreateModel(
            name="POSTicket",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("is_active", models.BooleanField(default=True)),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("number", models.CharField(max_length=40)),
                ("status", models.CharField(choices=[("open", "Abierto"), ("paid", "Pagado"), ("void", "Anulado")], default="open", max_length=20)),
                ("subtotal", models.DecimalField(decimal_places=4, default=Decimal("0"), max_digits=18)),
                ("tax_total", models.DecimalField(decimal_places=4, default=Decimal("0"), max_digits=18)),
                ("total", models.DecimalField(decimal_places=4, default=Decimal("0"), max_digits=18)),
                ("notes", models.TextField(blank=True)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="%(class)s_set", to="companies.company")),
                ("customer", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="pos_tickets", to="customers.customer")),
                ("sale", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="pos_ticket", to="sales.sale")),
                ("session", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="tickets", to="pos.possession")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="%(class)s_set", to="tenants.tenant")),
            ],
            options={"ordering": ["-created_at"], "unique_together": {("company", "number")}},
        ),
        migrations.CreateModel(
            name="POSTicketLine",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("quantity", models.DecimalField(decimal_places=6, max_digits=18, validators=[django.core.validators.MinValueValidator(Decimal("0.000001"))])),
                ("unit_price", models.DecimalField(decimal_places=4, max_digits=18)),
                ("unit_cost", models.DecimalField(decimal_places=4, default=Decimal("0"), max_digits=18)),
                ("line_total", models.DecimalField(decimal_places=4, default=Decimal("0"), max_digits=18)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="%(class)s_set", to="companies.company")),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to="catalog.product")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="%(class)s_set", to="tenants.tenant")),
                ("ticket", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="lines", to="pos.posticket")),
            ],
            options={"verbose_name": "Línea ticket POS"},
        ),
    ]
