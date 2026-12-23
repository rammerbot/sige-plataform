import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("companies", "0001_initial"),
        ("tenants", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Branch",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Creado")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Actualizado")),
                ("is_active", models.BooleanField(default=True, verbose_name="Activo")),
                ("deleted_at", models.DateTimeField(blank=True, null=True, verbose_name="Eliminado")),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("code", models.CharField(max_length=30, verbose_name="Código")),
                ("name", models.CharField(max_length=150, verbose_name="Nombre")),
                ("address", models.TextField(blank=True, verbose_name="Dirección")),
                ("state", models.CharField(blank=True, max_length=100, verbose_name="Estado")),
                ("municipality", models.CharField(blank=True, max_length=100, verbose_name="Municipio")),
                ("city", models.CharField(blank=True, max_length=100, verbose_name="Ciudad")),
                ("phone", models.CharField(blank=True, max_length=30, verbose_name="Teléfono")),
                ("manager_name", models.CharField(blank=True, max_length=150, verbose_name="Responsable")),
                ("opening_hours", models.CharField(blank=True, max_length=255, verbose_name="Horario")),
                ("is_main", models.BooleanField(default=False, verbose_name="Sucursal principal")),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(class)s_set", to="companies.company", verbose_name="Empresa")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_created", to=settings.AUTH_USER_MODEL, verbose_name="Creado por")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(class)s_set", to="tenants.tenant", verbose_name="Tenant")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Actualizado por")),
            ],
            options={
                "verbose_name": "Sucursal",
                "verbose_name_plural": "Sucursales",
                "ordering": ["company", "name"],
            },
        ),
        migrations.AddIndex(
            model_name="branch",
            index=models.Index(fields=["company", "is_active"], name="branches_br_company_idx"),
        ),
        migrations.AddIndex(
            model_name="branch",
            index=models.Index(fields=["tenant", "is_active"], name="branches_br_tenant_idx"),
        ),
        migrations.AlterUniqueTogether(
            name="branch",
            unique_together={("company", "code")},
        ),
    ]
