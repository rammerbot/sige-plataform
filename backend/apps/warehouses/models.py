"""
Almacenes del sistema SIGE.
Cada sucursal puede tener varios almacenes con existencias independientes.
"""
import uuid
from django.db import models
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class Warehouse(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Almacén / depósito de una sucursal."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    branch = models.ForeignKey(
        "branches.Branch",
        on_delete=models.PROTECT,
        related_name="warehouses",
        verbose_name="Sucursal",
    )
    code = models.CharField(max_length=30, verbose_name="Código")
    name = models.CharField(max_length=150, verbose_name="Nombre")
    description = models.TextField(blank=True, verbose_name="Descripción")

    TYPE_GENERAL = "general"
    TYPE_SHOWROOM = "showroom"
    TYPE_TRANSIT = "transit"
    TYPE_RESERVED = "reserved"
    TYPE_DAMAGED = "damaged"
    TYPE_RETURNS = "returns"
    TYPE_OTHER = "other"
    TYPE_CHOICES = [
        (TYPE_GENERAL, "Almacén general"),
        (TYPE_SHOWROOM, "Exhibición"),
        (TYPE_TRANSIT, "En tránsito"),
        (TYPE_RESERVED, "Reservado"),
        (TYPE_DAMAGED, "Dañado"),
        (TYPE_RETURNS, "Devoluciones"),
        (TYPE_OTHER, "Otro"),
    ]
    warehouse_type = models.CharField(
        max_length=20, choices=TYPE_CHOICES, default=TYPE_GENERAL, verbose_name="Tipo"
    )

    is_default = models.BooleanField(default=False, verbose_name="Almacén por defecto de la sucursal")
    allows_sales = models.BooleanField(default=True, verbose_name="Permite ventas")

    class Meta:
        verbose_name = "Almacén"
        verbose_name_plural = "Almacenes"
        ordering = ["branch", "name"]
        unique_together = [("branch", "code")]
        indexes = [
            models.Index(fields=["company", "is_active"]),
            models.Index(fields=["branch", "is_active"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.branch.name})"

    def save(self, *args, **kwargs):
        if self.branch_id:
            if not self.company_id or self.company_id != self.branch.company_id:
                self.company_id = self.branch.company_id
            if not self.tenant_id or self.tenant_id != self.branch.tenant_id:
                self.tenant_id = self.branch.tenant_id
        super().save(*args, **kwargs)
