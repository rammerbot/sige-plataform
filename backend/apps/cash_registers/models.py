"""
Control de cajas – Spec §12.1–12.2 / Fase 6.
Apertura, movimientos de jornada y cierre con diferencias.
"""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class CashRegister(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Caja física/lógica por sucursal. Spec 12.1."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=120)
    branch = models.ForeignKey(
        "branches.Branch", on_delete=models.PROTECT, related_name="cash_registers"
    )
    currency = models.CharField(max_length=3, default="VES")
    assigned_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="assigned_cash_registers",
    )

    class Meta:
        unique_together = [("company", "code")]
        verbose_name = "Caja"
        verbose_name_plural = "Cajas"

    def __str__(self):
        return f"{self.code} – {self.name}"


class CashSession(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Sesión de apertura/cierre de caja. Spec 12.2."""

    class Status(models.TextChoices):
        OPEN = "open", "Abierta"
        CLOSED = "closed", "Cerrada"
        APPROVED = "approved", "Aprobada"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cash_register = models.ForeignKey(
        CashRegister, on_delete=models.PROTECT, related_name="sessions"
    )
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="+")
    opened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="cash_sessions_opened"
    )
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="cash_sessions_closed",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="cash_sessions_approved",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    currency = models.CharField(max_length=3, default="VES")
    opening_amount = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    expected_cash = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    counted_cash = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    difference = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    difference_reason = models.TextField(blank=True)
    opened_at = models.DateTimeField()
    closed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-opened_at"]
        verbose_name = "Sesión de caja"

    def __str__(self):
        return f"{self.cash_register.code} {self.status} {self.opened_at}"


class CashMovement(TimeStampedModel, CompanyScopedModel):
    """Movimiento dentro de una sesión (ingreso, retiro, gasto, etc.)."""

    class MovementType(models.TextChoices):
        SALE_CASH = "sale_cash", "Venta efectivo"
        SALE_OTHER = "sale_other", "Cobro no efectivo"
        IN = "in", "Entrada"
        OUT = "out", "Salida"
        WITHDRAWAL = "withdrawal", "Retiro"
        EXPENSE = "expense", "Gasto"
        REFUND = "refund", "Reembolso"
        ADJUSTMENT = "adjustment", "Ajuste"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(CashSession, on_delete=models.CASCADE, related_name="movements")
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    amount = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0"))])
    currency = models.CharField(max_length=3, default="VES")
    reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    affects_cash = models.BooleanField(default=True, help_text="Si suma/resta del efectivo esperado")

    class Meta:
        ordering = ["created_at"]
        verbose_name = "Movimiento de caja"
