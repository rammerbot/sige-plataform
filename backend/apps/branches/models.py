"""
Sucursales del sistema SIGE.
Cada empresa puede tener múltiples sucursales con inventarios independientes.
"""
import uuid
from django.db import models
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class Branch(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Sucursal operativa de una empresa legal."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30, verbose_name="Código")
    name = models.CharField(max_length=150, verbose_name="Nombre")
    address = models.TextField(blank=True, verbose_name="Dirección")
    state = models.CharField(max_length=100, blank=True, verbose_name="Estado")
    municipality = models.CharField(max_length=100, blank=True, verbose_name="Municipio")
    city = models.CharField(max_length=100, blank=True, verbose_name="Ciudad")
    phone = models.CharField(max_length=30, blank=True, verbose_name="Teléfono")
    manager_name = models.CharField(max_length=150, blank=True, verbose_name="Responsable")
    opening_hours = models.CharField(max_length=255, blank=True, verbose_name="Horario")

    is_main = models.BooleanField(default=False, verbose_name="Sucursal principal")

    class Meta:
        verbose_name = "Sucursal"
        verbose_name_plural = "Sucursales"
        ordering = ["company", "name"]
        unique_together = [("company", "code")]
        indexes = [
            models.Index(fields=["company", "is_active"]),
            models.Index(fields=["tenant", "is_active"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.company})"

    def save(self, *args, **kwargs):
        # Garantizar coherencia tenant = company.tenant
        if self.company_id and (not self.tenant_id or self.tenant_id != self.company.tenant_id):
            self.tenant_id = self.company.tenant_id
        super().save(*args, **kwargs)
