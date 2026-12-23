import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Tenant",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Creado")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Actualizado")),
                ("is_active", models.BooleanField(default=True, verbose_name="Activo")),
                ("deleted_at", models.DateTimeField(blank=True, null=True, verbose_name="Eliminado")),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=255, verbose_name="Nombre")),
                ("slug", models.SlugField(max_length=100, unique=True, verbose_name="Slug")),
                ("legal_name", models.CharField(blank=True, max_length=255, verbose_name="Razón social del titular")),
                ("tax_id", models.CharField(blank=True, max_length=30, verbose_name="RIF / identificación fiscal")),
                ("email", models.EmailField(blank=True, max_length=254, verbose_name="Correo de contacto")),
                ("phone", models.CharField(blank=True, max_length=30, verbose_name="Teléfono")),
                ("status", models.CharField(choices=[("active", "Activo"), ("trial", "Prueba"), ("suspended", "Suspendido"), ("cancelled", "Cancelado")], default="trial", max_length=20, verbose_name="Estado")),
                ("default_currency", models.CharField(default="VES", max_length=3, verbose_name="Moneda predeterminada")),
                ("timezone", models.CharField(default="America/Caracas", max_length=50, verbose_name="Zona horaria")),
                ("notes", models.TextField(blank=True, verbose_name="Notas internas")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_created", to=settings.AUTH_USER_MODEL, verbose_name="Creado por")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Actualizado por")),
            ],
            options={
                "verbose_name": "Tenant",
                "verbose_name_plural": "Tenants",
                "ordering": ["name"],
            },
        ),
    ]
