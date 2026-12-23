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
            name="Permission",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(max_length=100, unique=True, verbose_name="Código")),
                ("name", models.CharField(max_length=150, verbose_name="Nombre")),
                ("module", models.CharField(max_length=50, verbose_name="Módulo")),
                ("description", models.TextField(blank=True, verbose_name="Descripción")),
            ],
            options={
                "verbose_name": "Permiso",
                "verbose_name_plural": "Permisos",
                "ordering": ["module", "code"],
            },
        ),
        migrations.CreateModel(
            name="Role",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Creado")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Actualizado")),
                ("is_active", models.BooleanField(default=True, verbose_name="Activo")),
                ("deleted_at", models.DateTimeField(blank=True, null=True, verbose_name="Eliminado")),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("code", models.CharField(max_length=50, verbose_name="Código")),
                ("name", models.CharField(max_length=100, verbose_name="Nombre")),
                ("description", models.TextField(blank=True, verbose_name="Descripción")),
                ("is_system", models.BooleanField(default=False, verbose_name="Rol de sistema")),
                ("company", models.ForeignKey(blank=True, help_text="Null = rol a nivel de tenant o sistema.", null=True, on_delete=django.db.models.deletion.CASCADE, related_name="roles", to="companies.company", verbose_name="Empresa")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_created", to=settings.AUTH_USER_MODEL, verbose_name="Creado por")),
                ("tenant", models.ForeignKey(blank=True, help_text="Null = rol de sistema global (plantilla).", null=True, on_delete=django.db.models.deletion.CASCADE, related_name="roles", to="tenants.tenant", verbose_name="Tenant")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Actualizado por")),
            ],
            options={
                "verbose_name": "Rol",
                "verbose_name_plural": "Roles",
                "ordering": ["name"],
                "unique_together": {("tenant", "company", "code")},
            },
        ),
        migrations.CreateModel(
            name="UserMembership",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Creado")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Actualizado")),
                ("is_active", models.BooleanField(default=True, verbose_name="Activo")),
                ("deleted_at", models.DateTimeField(blank=True, null=True, verbose_name="Eliminado")),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("is_owner", models.BooleanField(default=False, help_text="Propietario de la empresa o del tenant.", verbose_name="Propietario")),
                ("company", models.ForeignKey(blank=True, help_text="Null = acceso a nivel de tenant (todas las empresas del tenant según permisos).", null=True, on_delete=django.db.models.deletion.CASCADE, related_name="memberships", to="companies.company", verbose_name="Empresa")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_created", to=settings.AUTH_USER_MODEL, verbose_name="Creado por")),
                ("role", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="memberships", to="permissions.role", verbose_name="Rol principal")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="memberships", to="tenants.tenant", verbose_name="Tenant")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Actualizado por")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="memberships", to=settings.AUTH_USER_MODEL, verbose_name="Usuario")),
            ],
            options={
                "verbose_name": "Membresía",
                "verbose_name_plural": "Membresías",
                "unique_together": {("user", "tenant", "company")},
            },
        ),
        migrations.CreateModel(
            name="RolePermission",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("permission", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="permissions.permission")),
                ("role", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="permissions.role")),
            ],
            options={
                "verbose_name": "Permiso de rol",
                "verbose_name_plural": "Permisos de rol",
                "unique_together": {("role", "permission")},
            },
        ),
        migrations.AddField(
            model_name="role",
            name="permissions",
            field=models.ManyToManyField(blank=True, related_name="roles", through="permissions.RolePermission", to="permissions.permission"),
        ),
        migrations.CreateModel(
            name="UserBranchAccess",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Creado")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Actualizado")),
                ("can_view", models.BooleanField(default=True)),
                ("can_operate", models.BooleanField(default=True)),
                ("branch", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="user_accesses", to="branches.branch", verbose_name="Sucursal")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_created", to=settings.AUTH_USER_MODEL, verbose_name="Creado por")),
                ("membership", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="branch_accesses", to="permissions.usermembership", verbose_name="Membresía")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Actualizado por")),
            ],
            options={
                "verbose_name": "Acceso a sucursal",
                "verbose_name_plural": "Accesos a sucursales",
                "unique_together": {("membership", "branch")},
            },
        ),
        migrations.AddIndex(
            model_name="usermembership",
            index=models.Index(fields=["user", "is_active"], name="permissions_user_active_idx"),
        ),
        migrations.AddIndex(
            model_name="usermembership",
            index=models.Index(fields=["tenant", "is_active"], name="permissions_tenant_active_idx"),
        ),
        migrations.AddIndex(
            model_name="usermembership",
            index=models.Index(fields=["company", "is_active"], name="permissions_company_active_idx"),
        ),
    ]
