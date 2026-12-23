# Generated for SIGE Phase 2
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.CreateModel(
            name="User",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("password", models.CharField(max_length=128, verbose_name="password")),
                ("last_login", models.DateTimeField(blank=True, null=True, verbose_name="Último acceso")),
                ("is_superuser", models.BooleanField(default=False, help_text="Designates that this user has all permissions without explicitly assigning them.", verbose_name="superuser status")),
                ("email", models.EmailField(max_length=254, unique=True, verbose_name="Correo electrónico")),
                ("first_name", models.CharField(blank=True, max_length=150, verbose_name="Nombre")),
                ("last_name", models.CharField(blank=True, max_length=150, verbose_name="Apellido")),
                ("phone", models.CharField(blank=True, max_length=30, verbose_name="Teléfono")),
                ("is_active", models.BooleanField(default=True, verbose_name="Activo")),
                ("is_staff", models.BooleanField(default=False, verbose_name="Staff")),
                ("is_platform_admin", models.BooleanField(default=False, help_text="Puede administrar tenants, planes y toda la plataforma.", verbose_name="Administrador global SaaS")),
                ("date_joined", models.DateTimeField(default=django.utils.timezone.now, verbose_name="Fecha de registro")),
                ("preferred_language", models.CharField(default="es", max_length=10, verbose_name="Idioma")),
                ("timezone", models.CharField(default="America/Caracas", max_length=50, verbose_name="Zona horaria")),
                ("groups", models.ManyToManyField(blank=True, help_text="The groups this user belongs to.", related_name="user_set", related_query_name="user", to="auth.group", verbose_name="groups")),
                ("user_permissions", models.ManyToManyField(blank=True, help_text="Specific permissions for this user.", related_name="user_set", related_query_name="user", to="auth.permission", verbose_name="user permissions")),
            ],
            options={
                "verbose_name": "Usuario",
                "verbose_name_plural": "Usuarios",
                "ordering": ["email"],
            },
        ),
    ]
