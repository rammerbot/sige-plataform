"""
Cuentas por pagar – Spec §16 / Fase 6.
Obligaciones con proveedores derivadas de facturas de compra.
"""
import uuid
from decimal import Decimal
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class AccountPayable(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    class Status(models.TextChoices):
        OPEN = "open", "Abierta"
        PARTIAL = "partial", "Parcial"
        PAID = "paid", "Pagada"
        OVERDUE = "overdue", "Vencida"
        CANCELLED = "cancelled", "Anulada"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=40)
    supplier = models.ForeignKey("suppliers.Supplier", on_delete=models.PROTECT, related_name="payables")
    supplier_invoice = models.ForeignKey(
        "purchasing.SupplierInvoice", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="payables",
    )
    branch = models.ForeignKey(
        "branches.Branch", on_delete=models.SET_NULL, null=True, blank=True, related_name="payables"
    )
    issue_date = models.DateField()
    due_date = models.DateField()
    currency = models.CharField(max_length=3, default="USD")
    original_amount = models.DecimalField(max_digits=18, decimal_places=4)
    amount_paid = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    balance = models.DecimalField(max_digits=18, decimal_places=4)
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=8, null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = [("company", "number")]
        ordering = ["due_date"]
        verbose_name = "Cuenta por pagar"
        indexes = [models.Index(fields=["company", "status", "due_date"])]


class PayablePayment(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payable = models.ForeignKey(AccountPayable, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    currency = models.CharField(max_length=3, default="USD")
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=8, null=True, blank=True)
    amount_applied = models.DecimalField(max_digits=18, decimal_places=4)
    payment_date = models.DateField()
    financial_account = models.ForeignKey(
        "treasury.FinancialAccount", on_delete=models.SET_NULL, null=True, blank=True
    )
    reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-payment_date"]
        verbose_name = "Pago CxP"
