"""
Planes y suscripciones del SaaS SIGE.
Los límites no están hardcodeados: se administran vía PlanFeature.
"""
import uuid
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel


class Plan(TimeStampedModel, SoftDeleteModel):
    """Plan comercial del SaaS (Básico, Profesional, Empresarial, etc.)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=50, unique=True, verbose_name="Código")
    name = models.CharField(max_length=100, verbose_name="Nombre")
    description = models.TextField(blank=True, verbose_name="Descripción")

    # Precios de referencia (pueden variar por promoción)
    price_monthly = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        validators=[MinValueValidator(0)],
        verbose_name="Precio mensual",
    )
    price_yearly = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        validators=[MinValueValidator(0)],
        verbose_name="Precio anual",
    )
    currency = models.CharField(max_length=3, default="USD", verbose_name="Moneda del plan")

    is_public = models.BooleanField(default=True, verbose_name="Visible públicamente")
    sort_order = models.PositiveIntegerField(default=0, verbose_name="Orden")

    class Meta:
        verbose_name = "Plan"
        verbose_name_plural = "Planes"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class PlanFeature(TimeStampedModel):
    """
    Características y límites configurables de un plan.
    Ejemplos de keys: max_companies, max_branches, max_users, max_warehouses,
    feature_pos, feature_api, feature_production, etc.
    """

    plan = models.ForeignKey(
        Plan, on_delete=models.CASCADE, related_name="features", verbose_name="Plan"
    )
    key = models.CharField(max_length=80, verbose_name="Clave")
    value = models.CharField(
        max_length=255,
        verbose_name="Valor",
        help_text="Número, booleano (true/false) o texto según la característica.",
    )
    description = models.CharField(max_length=255, blank=True, verbose_name="Descripción")

    class Meta:
        verbose_name = "Característica de plan"
        verbose_name_plural = "Características de plan"
        unique_together = [("plan", "key")]
        ordering = ["key"]

    def __str__(self):
        return f"{self.plan.code}.{self.key}={self.value}"

    def as_bool(self):
        return str(self.value).lower() in ("1", "true", "yes", "si", "sí")

    def as_int(self):
        try:
            return int(self.value)
        except (TypeError, ValueError):
            return 0


class Subscription(TimeStampedModel, SoftDeleteModel):
    """Suscripción de un tenant a un plan."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.PROTECT,
        related_name="subscriptions",
        verbose_name="Tenant",
    )
    plan = models.ForeignKey(
        Plan, on_delete=models.PROTECT, related_name="subscriptions", verbose_name="Plan"
    )

    STATUS_TRIAL = "trial"
    STATUS_ACTIVE = "active"
    STATUS_PAST_DUE = "past_due"
    STATUS_SUSPENDED = "suspended"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_TRIAL, "Prueba"),
        (STATUS_ACTIVE, "Activa"),
        (STATUS_PAST_DUE, "Pago pendiente"),
        (STATUS_SUSPENDED, "Suspendida"),
        (STATUS_CANCELLED, "Cancelada"),
    ]
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_TRIAL, verbose_name="Estado"
    )

    BILLING_MONTHLY = "monthly"
    BILLING_QUARTERLY = "quarterly"
    BILLING_SEMIANNUAL = "semiannual"
    BILLING_YEARLY = "yearly"
    BILLING_CHOICES = [
        (BILLING_MONTHLY, "Mensual"),
        (BILLING_QUARTERLY, "Trimestral"),
        (BILLING_SEMIANNUAL, "Semestral"),
        (BILLING_YEARLY, "Anual"),
    ]
    billing_cycle = models.CharField(
        max_length=20, choices=BILLING_CHOICES, default=BILLING_MONTHLY, verbose_name="Ciclo de facturación"
    )

    starts_at = models.DateTimeField(verbose_name="Inicio")
    ends_at = models.DateTimeField(null=True, blank=True, verbose_name="Fin")
    trial_ends_at = models.DateTimeField(null=True, blank=True, verbose_name="Fin de prueba")
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name="Cancelada en")

    class Meta:
        verbose_name = "Suscripción"
        verbose_name_plural = "Suscripciones"
        ordering = ["-starts_at"]

    def __str__(self):
        return f"{self.tenant} → {self.plan} ({self.status})"

    @property
    def is_operational(self):
        return self.is_active and self.status in (self.STATUS_TRIAL, self.STATUS_ACTIVE)
