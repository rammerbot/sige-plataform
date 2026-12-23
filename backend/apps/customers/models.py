"""
Módulo de Clientes y CRM – Spec §6.
Cliente único por empresa; compartido entre sucursales (6.2).
"""
import uuid
from decimal import Decimal
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class Customer(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Cliente comercial de la empresa."""

    class PersonType(models.TextChoices):
        NATURAL = "natural", "Persona natural"
        LEGAL = "legal", "Persona jurídica"
        FINAL = "final", "Consumidor final"

    class Classification(models.TextChoices):
        RETAIL = "retail", "Minorista"
        WHOLESALE = "wholesale", "Mayorista"
        FREQUENT = "frequent", "Frecuente"
        VIP = "vip", "VIP"
        OCCASIONAL = "occasional", "Ocasional"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30, verbose_name="Código")
    person_type = models.CharField(
        max_length=20, choices=PersonType.choices, default=PersonType.NATURAL
    )
    tax_id = models.CharField(max_length=30, blank=True, verbose_name="Cédula / RIF")
    full_name = models.CharField(max_length=255, blank=True, verbose_name="Nombre completo")
    legal_name = models.CharField(max_length=255, blank=True, verbose_name="Razón social")
    trade_name = models.CharField(max_length=255, blank=True, verbose_name="Nombre comercial")

    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True, verbose_name="Estado")
    municipality = models.CharField(max_length=100, blank=True, verbose_name="Municipio")

    classification = models.CharField(
        max_length=20, choices=Classification.choices, default=Classification.RETAIL
    )
    payment_terms = models.CharField(max_length=100, blank=True, verbose_name="Condiciones comerciales")
    credit_limit = models.DecimalField(
        max_digits=18, decimal_places=4, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Límite de crédito",
    )
    credit_days = models.PositiveIntegerField(default=0, verbose_name="Días de crédito")
    credit_blocked = models.BooleanField(default=False, verbose_name="Crédito bloqueado")
    currency = models.CharField(max_length=3, default="USD")

    notes = models.TextField(blank=True, verbose_name="Observaciones")
    registered_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de registro")

    class Meta:
        verbose_name = "Cliente"
        verbose_name_plural = "Clientes"
        ordering = ["legal_name", "full_name"]
        unique_together = [("company", "code")]
        indexes = [
            models.Index(fields=["company", "is_active"]),
            models.Index(fields=["company", "tax_id"]),
        ]

    def __str__(self):
        return self.display_name

    @property
    def display_name(self):
        return self.trade_name or self.legal_name or self.full_name or self.code


class CustomerContact(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(
        Customer, on_delete=models.CASCADE, related_name="contacts"
    )
    name = models.CharField(max_length=150)
    role = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    is_primary = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Contacto de cliente"
        verbose_name_plural = "Contactos de cliente"


class CustomerTag(TimeStampedModel, CompanyScopedModel):
    """Etiqueta CRM (segmentación)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=80)
    color = models.CharField(max_length=20, blank=True, default="#2563eb")

    class Meta:
        unique_together = [("company", "name")]
        verbose_name = "Etiqueta CRM"


class CustomerTagAssignment(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="tag_links")
    tag = models.ForeignKey(CustomerTag, on_delete=models.CASCADE, related_name="customer_links")

    class Meta:
        unique_together = [("customer", "tag")]


class CustomerInteraction(TimeStampedModel, CompanyScopedModel):
    """Historial CRM: llamadas, visitas, incidencias, recordatorios."""

    class InteractionType(models.TextChoices):
        CALL = "call", "Llamada"
        EMAIL = "email", "Correo"
        VISIT = "visit", "Visita"
        NOTE = "note", "Nota"
        INCIDENT = "incident", "Incidencia"
        REMINDER = "reminder", "Recordatorio"
        CAMPAIGN = "campaign", "Campaña"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(
        Customer, on_delete=models.CASCADE, related_name="interactions"
    )
    interaction_type = models.CharField(max_length=20, choices=InteractionType.choices)
    subject = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    completed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Interacción CRM"
