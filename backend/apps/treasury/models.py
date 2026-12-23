"""
Tesorería – cuentas financieras, movimientos y conciliación básica. Spec §14.
"""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class FinancialAccount(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Cuenta de destino (caja, banco, Zelle, pago móvil…). Spec 14 / 14.1."""

    class AccountType(models.TextChoices):
        CASH = "cash", "Efectivo / Caja"
        BANK = "bank", "Cuenta bancaria"
        WALLET = "wallet", "Billetera digital"
        OTHER = "other", "Otro"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=150)
    account_type = models.CharField(max_length=20, choices=AccountType.choices, default=AccountType.BANK)
    currency = models.CharField(max_length=3, default="VES")
    bank_name = models.CharField(max_length=120, blank=True)
    account_number = models.CharField(max_length=60, blank=True)
    balance = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    branch = models.ForeignKey(
        "branches.Branch", on_delete=models.SET_NULL, null=True, blank=True, related_name="financial_accounts"
    )

    class Meta:
        unique_together = [("company", "code")]
        verbose_name = "Cuenta financiera"

    def __str__(self):
        return f"{self.code} ({self.currency})"


class FinancialMovement(TimeStampedModel, CompanyScopedModel):
    """Ingresos, egresos, transferencias, cobros, pagos. Spec 14.1–14.2."""

    class MovementType(models.TextChoices):
        INCOME = "income", "Ingreso"
        EXPENSE = "expense", "Egreso"
        TRANSFER_OUT = "transfer_out", "Transferencia salida"
        TRANSFER_IN = "transfer_in", "Transferencia entrada"
        DEPOSIT = "deposit", "Depósito"
        WITHDRAWAL = "withdrawal", "Retiro"
        COLLECTION = "collection", "Cobro"
        PAYMENT = "payment", "Pago"
        ADJUSTMENT = "adjustment", "Ajuste"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    account = models.ForeignKey(FinancialAccount, on_delete=models.PROTECT, related_name="movements")
    counterparty_account = models.ForeignKey(
        FinancialAccount, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="counterparty_movements",
    )
    amount = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    currency = models.CharField(max_length=3, default="VES")
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=8, null=True, blank=True)
    amount_functional = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    movement_date = models.DateField()
    reference = models.CharField(max_length=100, blank=True)
    transfer_group = models.UUIDField(null=True, blank=True, help_text="Vincula par transferencia interna")
    notes = models.TextField(blank=True)
    is_reconciled = models.BooleanField(default=False)

    class Meta:
        ordering = ["-movement_date", "-created_at"]
        verbose_name = "Movimiento financiero"
        indexes = [models.Index(fields=["company", "movement_date"])]


class BankReconciliation(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Conciliación bancaria básica. Spec 14.3."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Borrador"
        IN_PROGRESS = "in_progress", "En proceso"
        COMPLETED = "completed", "Completada"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account = models.ForeignKey(FinancialAccount, on_delete=models.PROTECT, related_name="reconciliations")
    period_start = models.DateField()
    period_end = models.DateField()
    statement_balance = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    system_balance = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    difference = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    notes = models.TextField(blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Conciliación bancaria"
