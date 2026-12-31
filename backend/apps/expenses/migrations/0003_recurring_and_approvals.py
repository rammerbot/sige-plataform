import uuid
from decimal import Decimal
from django.conf import settings
from django.db import migrations, models
import django.core.validators
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("expenses", "0002_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("treasury", "0001_initial"),
        ("branches", "0001_initial"),
        ("tenants", "0001_initial"),
        ("companies", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="ExpenseApprovalPolicy",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Creado")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Actualizado")),
                ("is_active", models.BooleanField(default=True, verbose_name="Activo")),
                ("deleted_at", models.DateTimeField(blank=True, null=True, verbose_name="Eliminado")),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=120)),
                ("min_amount", models.DecimalField(decimal_places=4, max_digits=18, validators=[django.core.validators.MinValueValidator(Decimal("0"))])),
                ("currency", models.CharField(default="USD", help_text="Moneda del umbral", max_length=3)),
                ("required_permission", models.CharField(default="expenses.approve", max_length=80)),
                ("priority", models.PositiveIntegerField(default=100)),
                ("is_enabled", models.BooleanField(default=True)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(class)s_set", to="companies.company", verbose_name="Empresa")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_created", to=settings.AUTH_USER_MODEL, verbose_name="Creado por")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(class)s_set", to="tenants.tenant", verbose_name="Tenant")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Actualizado por")),
            ],
            options={
                "verbose_name": "Política de aprobación de gastos",
                "ordering": ["-min_amount", "priority"],
            },
        ),
        migrations.CreateModel(
            name="RecurringExpense",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Creado")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Actualizado")),
                ("is_active", models.BooleanField(default=True, verbose_name="Activo")),
                ("deleted_at", models.DateTimeField(blank=True, null=True, verbose_name="Eliminado")),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("code", models.CharField(max_length=30)),
                ("name", models.CharField(max_length=150)),
                ("description", models.CharField(max_length=255)),
                ("amount", models.DecimalField(decimal_places=4, max_digits=18, validators=[django.core.validators.MinValueValidator(Decimal("0.0001"))])),
                ("currency", models.CharField(default="VES", max_length=3)),
                ("frequency", models.CharField(choices=[("daily", "Diario"), ("weekly", "Semanal"), ("monthly", "Mensual"), ("quarterly", "Trimestral"), ("yearly", "Anual")], default="monthly", max_length=20)),
                ("day_of_month", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("next_run", models.DateField()),
                ("end_date", models.DateField(blank=True, null=True)),
                ("auto_submit", models.BooleanField(default=False)),
                ("is_enabled", models.BooleanField(default=True)),
                ("last_generated_at", models.DateTimeField(blank=True, null=True)),
                ("notes", models.TextField(blank=True)),
                ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="recurring_expenses", to="branches.branch")),
                ("category", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="recurring_expenses", to="expenses.expensecategory")),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(class)s_set", to="companies.company", verbose_name="Empresa")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_created", to=settings.AUTH_USER_MODEL, verbose_name="Creado por")),
                ("financial_account", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to="treasury.financialaccount")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(class)s_set", to="tenants.tenant", verbose_name="Tenant")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Actualizado por")),
            ],
            options={
                "verbose_name": "Gasto recurrente",
                "ordering": ["next_run"],
                "unique_together": {("company", "code")},
            },
        ),
        migrations.AddField(
            model_name="expense",
            name="approval_policy",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="expenses", to="expenses.expenseapprovalpolicy"),
        ),
        migrations.AddField(
            model_name="expense",
            name="approved_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="expense",
            name="approved_by",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="expenses_approved", to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name="expense",
            name="rejection_reason",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="expense",
            name="requires_approval",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="expense",
            name="submitted_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="expense",
            name="submitted_by",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="expenses_submitted", to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name="expense",
            name="recurring_source",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="generated_expenses", to="expenses.recurringexpense"),
        ),
        migrations.AlterField(
            model_name="expense",
            name="status",
            field=models.CharField(
                choices=[
                    ("draft", "Borrador"),
                    ("pending_approval", "Pendiente de aprobación"),
                    ("approved", "Aprobado"),
                    ("rejected", "Rechazado"),
                    ("confirmed", "Confirmado"),
                    ("voided", "Anulado"),
                ],
                default="draft",
                max_length=20,
            ),
        ),
        migrations.CreateModel(
            name="ExpenseApprovalLog",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Creado")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Actualizado")),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("action", models.CharField(choices=[("submit", "Enviado a aprobación"), ("approve", "Aprobado"), ("reject", "Rechazado"), ("confirm", "Confirmado"), ("void", "Anulado")], max_length=20)),
                ("notes", models.TextField(blank=True)),
                ("amount_snapshot", models.DecimalField(blank=True, decimal_places=4, max_digits=18, null=True)),
                ("actor", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(class)s_set", to="companies.company", verbose_name="Empresa")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_created", to=settings.AUTH_USER_MODEL, verbose_name="Creado por")),
                ("expense", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="approval_logs", to="expenses.expense")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(class)s_set", to="tenants.tenant", verbose_name="Tenant")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Actualizado por")),
            ],
            options={
                "verbose_name": "Log de aprobación de gasto",
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddIndex(
            model_name="expenseapprovalpolicy",
            index=models.Index(fields=["company", "is_enabled", "min_amount"], name="expenses_ex_company_pol_idx"),
        ),
        migrations.AddIndex(
            model_name="recurringexpense",
            index=models.Index(fields=["company", "is_enabled", "next_run"], name="expenses_re_company_run_idx"),
        ),
    ]
