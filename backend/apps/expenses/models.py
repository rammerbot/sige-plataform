"""
Gastos operativos – Spec §17 / Fase 1 (recurrentes + aprobaciones por monto).
"""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class ExpenseCategory(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=120)
    parent = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="children"
    )

    class Meta:
        unique_together = [("company", "code")]
        verbose_name = "Categoría de gasto"

    def __str__(self):
        return self.name


class ExpenseApprovalPolicy(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """
    Umbrales de aprobación por monto (Spec §17.4).
    Si amount >= min_amount → requiere el permiso/rol indicado.
    Se evalúa la política con mayor min_amount que el gasto cumpla.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120)
    min_amount = models.DecimalField(
        max_digits=18,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0"))],
        help_text="Monto mínimo (moneda funcional o del gasto) a partir del cual aplica",
    )
    currency = models.CharField(max_length=3, default="USD", help_text="Moneda del umbral")
    # Código de permiso requerido para aprobar (ej. expenses.approve, expenses.approve_high)
    required_permission = models.CharField(
        max_length=80,
        default="expenses.approve",
        help_text="Permiso requerido para aprobar gastos que caen en este umbral",
    )
    priority = models.PositiveIntegerField(
        default=100,
        help_text="Menor número = se evalúa primero entre empates",
    )
    is_enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ["-min_amount", "priority"]
        verbose_name = "Política de aprobación de gastos"
        indexes = [models.Index(fields=["company", "is_enabled", "min_amount"])]

    def __str__(self):
        return f"{self.name} (≥ {self.min_amount} {self.currency})"


class Expense(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Borrador"
        PENDING_APPROVAL = "pending_approval", "Pendiente de aprobación"
        APPROVED = "approved", "Aprobado"
        REJECTED = "rejected", "Rechazado"
        CONFIRMED = "confirmed", "Confirmado"
        VOIDED = "voided", "Anulado"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=40)
    category = models.ForeignKey(ExpenseCategory, on_delete=models.PROTECT, related_name="expenses")
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="expenses")
    expense_date = models.DateField()
    description = models.CharField(max_length=255)
    amount = models.DecimalField(
        max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))]
    )
    currency = models.CharField(max_length=3, default="VES")
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=8, null=True, blank=True)
    amount_functional = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    financial_account = models.ForeignKey(
        "treasury.FinancialAccount", on_delete=models.SET_NULL, null=True, blank=True
    )
    cash_session = models.ForeignKey(
        "cash_registers.CashSession", on_delete=models.SET_NULL, null=True, blank=True
    )
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses_paid",
    )
    notes = models.TextField(blank=True)

    # Aprobación
    requires_approval = models.BooleanField(default=False)
    approval_policy = models.ForeignKey(
        ExpenseApprovalPolicy,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses",
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses_submitted",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses_approved",
    )
    rejection_reason = models.TextField(blank=True)

    # Origen recurrente
    recurring_source = models.ForeignKey(
        "expenses.RecurringExpense",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="generated_expenses",
    )

    class Meta:
        unique_together = [("company", "number")]
        ordering = ["-expense_date", "-created_at"]
        verbose_name = "Gasto"
        indexes = [models.Index(fields=["company", "status", "expense_date"])]

    def __str__(self):
        return f"{self.number} ({self.amount} {self.currency})"


class ExpenseApprovalLog(TimeStampedModel, CompanyScopedModel):
    """Historial de decisiones de aprobación."""

    class Action(models.TextChoices):
        SUBMIT = "submit", "Enviado a aprobación"
        APPROVE = "approve", "Aprobado"
        REJECT = "reject", "Rechazado"
        CONFIRM = "confirm", "Confirmado"
        VOID = "void", "Anulado"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    expense = models.ForeignKey(Expense, on_delete=models.CASCADE, related_name="approval_logs")
    action = models.CharField(max_length=20, choices=Action.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    notes = models.TextField(blank=True)
    amount_snapshot = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Log de aprobación de gasto"


class RecurringExpense(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """
    Plantilla de gasto recurrente (Spec §17.3).
    Celery Beat genera borradores según frequency y next_run.
    """

    class Frequency(models.TextChoices):
        DAILY = "daily", "Diario"
        WEEKLY = "weekly", "Semanal"
        MONTHLY = "monthly", "Mensual"
        QUARTERLY = "quarterly", "Trimestral"
        YEARLY = "yearly", "Anual"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=150)
    category = models.ForeignKey(
        ExpenseCategory, on_delete=models.PROTECT, related_name="recurring_expenses"
    )
    branch = models.ForeignKey(
        "branches.Branch", on_delete=models.PROTECT, related_name="recurring_expenses"
    )
    description = models.CharField(max_length=255)
    amount = models.DecimalField(
        max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))]
    )
    currency = models.CharField(max_length=3, default="VES")
    financial_account = models.ForeignKey(
        "treasury.FinancialAccount", on_delete=models.SET_NULL, null=True, blank=True
    )
    frequency = models.CharField(max_length=20, choices=Frequency.choices, default=Frequency.MONTHLY)
    day_of_month = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Para monthly/quarterly/yearly: día del mes (1-28 recomendado)",
    )
    next_run = models.DateField(help_text="Próxima fecha de generación")
    end_date = models.DateField(null=True, blank=True)
    auto_submit = models.BooleanField(
        default=False,
        help_text="Si True, el gasto generado se envía a aprobación automáticamente",
    )
    is_enabled = models.BooleanField(default=True)
    last_generated_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = [("company", "code")]
        ordering = ["next_run"]
        verbose_name = "Gasto recurrente"
        indexes = [models.Index(fields=["company", "is_enabled", "next_run"])]

    def __str__(self):
        return f"{self.code} – {self.name} ({self.frequency})"
