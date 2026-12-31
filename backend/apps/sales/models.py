"""
Módulo de Ventas y Pedidos – Spec §11 / Fase 5.
Canales, métodos de pago, pedidos, ventas, pagos, devoluciones y comisiones básicas.
La facturación fiscal formal corresponde a Fase 7.
"""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class PaymentMethod(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Métodos de pago (efectivo, transferencia, tarjeta, crédito...). Spec §11.5 / §14.

    Se asocian opcionalmente a una cuenta financiera de destino (caja, banco, billetera).
    """

    class MethodType(models.TextChoices):
        CASH = "cash", "Efectivo"
        TRANSFER = "transfer", "Transferencia"
        CARD = "card", "Tarjeta"
        MOBILE = "mobile", "Pago móvil"
        ZELLE = "zelle", "Zelle"
        CREDIT = "credit", "Crédito cliente"
        OTHER = "other", "Otro"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30, verbose_name="Código")
    name = models.CharField(max_length=120, verbose_name="Nombre")
    method_type = models.CharField(
        max_length=20, choices=MethodType.choices, default=MethodType.CASH, verbose_name="Tipo"
    )
    currency = models.CharField(max_length=3, default="USD", verbose_name="Moneda")
    requires_reference = models.BooleanField(
        default=False,
        verbose_name="Requiere referencia",
        help_text="Exige número de referencia / comprobante al registrar el pago.",
    )
    financial_account = models.ForeignKey(
        "treasury.FinancialAccount",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payment_methods",
        verbose_name="Cuenta financiera destino",
        help_text="Cuenta donde se deposita el cobro (caja, banco, billetera).",
    )
    description = models.CharField(max_length=255, blank=True, verbose_name="Descripción")
    sort_order = models.PositiveSmallIntegerField(default=0, verbose_name="Orden")
    is_default = models.BooleanField(
        default=False,
        verbose_name="Predeterminado",
        help_text="Se preselecciona en POS/ventas cuando la moneda coincide.",
    )

    class Meta:
        unique_together = [("company", "code")]
        ordering = ["sort_order", "name"]
        verbose_name = "Método de pago"
        verbose_name_plural = "Métodos de pago"
        indexes = [
            models.Index(fields=["company", "is_active", "currency"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.currency})"


class SalesOrder(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Pedido de venta / cotización. Spec §11.2."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Borrador"
        QUOTED = "quoted", "Cotizado"
        CONFIRMED = "confirmed", "Confirmado"
        PARTIAL = "partial", "Parcialmente despachado"
        FULFILLED = "fulfilled", "Despachado"
        CANCELLED = "cancelled", "Anulado"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=40)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    branch = models.ForeignKey(
        "branches.Branch", on_delete=models.PROTECT, related_name="sales_orders"
    )
    warehouse = models.ForeignKey(
        "warehouses.Warehouse", on_delete=models.PROTECT, related_name="sales_orders",
        null=True, blank=True,
    )
    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.PROTECT, related_name="sales_orders"
    )
    channel = models.ForeignKey(
        "catalog.SalesChannel", on_delete=models.SET_NULL, null=True, blank=True, related_name="sales_orders"
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="sales_orders_sold",
    )
    currency = models.CharField(max_length=3, default="USD")
    notes = models.TextField(blank=True)
    subtotal = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    discount_total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    tax_total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("company", "number")]
        ordering = ["-created_at"]
        verbose_name = "Pedido de venta"

    def __str__(self):
        return self.number


class SalesOrderLine(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(SalesOrder, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.SET_NULL, null=True, blank=True
    )
    description = models.CharField(max_length=255, blank=True)
    quantity = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    unit_price = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0"))])
    discount_percent = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal("0"))
    tax_rate = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal("0"))
    line_subtotal = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    line_total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    quantity_fulfilled = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))

    class Meta:
        verbose_name = "Línea de pedido"


class Sale(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """
    Venta confirmada (documento comercial). Spec §11.1.
    No se elimina: se anula (11.7).
    """

    class Status(models.TextChoices):
        DRAFT = "draft", "Borrador"
        CONFIRMED = "confirmed", "Confirmada"
        PARTIALLY_RETURNED = "partial_return", "Devolución parcial"
        RETURNED = "returned", "Devuelta"
        VOIDED = "voided", "Anulada"

    class PaymentStatus(models.TextChoices):
        PENDING = "pending", "Pendiente"
        PARTIAL = "partial", "Parcial"
        PAID = "paid", "Pagada"
        CREDIT = "credit", "A crédito"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=40)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    payment_status = models.CharField(
        max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.PENDING
    )
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="sales")
    warehouse = models.ForeignKey(
        "warehouses.Warehouse", on_delete=models.PROTECT, related_name="sales"
    )
    customer = models.ForeignKey(
        "customers.Customer",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="sales",
        help_text="Opcional en ventas a consumidor final; obligatorio a crédito o factura personalizada.",
    )
    channel = models.ForeignKey(
        "catalog.SalesChannel", on_delete=models.SET_NULL, null=True, blank=True, related_name="sales"
    )
    order = models.ForeignKey(
        SalesOrder, on_delete=models.SET_NULL, null=True, blank=True, related_name="sales"
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="sales_as_seller",
    )
    currency = models.CharField(max_length=3, default="USD")
    exchange_rate = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        help_text="Tasa USD→VES aplicada (CA-10).",
    )
    cash_session = models.ForeignKey(
        "cash_registers.CashSession",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sales",
    )
    notes = models.TextField(blank=True)
    void_reason = models.TextField(blank=True)

    subtotal = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    discount_total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    tax_total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    amount_paid = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    amount_due = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))

    confirmed_at = models.DateTimeField(null=True, blank=True)
    voided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("company", "number")]
        ordering = ["-created_at"]
        verbose_name = "Venta"
        verbose_name_plural = "Ventas"
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "payment_status"]),
        ]

    def __str__(self):
        return self.number


class SaleLine(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.SET_NULL, null=True, blank=True
    )
    description = models.CharField(max_length=255, blank=True)
    quantity = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    unit_price = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0"))])
    unit_cost = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    discount_percent = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal("0"))
    tax_rate = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal("0"))
    line_subtotal = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    line_total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    quantity_returned = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))

    class Meta:
        verbose_name = "Línea de venta"


class SalePayment(TimeStampedModel, CompanyScopedModel):
    """Pago (posible mixto). Spec §11.5."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="payments")
    payment_method = models.ForeignKey(PaymentMethod, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    currency = models.CharField(max_length=3, default="USD")
    reference = models.CharField(max_length=100, blank=True)
    change_amount = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"), verbose_name="Vuelto")

    class Meta:
        verbose_name = "Pago de venta"


class SalesReturn(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Devolución total o parcial ligada a venta original. Spec §11.6."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Borrador"
        CONFIRMED = "confirmed", "Confirmada"
        VOIDED = "voided", "Anulada"

    class Resolution(models.TextChoices):
        REFUND = "refund", "Reembolso"
        CREDIT_NOTE = "credit_note", "Nota de crédito"
        EXCHANGE = "exchange", "Cambio"
        BALANCE = "balance", "Saldo a favor"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=40)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    sale = models.ForeignKey(Sale, on_delete=models.PROTECT, related_name="returns")
    warehouse = models.ForeignKey(
        "warehouses.Warehouse", on_delete=models.PROTECT, related_name="sales_returns"
    )
    resolution = models.CharField(
        max_length=20, choices=Resolution.choices, default=Resolution.CREDIT_NOTE
    )
    reason = models.TextField(blank=True)
    restock = models.BooleanField(default=True, verbose_name="Reingresar a inventario")
    total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("company", "number")]
        ordering = ["-created_at"]
        verbose_name = "Devolución de venta"

    def __str__(self):
        return self.number


class SalesReturnLine(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sales_return = models.ForeignKey(SalesReturn, on_delete=models.CASCADE, related_name="lines")
    sale_line = models.ForeignKey(SaleLine, on_delete=models.PROTECT, related_name="return_lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.SET_NULL, null=True, blank=True
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    unit_price = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    line_total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    condition = models.CharField(max_length=40, blank=True, default="good", verbose_name="Condición")

    class Meta:
        verbose_name = "Línea de devolución"


class CommissionRule(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Regla simple de comisión por vendedor o canal. Spec Fase 5 – comisiones."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120)
    percent = models.DecimalField(
        max_digits=7, decimal_places=4, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True,
        related_name="commission_rules",
    )
    channel = models.ForeignKey(
        "catalog.SalesChannel", on_delete=models.CASCADE, null=True, blank=True, related_name="commission_rules"
    )

    class Meta:
        verbose_name = "Regla de comisión"


class CommissionEntry(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="commissions")
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="commission_entries"
    )
    rule = models.ForeignKey(
        CommissionRule, on_delete=models.SET_NULL, null=True, blank=True
    )
    base_amount = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    percent = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal("0"))
    amount = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))

    class Meta:
        verbose_name = "Comisión generada"
