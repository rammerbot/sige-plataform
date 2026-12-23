"""
Cuentas por cobrar – Spec §15 / CA-08.
Deudas de clientes generadas por ventas a crédito.
"""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class AccountReceivable(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    class Status(models.TextChoices):
        OPEN = "open", "Abierta"
        PARTIAL = "partial", "Parcial"
        PAID = "paid", "Pagada"
        OVERDUE = "overdue", "Vencida"
        WRITTEN_OFF = "written_off", "Castigada"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=40)
    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT, related_name="receivables")
    sale = models.ForeignKey(
        "sales.Sale", on_delete=models.SET_NULL, null=True, blank=True, related_name="receivables"
    )
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="receivables")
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
        verbose_name = "Cuenta por cobrar"
        indexes = [models.Index(fields=["company", "status", "due_date"])]

    def __str__(self):
        return f"{self.number} ({self.balance} {self.currency})"


class ReceivablePayment(TimeStampedModel, CompanyScopedModel):
    """Abono a CxC. Spec 15 – pagos parciales/totales multimoneda."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    receivable = models.ForeignKey(AccountReceivable, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    currency = models.CharField(max_length=3, default="USD")
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=8, null=True, blank=True)
    amount_applied = models.DecimalField(max_digits=18, decimal_places=4, help_text="Monto aplicado en moneda de la deuda")
    payment_date = models.DateField()
    payment_method = models.ForeignKey(
        "sales.PaymentMethod", on_delete=models.SET_NULL, null=True, blank=True
    )
    financial_account = models.ForeignKey(
        "treasury.FinancialAccount", on_delete=models.SET_NULL, null=True, blank=True
    )
    reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-payment_date"]
        verbose_name = "Abono CxC"
