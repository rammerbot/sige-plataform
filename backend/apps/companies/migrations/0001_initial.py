import uuid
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
            name="Company",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Creado")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Actualizado")),
                ("is_active", models.BooleanField(default=True, verbose_name="Activo")),
                ("deleted_at", models.DateTimeField(blank=True, null=True, verbose_name="Eliminado")),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("code", models.CharField(max_length=30, verbose_name="Código interno")),
                ("legal_name", models.CharField(max_length=255, verbose_name="Razón social")),
                ("trade_name", models.CharField(blank=True, max_length=255, verbose_name="Nombre comercial")),
                ("tax_id", models.CharField(max_length=30, verbose_name="RIF")),
                ("taxpayer_type", models.CharField(choices=[("ordinary", "Ordinario"), ("special", "Especial"), ("formal", "Formal")], default="ordinary", max_length=20, verbose_name="Tipo de contribuyente")),
                ("economic_activity", models.CharField(blank=True, max_length=255, verbose_name="Actividad económica")),
                ("address", models.TextField(blank=True, verbose_name="Dirección fiscal")),
                ("state", models.CharField(blank=True, max_length=100, verbose_name="Estado")),
                ("municipality", models.CharField(blank=True, max_length=100, verbose_name="Municipio")),
                ("city", models.CharField(blank=True, max_length=100, verbose_name="Ciudad")),
                ("phone", models.CharField(blank=True, max_length=30, verbose_name="Teléfono")),
                ("email", models.EmailField(blank=True, max_length=254, verbose_name="Correo")),
                ("logo", models.ImageField(blank=True, null=True, upload_to="companies/logos/", verbose_name="Logotipo")),
                ("functional_currency", models.CharField(default="VES", max_length=3, verbose_name="Moneda funcional")),
                ("timezone", models.CharField(default="America/Caracas", max_length=50, verbose_name="Zona horaria")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_created", to=settings.AUTH_USER_MODEL, verbose_name="Creado por")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="%(class)s_set", to="tenants.tenant", verbose_name="Tenant")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Actualizado por")),
            ],
            options={
                "verbose_name": "Empresa",
                "verbose_name_plural": "Empresas",
                "ordering": ["legal_name"],
            },
        ),
        migrations.CreateModel(
            name="CompanySettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Creado")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Actualizado")),
                ("allow_negative_stock", models.BooleanField(default=False, verbose_name="Permitir stock negativo")),
                ("cost_method", models.CharField(choices=[("fifo", "FIFO"), ("weighted_average", "Promedio ponderado")], default="weighted_average", max_length=20, verbose_name="Método de costeo")),
                ("require_customer_on_sale", models.BooleanField(default=False, verbose_name="Exigir cliente en venta")),
                ("default_sales_channel", models.CharField(blank=True, max_length=50, verbose_name="Canal de venta por defecto")),
                ("fiscal_enabled", models.BooleanField(default=False, verbose_name="Facturación fiscal activa")),
                ("default_tax_rate", models.DecimalField(decimal_places=2, default=16, max_digits=5, verbose_name="Alícuota IVA por defecto (%)")),
                ("extra", models.JSONField(blank=True, default=dict, verbose_name="Configuración adicional")),
                ("company", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="settings", to="companies.company", verbose_name="Empresa")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_created", to=settings.AUTH_USER_MODEL, verbose_name="Creado por")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Actualizado por")),
            ],
            options={
                "verbose_name": "Configuración de empresa",
                "verbose_name_plural": "Configuraciones de empresa",
            },
        ),
        migrations.AddIndex(
            model_name="company",
            index=models.Index(fields=["tenant", "is_active"], name="companies_c_tenant__idx"),
        ),
        migrations.AlterUniqueTogether(
            name="company",
            unique_together={("tenant", "tax_id"), ("tenant", "code")},
        ),
    ]
