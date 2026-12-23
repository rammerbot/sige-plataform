"""
Módulo de inventario (Fase 3 / Sección 9 de la especificación).
Existencias, kardex, transferencias, ajustes, conteos, lotes y series.
"""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class StockBalance(TimeStampedModel, CompanyScopedModel):
    """
    Existencia actual por producto/variante/almacén.
    Spec 9.1: stock físico, reservado, disponible, tránsito, dañado, cuarentena.
    Disponible = físico − reservado − no_vendible.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    warehouse = models.ForeignKey(
        "warehouses.Warehouse",
        on_delete=models.PROTECT,
        related_name="stock_balances",
        verbose_name="Almacén",
    )
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="stock_balances",
        verbose_name="Producto",
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_balances",
        verbose_name="Variante",
    )

    quantity_on_hand = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        verbose_name="Stock físico",
    )
    quantity_reserved = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Stock reservado",
    )
    quantity_in_transit = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Stock en tránsito",
    )
    quantity_damaged = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Stock dañado",
    )
    quantity_quarantine = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Stock en cuarentena",
    )

    # Costo promedio ponderado actual (RB-008: el histórico de ventas no se altera)
    avg_cost = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Costo promedio",
    )

    class Meta:
        verbose_name = "Existencia"
        verbose_name_plural = "Existencias"
        unique_together = [("warehouse", "product", "variant")]
        indexes = [
            models.Index(fields=["company", "warehouse"]),
            models.Index(fields=["company", "product"]),
        ]

    def __str__(self):
        v = f" / {self.variant}" if self.variant_id else ""
        return f"{self.product.sku}{v} @ {self.warehouse.code}: {self.quantity_on_hand}"

    @property
    def quantity_available(self):
        """Stock disponible = físico − reservado − dañado − cuarentena."""
        non_saleable = self.quantity_damaged + self.quantity_quarantine
        return self.quantity_on_hand - self.quantity_reserved - non_saleable


class StockDocument(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """
    Documento de inventario (cabecera).
    Toda entrada/salida debe tener documento o motivo identificable (regla 8).
    """

    TYPE_INITIAL = "initial"
    TYPE_ADJUSTMENT = "adjustment"
    TYPE_TRANSFER = "transfer"
    TYPE_PURCHASE_RECEIPT = "purchase_receipt"
    TYPE_SALE = "sale"
    TYPE_RETURN_CUSTOMER = "return_customer"
    TYPE_RETURN_SUPPLIER = "return_supplier"
    TYPE_PRODUCTION = "production"
    TYPE_CONSUMPTION = "consumption"
    TYPE_DAMAGE = "damage"
    TYPE_EXPIRY = "expiry"
    TYPE_COUNT = "count"
    TYPE_OTHER = "other"
    TYPE_CHOICES = [
        (TYPE_INITIAL, "Inventario inicial"),
        (TYPE_ADJUSTMENT, "Ajuste"),
        (TYPE_TRANSFER, "Transferencia"),
        (TYPE_PURCHASE_RECEIPT, "Recepción de compra"),
        (TYPE_SALE, "Venta"),
        (TYPE_RETURN_CUSTOMER, "Devolución de cliente"),
        (TYPE_RETURN_SUPPLIER, "Devolución a proveedor"),
        (TYPE_PRODUCTION, "Producción"),
        (TYPE_CONSUMPTION, "Consumo interno"),
        (TYPE_DAMAGE, "Daño / merma"),
        (TYPE_EXPIRY, "Vencimiento"),
        (TYPE_COUNT, "Inventario físico"),
        (TYPE_OTHER, "Otro"),
    ]

    STATUS_DRAFT = "draft"
    STATUS_CONFIRMED = "confirmed"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Borrador"),
        (STATUS_CONFIRMED, "Confirmado"),
        (STATUS_CANCELLED, "Anulado"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document_type = models.CharField(max_length=30, choices=TYPE_CHOICES, verbose_name="Tipo")
    number = models.CharField(max_length=40, verbose_name="Número")
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT, verbose_name="Estado"
    )
    branch = models.ForeignKey(
        "branches.Branch",
        on_delete=models.PROTECT,
        related_name="stock_documents",
        verbose_name="Sucursal",
    )
    warehouse = models.ForeignKey(
        "warehouses.Warehouse",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_documents",
        verbose_name="Almacén",
    )
    warehouse_dest = models.ForeignKey(
        "warehouses.Warehouse",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_documents_dest",
        verbose_name="Almacén destino",
    )
    document_date = models.DateField(verbose_name="Fecha del documento")
    reason = models.CharField(max_length=255, blank=True, verbose_name="Motivo")
    notes = models.TextField(blank=True, verbose_name="Notas")
    reference = models.CharField(
        max_length=100, blank=True, verbose_name="Referencia externa",
        help_text="ID de venta, compra u otro documento origen.",
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_documents_confirmed",
    )

    class Meta:
        verbose_name = "Documento de inventario"
        verbose_name_plural = "Documentos de inventario"
        unique_together = [("company", "document_type", "number")]
        ordering = ["-document_date", "-created_at"]
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "document_type"]),
        ]

    def __str__(self):
        return f"{self.get_document_type_display()} {self.number}"


class StockDocumentLine(TimeStampedModel, CompanyScopedModel):
    """Detalle de documento de inventario."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(
        StockDocument, on_delete=models.CASCADE, related_name="lines", verbose_name="Documento"
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="+", verbose_name="Producto"
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="Variante",
    )
    quantity = models.DecimalField(
        max_digits=18, decimal_places=6,
        validators=[MinValueValidator(Decimal("0.000001"))],
        verbose_name="Cantidad",
    )
    unit_cost = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Costo unitario",
    )
    lot = models.ForeignKey(
        "inventory.ProductLot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="document_lines",
        verbose_name="Lote",
    )
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "Línea de documento de inventario"
        verbose_name_plural = "Líneas de documento de inventario"

    @property
    def total_cost(self):
        return self.quantity * self.unit_cost


class StockMovement(TimeStampedModel, CompanyScopedModel):
    """
    Kardex / historial de movimientos (spec 9.4).
    Confirmados no se eliminan; se corrigen con movimientos inversos (RB-005/RB-006).
    """

    DIRECTION_IN = "in"
    DIRECTION_OUT = "out"
    DIRECTION_CHOICES = [
        (DIRECTION_IN, "Entrada"),
        (DIRECTION_OUT, "Salida"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(
        StockDocument,
        on_delete=models.PROTECT,
        related_name="movements",
        verbose_name="Documento",
    )
    document_line = models.ForeignKey(
        StockDocumentLine,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="movements",
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="movements"
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="movements",
    )
    warehouse = models.ForeignKey(
        "warehouses.Warehouse", on_delete=models.PROTECT, related_name="movements"
    )
    direction = models.CharField(max_length=10, choices=DIRECTION_CHOICES)
    quantity = models.DecimalField(
        max_digits=18, decimal_places=6,
        validators=[MinValueValidator(Decimal("0.000001"))],
    )
    unit_cost = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    total_cost = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    balance_before = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    balance_after = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    lot = models.ForeignKey(
        "inventory.ProductLot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="movements",
    )
    reason = models.CharField(max_length=255, blank=True)
    movement_date = models.DateTimeField(verbose_name="Fecha del movimiento")

    class Meta:
        verbose_name = "Movimiento de inventario"
        verbose_name_plural = "Movimientos de inventario (kardex)"
        ordering = ["-movement_date", "-created_at"]
        indexes = [
            models.Index(fields=["company", "product", "warehouse"]),
            models.Index(fields=["company", "movement_date"]),
            models.Index(fields=["document"]),
        ]

    def __str__(self):
        return f"{self.direction} {self.quantity} {self.product.sku} @ {self.warehouse.code}"


class InventoryReservation(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Reserva de stock (pedidos, POS pendiente, etc.)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    warehouse = models.ForeignKey(
        "warehouses.Warehouse", on_delete=models.PROTECT, related_name="reservations"
    )
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="+")
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    quantity = models.DecimalField(
        max_digits=18, decimal_places=6, validators=[MinValueValidator(Decimal("0.000001"))]
    )
    reference = models.CharField(max_length=100, blank=True, verbose_name="Referencia")
    expires_at = models.DateTimeField(null=True, blank=True)
    released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Reserva de inventario"
        verbose_name_plural = "Reservas de inventario"


class StockTransfer(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """
    Transferencia entre almacenes (RB-012: no es compra ni venta).
    Spec 9 + CA-11.
    """

    STATUS_DRAFT = "draft"
    STATUS_IN_TRANSIT = "in_transit"
    STATUS_RECEIVED = "received"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Borrador"),
        (STATUS_IN_TRANSIT, "En tránsito"),
        (STATUS_RECEIVED, "Recibida"),
        (STATUS_CANCELLED, "Anulada"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=40, verbose_name="Número")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    warehouse_from = models.ForeignKey(
        "warehouses.Warehouse",
        on_delete=models.PROTECT,
        related_name="transfers_out",
        verbose_name="Almacén origen",
    )
    warehouse_to = models.ForeignKey(
        "warehouses.Warehouse",
        on_delete=models.PROTECT,
        related_name="transfers_in",
        verbose_name="Almacén destino",
    )
    transfer_date = models.DateField(verbose_name="Fecha")
    notes = models.TextField(blank=True)
    stock_document_out = models.ForeignKey(
        StockDocument,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    stock_document_in = models.ForeignKey(
        StockDocument,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        verbose_name = "Transferencia de inventario"
        verbose_name_plural = "Transferencias de inventario"
        unique_together = [("company", "number")]
        ordering = ["-transfer_date", "-created_at"]

    def __str__(self):
        return f"TR-{self.number}"


class StockTransferLine(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    transfer = models.ForeignKey(
        StockTransfer, on_delete=models.CASCADE, related_name="lines"
    )
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="+")
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    quantity = models.DecimalField(
        max_digits=18, decimal_places=6, validators=[MinValueValidator(Decimal("0.000001"))]
    )
    unit_cost = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )

    class Meta:
        verbose_name = "Línea de transferencia"
        verbose_name_plural = "Líneas de transferencia"


class StockAdjustment(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Ajuste de inventario autorizado."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=40)
    warehouse = models.ForeignKey(
        "warehouses.Warehouse", on_delete=models.PROTECT, related_name="adjustments"
    )
    reason = models.CharField(max_length=255, verbose_name="Motivo")
    adjustment_date = models.DateField()
    notes = models.TextField(blank=True)
    stock_document = models.ForeignKey(
        StockDocument, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    STATUS_DRAFT = "draft"
    STATUS_CONFIRMED = "confirmed"
    STATUS_CANCELLED = "cancelled"
    status = models.CharField(max_length=20, default=STATUS_DRAFT)

    class Meta:
        verbose_name = "Ajuste de inventario"
        verbose_name_plural = "Ajustes de inventario"
        unique_together = [("company", "number")]


class StockCount(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Sesión de inventario físico (spec 9.6)."""

    STATUS_OPEN = "open"
    STATUS_COUNTING = "counting"
    STATUS_REVIEW = "review"
    STATUS_APPROVED = "approved"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_OPEN, "Abierta"),
        (STATUS_COUNTING, "En conteo"),
        (STATUS_REVIEW, "En revisión"),
        (STATUS_APPROVED, "Aprobada"),
        (STATUS_CANCELLED, "Anulada"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=40)
    warehouse = models.ForeignKey(
        "warehouses.Warehouse", on_delete=models.PROTECT, related_name="stock_counts"
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_OPEN)
    count_date = models.DateField()
    notes = models.TextField(blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        verbose_name = "Inventario físico"
        verbose_name_plural = "Inventarios físicos"
        unique_together = [("company", "number")]


class StockCountLine(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    stock_count = models.ForeignKey(
        StockCount, on_delete=models.CASCADE, related_name="lines"
    )
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="+")
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    system_quantity = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    counted_quantity = models.DecimalField(
        max_digits=18, decimal_places=6, null=True, blank=True
    )
    difference = models.DecimalField(max_digits=18, decimal_places=6, null=True, blank=True)

    class Meta:
        verbose_name = "Línea de conteo"
        verbose_name_plural = "Líneas de conteo"


class ProductLot(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Lote con vencimiento (spec 9.8 – FEFO)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="lots"
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.PROTECT, null=True, blank=True, related_name="lots"
    )
    lot_number = models.CharField(max_length=60, verbose_name="Número de lote")
    manufactured_at = models.DateField(null=True, blank=True, verbose_name="Fabricación")
    expires_at = models.DateField(null=True, blank=True, verbose_name="Vencimiento")
    warehouse = models.ForeignKey(
        "warehouses.Warehouse",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="lots",
    )
    quantity = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    supplier_ref = models.CharField(max_length=100, blank=True, verbose_name="Ref. proveedor")

    class Meta:
        verbose_name = "Lote"
        verbose_name_plural = "Lotes"
        unique_together = [("company", "product", "lot_number")]
        indexes = [models.Index(fields=["company", "expires_at"])]

    def __str__(self):
        return f"{self.lot_number} ({self.product.sku})"


class SerialNumber(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Número de serie individual (spec 9.9)."""

    STATUS_IN_STOCK = "in_stock"
    STATUS_SOLD = "sold"
    STATUS_RESERVED = "reserved"
    STATUS_DAMAGED = "damaged"
    STATUS_RETURNED = "returned"
    STATUS_CHOICES = [
        (STATUS_IN_STOCK, "En stock"),
        (STATUS_SOLD, "Vendido"),
        (STATUS_RESERVED, "Reservado"),
        (STATUS_DAMAGED, "Dañado"),
        (STATUS_RETURNED, "Devuelto"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="serials"
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.PROTECT, null=True, blank=True, related_name="serials"
    )
    serial = models.CharField(max_length=100, verbose_name="Número de serie")
    warehouse = models.ForeignKey(
        "warehouses.Warehouse",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="serials",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_IN_STOCK)
    lot = models.ForeignKey(
        ProductLot, on_delete=models.SET_NULL, null=True, blank=True, related_name="serials"
    )

    class Meta:
        verbose_name = "Número de serie"
        verbose_name_plural = "Números de serie"
        unique_together = [("company", "product", "serial")]

    def __str__(self):
        return self.serial


class StockAlert(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Alertas de inventario (spec 9.7)."""

    TYPE_MIN_STOCK = "min_stock"
    TYPE_OUT_OF_STOCK = "out_of_stock"
    TYPE_EXPIRING = "expiring"
    TYPE_EXPIRED = "expired"
    TYPE_NO_MOVEMENT = "no_movement"
    TYPE_NEGATIVE = "negative"
    TYPE_REORDER = "reorder"
    TYPE_CHOICES = [
        (TYPE_MIN_STOCK, "Stock mínimo"),
        (TYPE_OUT_OF_STOCK, "Agotado"),
        (TYPE_EXPIRING, "Próximo a vencer"),
        (TYPE_EXPIRED, "Vencido"),
        (TYPE_NO_MOVEMENT, "Sin movimiento"),
        (TYPE_NEGATIVE, "Existencia negativa"),
        (TYPE_REORDER, "Reposición"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    alert_type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.CASCADE, related_name="alerts"
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.CASCADE, null=True, blank=True, related_name="alerts"
    )
    warehouse = models.ForeignKey(
        "warehouses.Warehouse",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="alerts",
    )
    message = models.CharField(max_length=500)
    is_resolved = models.BooleanField(default=False)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Alerta de inventario"
        verbose_name_plural = "Alertas de inventario"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["company", "is_resolved", "alert_type"])]
