"""
Roles, permisos y membresías del sistema SIGE.
Un usuario puede pertenecer a múltiples empresas con roles distintos.
"""
import uuid
from django.db import models
from django.conf import settings
from apps.core.models import TimeStampedModel, SoftDeleteModel


class Permission(models.Model):
    """
    Permiso granular del sistema.
    Formato de código: <modulo>.<accion>
    Ejemplos: sales.create, inventory.adjust, reports.view_costs
    """

    code = models.CharField(max_length=100, unique=True, verbose_name="Código")
    name = models.CharField(max_length=150, verbose_name="Nombre")
    module = models.CharField(max_length=50, verbose_name="Módulo")
    description = models.TextField(blank=True, verbose_name="Descripción")

    class Meta:
        verbose_name = "Permiso"
        verbose_name_plural = "Permisos"
        ordering = ["module", "code"]

    def __str__(self):
        return self.code


class Role(TimeStampedModel, SoftDeleteModel):
    """
    Rol de una empresa (o rol de sistema del tenant).
    Los roles de sistema (is_system=True) son plantillas; los de empresa se clonan o se crean propios.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="roles",
        null=True,
        blank=True,
        verbose_name="Tenant",
        help_text="Null = rol de sistema global (plantilla).",
    )
    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="roles",
        null=True,
        blank=True,
        verbose_name="Empresa",
        help_text="Null = rol a nivel de tenant o sistema.",
    )
    code = models.CharField(max_length=50, verbose_name="Código")
    name = models.CharField(max_length=100, verbose_name="Nombre")
    description = models.TextField(blank=True, verbose_name="Descripción")
    is_system = models.BooleanField(default=False, verbose_name="Rol de sistema")
    permissions = models.ManyToManyField(
        Permission, through="RolePermission", related_name="roles", blank=True
    )

    class Meta:
        verbose_name = "Rol"
        verbose_name_plural = "Roles"
        ordering = ["name"]
        unique_together = [("tenant", "company", "code")]

    def __str__(self):
        return self.name


class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE)

    class Meta:
        unique_together = [("role", "permission")]
        verbose_name = "Permiso de rol"
        verbose_name_plural = "Permisos de rol"


class UserMembership(TimeStampedModel, SoftDeleteModel):
    """
    Membresía de un usuario en un tenant/empresa.
    Define el alcance organizacional del usuario.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memberships",
        verbose_name="Usuario",
    )
    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="memberships",
        verbose_name="Tenant",
    )
    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="memberships",
        null=True,
        blank=True,
        verbose_name="Empresa",
        help_text="Null = acceso a nivel de tenant (todas las empresas del tenant según permisos).",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="memberships",
        null=True,
        blank=True,
        verbose_name="Rol principal",
    )
    is_owner = models.BooleanField(
        default=False,
        verbose_name="Propietario",
        help_text="Propietario de la empresa o del tenant.",
    )

    class Meta:
        verbose_name = "Membresía"
        verbose_name_plural = "Membresías"
        unique_together = [("user", "tenant", "company")]
        indexes = [
            models.Index(fields=["user", "is_active"]),
            models.Index(fields=["tenant", "is_active"]),
            models.Index(fields=["company", "is_active"]),
        ]

    def __str__(self):
        scope = self.company or self.tenant
        return f"{self.user.email} @ {scope}"


class UserBranchAccess(TimeStampedModel):
    """Restricción opcional de acceso a sucursales específicas."""

    membership = models.ForeignKey(
        UserMembership,
        on_delete=models.CASCADE,
        related_name="branch_accesses",
        verbose_name="Membresía",
    )
    branch = models.ForeignKey(
        "branches.Branch",
        on_delete=models.CASCADE,
        related_name="user_accesses",
        verbose_name="Sucursal",
    )
    can_view = models.BooleanField(default=True)
    can_operate = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Acceso a sucursal"
        verbose_name_plural = "Accesos a sucursales"
        unique_together = [("membership", "branch")]
