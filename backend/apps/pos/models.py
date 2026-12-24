"""POS – Spec §11 / Fase 5: terminal, sesión y tickets de mostrador."""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class POSTerminal(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=120)
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="pos_terminals")
    warehouse = models.ForeignKey("warehouses.Warehouse", on_delete=models.PROTECT, related_name="pos_terminals")
    cash_register = models.ForeignKey(
        "cash_registers.CashRegister", on_delete=models.SET_NULL, null=True, blank=True, related_name="pos_terminals"
    )
    is_open = models.BooleanField(default=False)

    class Meta:
        unique_together = [("company", "code")]
        verbose_name = "Terminal POS"


class POSSession(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    class Status(models.TextChoices):
        OPEN = "open", "Abierta"
        CLOSED = "closed", "Cerrada"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    terminal = models.ForeignKey(POSTerminal, on_delete=models.PROTECT, related_name="sessions")
    cashier = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pos_sessions")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    opened_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    opening_float = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    closing_amount = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    expected_amount = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    difference = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "Sesión POS"
        ordering = ["-opened_at"]


class POSTicket(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Ticket POS vinculado a una Sale del módulo de ventas."""

    class Status(models.TextChoices):
        OPEN = "open", "Abierto"
        PAID = "paid", "Pagado"
        VOID = "void", "Anulado"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(POSSession, on_delete=models.PROTECT, related_name="tickets")
    number = models.CharField(max_length=40)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    sale = models.OneToOneField(
        "sales.Sale", on_delete=models.SET_NULL, null=True, blank=True, related_name="pos_ticket"
    )
    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.SET_NULL, null=True, blank=True, related_name="pos_tickets"
    )
    subtotal = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    tax_total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = [("company", "number")]
        ordering = ["-created_at"]


class POSTicketLine(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticket = models.ForeignKey(POSTicket, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="+")
    quantity = models.DecimalField(max_digits=18, decimal_places=6, validators=[MinValueValidator(Decimal("0.000001"))])
    unit_price = models.DecimalField(max_digits=18, decimal_places=4)
    unit_cost = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    line_total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))

    class Meta:
        verbose_name = "Línea ticket POS"
