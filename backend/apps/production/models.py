"""
Producción, BOM/recetas, combos y restaurantes (Spec §21–22 / Fase 9).
"""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class BillOfMaterials(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Lista de materiales / receta para un producto fabricado o recipe/combo."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.CASCADE, related_name="boms",
        help_text="Producto terminado (manufactured/recipe/combo)",
    )
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=150)
    version = models.PositiveIntegerField(default=1)
    output_quantity = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("1"),
        validators=[MinValueValidator(Decimal("0.000001"))],
        help_text="Cantidad de producto terminado que produce esta BOM",
    )
    notes = models.TextField(blank=True)
    is_default = models.BooleanField(default=True)

    class Meta:
        unique_together = [("company", "code")]
        verbose_name = "Lista de materiales"
        ordering = ["product__sku", "-version"]


class BOMLine(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bom = models.ForeignKey(BillOfMaterials, on_delete=models.CASCADE, related_name="lines")
    component = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="bom_usages"
    )
    quantity = models.DecimalField(
        max_digits=18, decimal_places=6, validators=[MinValueValidator(Decimal("0.000001"))]
    )
    waste_percent = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal("0"))
    notes = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "Componente BOM"


class ProductionOrder(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Borrador"
        RELEASED = "released", "Liberada"
        IN_PROGRESS = "in_progress", "En proceso"
        COMPLETED = "completed", "Completada"
        CANCELLED = "cancelled", "Anulada"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=40)
    bom = models.ForeignKey(BillOfMaterials, on_delete=models.PROTECT, related_name="orders")
    warehouse = models.ForeignKey("warehouses.Warehouse", on_delete=models.PROTECT, related_name="production_orders")
    quantity = models.DecimalField(max_digits=18, decimal_places=6, validators=[MinValueValidator(Decimal("0.000001"))])
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    planned_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = [("company", "number")]
        ordering = ["-created_at"]


class DiningArea(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Área de restaurante (salón, terraza, etc.)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    branch = models.ForeignKey("branches.Branch", on_delete=models.CASCADE, related_name="dining_areas")
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=100)

    class Meta:
        unique_together = [("company", "branch", "code")]


class DiningTable(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    class Status(models.TextChoices):
        FREE = "free", "Libre"
        OCCUPIED = "occupied", "Ocupada"
        RESERVED = "reserved", "Reservada"
        BILLING = "billing", "Cuenta"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    area = models.ForeignKey(DiningArea, on_delete=models.CASCADE, related_name="tables")
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=80)
    seats = models.PositiveIntegerField(default=4)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.FREE)

    class Meta:
        unique_together = [("company", "area", "code")]


class TableOrder(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Comanda de mesa (restaurante)."""
    class Status(models.TextChoices):
        OPEN = "open", "Abierta"
        SENT = "sent", "En cocina"
        READY = "ready", "Lista"
        SERVED = "served", "Servida"
        BILLED = "billed", "Facturada"
        CANCELLED = "cancelled", "Anulada"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    table = models.ForeignKey(DiningTable, on_delete=models.PROTECT, related_name="orders")
    number = models.CharField(max_length=40)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    waiter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="table_orders"
    )
    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.SET_NULL, null=True, blank=True, related_name="table_orders"
    )
    sale = models.ForeignKey(
        "sales.Sale", on_delete=models.SET_NULL, null=True, blank=True, related_name="table_orders"
    )
    covers = models.PositiveIntegerField(default=1)
    notes = models.TextField(blank=True)
    service_charge = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))

    class Meta:
        unique_together = [("company", "number")]
        ordering = ["-created_at"]


class TableOrderLine(TimeStampedModel, CompanyScopedModel):
    class PrepStatus(models.TextChoices):
        PENDING = "pending", "Pendiente"
        PREPARING = "preparing", "Preparando"
        READY = "ready", "Listo"
        SERVED = "served", "Servido"
        CANCELLED = "cancelled", "Anulado"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(TableOrder, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="+")
    quantity = models.DecimalField(max_digits=18, decimal_places=6, validators=[MinValueValidator(Decimal("0.000001"))])
    unit_price = models.DecimalField(max_digits=18, decimal_places=4)
    line_total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    prep_status = models.CharField(max_length=20, choices=PrepStatus.choices, default=PrepStatus.PENDING)
    modifiers = models.JSONField(default=list, blank=True)
    notes = models.CharField(max_length=200, blank=True)
