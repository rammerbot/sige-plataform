"""
Modelos base y utilidades compartidas del sistema SIGE.
"""
from django.db import models
from django.conf import settings
from django.utils import timezone


class TimeStampedModel(models.Model):
    """Modelo abstracto con timestamps y auditoría básica."""

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Actualizado")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(class)s_created",
        verbose_name="Creado por",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(class)s_updated",
        verbose_name="Actualizado por",
    )

    class Meta:
        abstract = True


class SoftDeleteModel(models.Model):
    """Soporte para soft-delete (no borrar físicamente datos históricos)."""

    is_active = models.BooleanField(default=True, verbose_name="Activo")
    deleted_at = models.DateTimeField(null=True, blank=True, verbose_name="Eliminado")

    class Meta:
        abstract = True

    def soft_delete(self, user=None):
        self.is_active = False
        self.deleted_at = timezone.now()
        update_fields = ["is_active", "deleted_at", "updated_at"]
        if user and hasattr(self, "updated_by"):
            self.updated_by = user
            update_fields.append("updated_by")
        self.save(update_fields=update_fields)

    def restore(self, user=None):
        self.is_active = True
        self.deleted_at = None
        update_fields = ["is_active", "deleted_at", "updated_at"]
        if user and hasattr(self, "updated_by"):
            self.updated_by = user
            update_fields.append("updated_by")
        self.save(update_fields=update_fields)


class TenantScopedModel(models.Model):
    """
    Modelo abstracto que obliga a pertenecer a un tenant.
    Todas las entidades operativas deben heredar de este (o de CompanyScopedModel).
    """

    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.PROTECT,
        related_name="%(class)s_set",
        verbose_name="Tenant",
    )

    class Meta:
        abstract = True


class CompanyScopedModel(TenantScopedModel):
    """
    Modelo abstracto con tenant + empresa legal.
    Usar en casi todas las entidades operativas (inventario, ventas, finanzas, etc.).
    """

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.PROTECT,
        related_name="%(class)s_set",
        verbose_name="Empresa",
    )

    class Meta:
        abstract = True
