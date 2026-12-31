"""
Módulo de compras – Spec §10.
Órdenes, recepciones, facturas de proveedor y costos adicionales.
"""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class PurchaseOrder(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Orden de compra (spec 10.1)."""

    STATUS_DRAFT = "draft"
    STATUS_PENDING_APPROVAL = "pending_approval"
    STATUS_APPROVED = "approved"
    STATUS_SENT = "sent"
    STATUS_PARTIAL = "partially_received"
    STATUS_RECEIVED = "received"
    STATUS_CLOSED = "closed"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Borrador"),
        (STATUS_PENDING_APPROVAL, "Pendiente de aprobación"),
        (STATUS_APPROVED, "Aprobada"),
        (STATUS_SENT, "Enviada al proveedor"),
        (STATUS_PARTIAL, "Parcialmente recibida"),
        (STATUS_RECEIVED, "Recibida"),
        (STATUS_CLOSED, "Cerrada"),
        (STATUS_CANCELLED, "Cancelada"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=40, verbose_name="Número")
    status = models.CharField(
        max_length=30, choices=STATUS_CHOICES, default=STATUS_DRAFT, verbose_name="Estado"
    )
    branch = models.ForeignKey(
        "branches.Branch", on_delete=models.PROTECT, related_name="purchase_orders"
    )
    warehouse = models.ForeignKey(
        "warehouses.Warehouse",
        on_delete=models.PROTECT,
        related_name="purchase_orders",
        verbose_name="Almacén destino",
    )
    supplier = models.ForeignKey(
        "suppliers.Supplier", on_delete=models.PROTECT, related_name="purchase_orders"
    )
    order_date = models.DateField(verbose_name="Fecha")
    expected_date = models.DateField(null=True, blank=True, verbose_name="Entrega esperada")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_orders_requested",
        verbose_name="Solicitante",
    )
    currency = models.CharField(max_length=3, default="USD")
    exchange_rate = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("1"),
        validators=[MinValueValidator(Decimal("0.000001"))],
        verbose_name="Tasa de cambio",
    )
    payment_terms = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)

    subtotal = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    discount_total = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    tax_total = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    total = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))

    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_orders_approved",
    )

    class Meta:
        verbose_name = "Orden de compra"
        verbose_name_plural = "Órdenes de compra"
        unique_together = [("company", "number")]
        ordering = ["-order_date", "-created_at"]
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "supplier"]),
        ]

    def __str__(self):
        return f"OC-{self.number}"

    def recalculate_totals(self):
        lines = self.lines.all()
        sub = sum((ln.line_subtotal for ln in lines), Decimal("0"))
        disc = sum((ln.discount_amount for ln in lines), Decimal("0"))
        tax = sum((ln.tax_amount for ln in lines), Decimal("0"))
        self.subtotal = sub
        self.discount_total = disc
        self.tax_total = tax
        self.total = sub - disc + tax
        self.save(update_fields=["subtotal", "discount_total", "tax_total", "total", "updated_at"])


class PurchaseOrderLine(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE, related_name="lines"
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="+"
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    description = models.CharField(max_length=255, blank=True)
    quantity = models.DecimalField(
        max_digits=18, decimal_places=6,
        validators=[MinValueValidator(Decimal("0.000001"))],
    )
    quantity_received = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    unit_cost = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    discount_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    tax_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )

    class Meta:
        verbose_name = "Línea de orden de compra"
        verbose_name_plural = "Líneas de orden de compra"

    @property
    def quantity_pending(self):
        return self.quantity - self.quantity_received

    @property
    def line_subtotal(self):
        return self.quantity * self.unit_cost

    @property
    def discount_amount(self):
        return (self.line_subtotal * self.discount_percent / Decimal("100")).quantize(
            Decimal("0.000001")
        )

    @property
    def taxable_base(self):
        return self.line_subtotal - self.discount_amount

    @property
    def tax_amount(self):
        return (self.taxable_base * self.tax_rate / Decimal("100")).quantize(Decimal("0.000001"))

    @property
    def line_total(self):
        return self.taxable_base + self.tax_amount


class GoodsReceipt(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Recepción de mercancía (spec 10.2) – total o parcial."""

    STATUS_DRAFT = "draft"
    STATUS_CONFIRMED = "confirmed"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Borrador"),
        (STATUS_CONFIRMED, "Confirmada"),
        (STATUS_CANCELLED, "Anulada"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=40)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.PROTECT,
        related_name="receipts",
        verbose_name="Orden de compra",
    )
    warehouse = models.ForeignKey(
        "warehouses.Warehouse", on_delete=models.PROTECT, related_name="goods_receipts"
    )
    receipt_date = models.DateField(verbose_name="Fecha de recepción")
    notes = models.TextField(blank=True)
    stock_document = models.ForeignKey(
        "inventory.StockDocument",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        verbose_name = "Recepción de mercancía"
        verbose_name_plural = "Recepciones de mercancía"
        unique_together = [("company", "number")]
        ordering = ["-receipt_date", "-created_at"]

    def __str__(self):
        return f"GR-{self.number}"


class GoodsReceiptLine(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    receipt = models.ForeignKey(GoodsReceipt, on_delete=models.CASCADE, related_name="lines")
    purchase_order_line = models.ForeignKey(
        PurchaseOrderLine,
        on_delete=models.PROTECT,
        related_name="receipt_lines",
        null=True,
        blank=True,
    )
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="+")
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    quantity_ordered = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    quantity_received = models.DecimalField(
        max_digits=18, decimal_places=6,
        validators=[MinValueValidator(Decimal("0.000001"))],
    )
    quantity_rejected = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    unit_cost = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    lot_number = models.CharField(max_length=60, blank=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "Línea de recepción"
        verbose_name_plural = "Líneas de recepción"


class SupplierInvoice(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Factura de proveedor (spec 10.3)."""

    STATUS_DRAFT = "draft"
    STATUS_POSTED = "posted"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Borrador"),
        (STATUS_POSTED, "Registrada"),
        (STATUS_CANCELLED, "Anulada"),
    ]

    PAYMENT_CASH = "cash"
    PAYMENT_CREDIT = "credit"
    PAYMENT_PARTIAL = "partial"
    PAYMENT_PENDING = "pending"
    PAYMENT_CHOICES = [
        (PAYMENT_CASH, "Contado"),
        (PAYMENT_CREDIT, "Crédito"),
        (PAYMENT_PARTIAL, "Parcialmente pagada"),
        (PAYMENT_PENDING, "Pendiente de pago"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=60, verbose_name="Número de documento")
    control_number = models.CharField(
        max_length=60, blank=True, verbose_name="Número de control"
    )
    supplier = models.ForeignKey(
        "suppliers.Supplier", on_delete=models.PROTECT, related_name="invoices"
    )
    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoices",
    )
    goods_receipt = models.ForeignKey(
        GoodsReceipt,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoices",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    payment_status = models.CharField(
        max_length=20, choices=PAYMENT_CHOICES, default=PAYMENT_PENDING
    )
    issue_date = models.DateField(verbose_name="Fecha de emisión")
    due_date = models.DateField(null=True, blank=True, verbose_name="Fecha de vencimiento")
    currency = models.CharField(max_length=3, default="USD")
    exchange_rate = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("1"),
        validators=[MinValueValidator(Decimal("0.000001"))],
    )
    subtotal = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    tax_total = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    discount_total = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    total = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    amount_paid = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    payment_reference = models.CharField(max_length=100, blank=True)
    attachment = models.FileField(
        upload_to="purchasing/invoices/", null=True, blank=True, verbose_name="Adjunto"
    )
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "Factura de proveedor"
        verbose_name_plural = "Facturas de proveedor"
        unique_together = [("company", "supplier", "number")]
        ordering = ["-issue_date"]
        indexes = [models.Index(fields=["company", "payment_status"])]

    def __str__(self):
        return f"FAC-{self.number}"

    @property
    def balance_due(self):
        return self.total - self.amount_paid



class SupplierInvoiceLine(TimeStampedModel, CompanyScopedModel):
    """Línea de factura de proveedor (detalle fiscal / costos)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(
        SupplierInvoice, on_delete=models.CASCADE, related_name="lines"
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="+"
    )
    description = models.CharField(max_length=255, blank=True)
    quantity = models.DecimalField(
        max_digits=18, decimal_places=6,
        validators=[MinValueValidator(Decimal("0.000001"))],
    )
    unit_cost = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    tax_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("16"),
        verbose_name="Alícuota IVA (%)",
    )
    line_subtotal = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    tax_amount = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    line_total = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))

    class Meta:
        verbose_name = "Línea de factura de proveedor"
        verbose_name_plural = "Líneas de factura de proveedor"

    def recalculate(self):
        qty = Decimal(str(self.quantity or 0))
        cost = Decimal(str(self.unit_cost or 0))
        rate = Decimal(str(self.tax_rate or 0))
        sub = (qty * cost).quantize(Decimal("0.000001"))
        tax = (sub * rate / Decimal("100")).quantize(Decimal("0.000001"))
        self.line_subtotal = sub
        self.tax_amount = tax
        self.line_total = sub + tax
        return self


class PurchaseCostAllocation(TimeStampedModel, CompanyScopedModel):
    """Costos adicionales de adquisición (spec 10.5) distribuibles al costo del producto."""

    TYPE_FREIGHT = "freight"
    TYPE_INSURANCE = "insurance"
    TYPE_CUSTOMS = "customs"
    TYPE_HANDLING = "handling"
    TYPE_TRANSPORT = "transport"
    TYPE_OTHER = "other"
    TYPE_CHOICES = [
        (TYPE_TRANSPORT, "Transporte"),
        (TYPE_FREIGHT, "Flete"),
        (TYPE_INSURANCE, "Seguro"),
        (TYPE_CUSTOMS, "Aduanas"),
        (TYPE_HANDLING, "Manipulación"),
        (TYPE_OTHER, "Otro"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE, related_name="extra_costs"
    )
    goods_receipt = models.ForeignKey(
        GoodsReceipt,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="extra_costs",
    )
    cost_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=TYPE_OTHER)
    description = models.CharField(max_length=255, blank=True)
    amount = models.DecimalField(
        max_digits=18, decimal_places=6, validators=[MinValueValidator(Decimal("0"))]
    )
    currency = models.CharField(max_length=3, default="USD")
    allocated = models.BooleanField(default=False, verbose_name="Distribuido al costo")

    class Meta:
        verbose_name = "Costo adicional de compra"
        verbose_name_plural = "Costos adicionales de compra"
