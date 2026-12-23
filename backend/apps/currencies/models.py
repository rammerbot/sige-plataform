"""
Módulo multimoneda y tasas de cambio – Spec §19.
Las tasas no sobrescriben operaciones anteriores (19.3).
"""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class Currency(TimeStampedModel, SoftDeleteModel):
    """Catálogo global de monedas (VES, USD, …). Spec 19.1."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=3, unique=True, verbose_name="Código ISO")
    name = models.CharField(max_length=80)
    symbol = models.CharField(max_length=8, blank=True)
    decimal_places = models.PositiveSmallIntegerField(default=2)

    class Meta:
        verbose_name = "Moneda"
        ordering = ["code"]

    def __str__(self):
        return self.code


class ExchangeRate(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """
    Tasa de cambio con historial. Spec 19.2–19.3.
    Cada operación comercial debe conservar la tasa aplicada al momento.
    """

    class Source(models.TextChoices):
        MANUAL = "manual", "Manual autorizada"
        BCV = "bcv", "Banco Central de Venezuela"
        MARKET = "market", "Mercado"
        SYSTEM = "system", "Sistema"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    base_currency = models.CharField(max_length=3, default="USD", verbose_name="Moneda origen")
    quote_currency = models.CharField(max_length=3, default="VES", verbose_name="Moneda destino")
    rate = models.DecimalField(
        max_digits=18, decimal_places=8,
        validators=[MinValueValidator(Decimal("0.00000001"))],
        verbose_name="Tasa",
    )
    effective_date = models.DateField(verbose_name="Fecha de vigencia")
    fetched_at = models.DateTimeField(null=True, blank=True, verbose_name="Fecha de consulta")
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.MANUAL)
    notes = models.TextField(blank=True, verbose_name="Observación")
    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="exchange_rates_registered",
    )

    class Meta:
        verbose_name = "Tasa de cambio"
        verbose_name_plural = "Tasas de cambio"
        ordering = ["-effective_date", "-created_at"]
        indexes = [
            models.Index(fields=["company", "base_currency", "quote_currency", "-effective_date"]),
        ]

    def __str__(self):
        return f"1 {self.base_currency} = {self.rate} {self.quote_currency} ({self.effective_date})"


class ExchangeRateService:
    """Utilidad para obtener la tasa vigente sin sobrescribir historial."""

    @staticmethod
    def get_rate(company, base: str, quote: str, on_date=None):
        from django.utils import timezone
        on_date = on_date or timezone.localdate()
        if base == quote:
            return Decimal("1")
        qs = ExchangeRate.objects.filter(
            company=company, base_currency=base, quote_currency=quote,
            is_active=True, effective_date__lte=on_date,
        ).order_by("-effective_date", "-created_at")
        rate = qs.first()
        if rate:
            return rate.rate
        # intentar inverso
        inv = ExchangeRate.objects.filter(
            company=company, base_currency=quote, quote_currency=base,
            is_active=True, effective_date__lte=on_date,
        ).order_by("-effective_date", "-created_at").first()
        if inv and inv.rate:
            return (Decimal("1") / inv.rate).quantize(Decimal("0.00000001"))
        raise ValueError(f"No hay tasa {base}/{quote} vigente para {on_date}")
