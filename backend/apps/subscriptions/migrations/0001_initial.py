import uuid
import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("tenants", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Plan",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Creado")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Actualizado")),
                ("is_active", models.BooleanField(default=True, verbose_name="Activo")),
                ("deleted_at", models.DateTimeField(blank=True, null=True, verbose_name="Eliminado")),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("code", models.CharField(max_length=50, unique=True, verbose_name="Código")),
                ("name", models.CharField(max_length=100, verbose_name="Nombre")),
                ("description", models.TextField(blank=True, verbose_name="Descripción")),
                ("price_monthly", models.DecimalField(decimal_places=2, default=0, max_digits=12, validators=[django.core.validators.MinValueValidator(0)], verbose_name="Precio mensual")),
                ("price_yearly", models.DecimalField(decimal_places=2, default=0, max_digits=12, validators=[django.core.validators.MinValueValidator(0)], verbose_name="Precio anual")),
                ("currency", models.CharField(default="USD", max_length=3, verbose_name="Moneda del plan")),
                ("is_public", models.BooleanField(default=True, verbose_name="Visible públicamente")),
                ("sort_order", models.PositiveIntegerField(default=0, verbose_name="Orden")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_created", to=settings.AUTH_USER_MODEL, verbose_name="Creado por")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Actualizado por")),
            ],
            options={
                "verbose_name": "Plan",
                "verbose_name_plural": "Planes",
                "ordering": ["sort_order", "name"],
            },
        ),
        migrations.CreateModel(
            name="PlanFeature",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Creado")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Actualizado")),
                ("key", models.CharField(max_length=80, verbose_name="Clave")),
                ("value", models.CharField(help_text="Número, booleano (true/false) o texto según la característica.", max_length=255, verbose_name="Valor")),
                ("description", models.CharField(blank=True, max_length=255, verbose_name="Descripción")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_created", to=settings.AUTH_USER_MODEL, verbose_name="Creado por")),
                ("plan", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="features", to="subscriptions.plan", verbose_name="Plan")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Actualizado por")),
            ],
            options={
                "verbose_name": "Característica de plan",
                "verbose_name_plural": "Características de plan",
                "ordering": ["key"],
                "unique_together": {("plan", "key")},
            },
        ),
        migrations.CreateModel(
            name="Subscription",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Creado")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Actualizado")),
                ("is_active", models.BooleanField(default=True, verbose_name="Activo")),
                ("deleted_at", models.DateTimeField(blank=True, null=True, verbose_name="Eliminado")),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("status", models.CharField(choices=[("trial", "Prueba"), ("active", "Activa"), ("past_due", "Pago pendiente"), ("suspended", "Suspendida"), ("cancelled", "Cancelada")], default="trial", max_length=20, verbose_name="Estado")),
                ("billing_cycle", models.CharField(choices=[("monthly", "Mensual"), ("quarterly", "Trimestral"), ("semiannual", "Semestral"), ("yearly", "Anual")], default="monthly", max_length=20, verbose_name="Ciclo de facturación")),
                ("starts_at", models.DateTimeField(verbose_name="Inicio")),
                ("ends_at", models.DateTimeField(blank=True, null=True, verbose_name="Fin")),
                ("trial_ends_at", models.DateTimeField(blank=True, null=True, verbose_name="Fin de prueba")),
                ("cancelled_at", models.DateTimeField(blank=True, null=True, verbose_name="Cancelada en")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_created", to=settings.AUTH_USER_MODEL, verbose_name="Creado por")),
                ("plan", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="subscriptions", to="subscriptions.plan", verbose_name="Plan")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="subscriptions", to="tenants.tenant", verbose_name="Tenant")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Actualizado por")),
            ],
            options={
                "verbose_name": "Suscripción",
                "verbose_name_plural": "Suscripciones",
                "ordering": ["-starts_at"],
            },
        ),
    ]
