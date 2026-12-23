import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("branches", "0001_initial"),
        ("companies", "0001_initial"),
        ("tenants", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Warehouse",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Creado")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Actualizado")),
                ("is_active", models.BooleanField(default=True, verbose_name="Activo")),
                ("deleted_at", models.DateTimeField(blank=True, null=True, verbose_name="Eliminado")),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("code", models.CharField(max_length=30, verbose_name="Código")),
                ("name", models.CharField(max_length=150, verbose_name="Nombre")),
                ("description", models.TextField(blank=True, verbose_name="Descripción")),
                ("warehouse_type", models.CharField(choices=[("general", "Almacén general"), ("showroom", "Exhibición"), ("transit", "En tránsito"), ("reserved", "Reservado"), ("damaged", "Dañado"), ("returns", "Devoluciones"), ("other", "Otro")], default="general", max_length=20, verbose_name="Tipo")),
                ("is_default", models.BooleanField(default=False, verbose_name="Almacén por defecto de la sucursal")),
                ("allows_sales", models.BooleanField(default=True, verbose_name="Permite ventas")),
                ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="warehouses", to="branches.branch", verbose_name="Sucursal")),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(class)s_set", to="companies.company", verbose_name="Empresa")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_created", to=settings.AUTH_USER_MODEL, verbose_name="Creado por")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(class)s_set", to="tenants.tenant", verbose_name="Tenant")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Actualizado por")),
            ],
            options={
                "verbose_name": "Almacén",
                "verbose_name_plural": "Almacenes",
                "ordering": ["branch", "name"],
            },
        ),
        migrations.AddIndex(
            model_name="warehouse",
            index=models.Index(fields=["company", "is_active"], name="warehouses_w_company_idx"),
        ),
        migrations.AddIndex(
            model_name="warehouse",
            index=models.Index(fields=["branch", "is_active"], name="warehouses_w_branch_idx"),
        ),
        migrations.AlterUniqueTogether(
            name="warehouse",
            unique_together={("branch", "code")},
        ),
    ]
