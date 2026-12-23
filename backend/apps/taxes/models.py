"""
Motor fiscal configurable y versionado – Spec §13.2.
Impuestos, alícuotas, exenciones, retenciones y categorías fiscales.
Las reglas no alteran documentos históricos (vigencia por fechas).
"""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class Tax(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Impuesto parametrizable (IVA, IGTF, etc.)."""

    class TaxType(models.TextChoices):
        VAT = "vat", "IVA / Impuesto al valor agregado"
        SURCHARGE = "surcharge", "Recargo"
        WITHHOLDING = "withholding", "Retención"
        OTHER = "other", "Otro"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=120)
    tax_type = models.CharField(max_length=20, choices=TaxType.choices, default=TaxType.VAT)
    is_compound = models.BooleanField(default=False, help_text="Se calcula sobre base + otros impuestos")

    class Meta:
        unique_together = [("company", "code")]
        verbose_name = "Impuesto"
        verbose_name_plural = "Impuestos"

    def __str__(self):
        return f"{self.code} – {self.name}"


class TaxRate(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """
    Alícuota versionada por vigencia. Spec 13.2.
    No se sobrescribe: se crea una nueva fila con nuevas fechas.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tax = models.ForeignKey(Tax, on_delete=models.PROTECT, related_name="rates")
    code = models.CharField(max_length=30, help_text="Ej: IVA16, IVA8, IVA0")
    name = models.CharField(max_length=120)
    rate_percent = models.DecimalField(
        max_digits=7, decimal_places=4,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
    )
    valid_from = models.DateField(verbose_name="Vigente desde")
    valid_to = models.DateField(null=True, blank=True, verbose_name="Vigente hasta")
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ["-valid_from"]
        verbose_name = "Alícuota"
        indexes = [models.Index(fields=["company", "tax", "-valid_from"])]

    def __str__(self):
        return f"{self.code} {self.rate_percent}%"


class FiscalCategory(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Categoría fiscal de producto/servicio (afecta alícuota por defecto)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=120)
    default_tax_rate = models.ForeignKey(
        TaxRate, on_delete=models.SET_NULL, null=True, blank=True, related_name="categories"
    )

    class Meta:
        unique_together = [("company", "code")]
        verbose_name = "Categoría fiscal"


class ExemptionRule(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Exención / exoneración parametrizable con vigencia."""

    class Scope(models.TextChoices):
        PRODUCT = "product", "Producto"
        CUSTOMER = "customer", "Cliente"
        CATEGORY = "category", "Categoría fiscal"
        GLOBAL = "global", "Global"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=150)
    tax = models.ForeignKey(Tax, on_delete=models.PROTECT, related_name="exemptions")
    scope = models.CharField(max_length=20, choices=Scope.choices, default=Scope.PRODUCT)
    legal_reference = models.CharField(max_length=255, blank=True)
    valid_from = models.DateField()
    valid_to = models.DateField(null=True, blank=True)

    class Meta:
        unique_together = [("company", "code")]
        verbose_name = "Exención / exoneración"


class WithholdingRule(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Regla de retención (ISLR, IVA, etc.)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=150)
    tax = models.ForeignKey(Tax, on_delete=models.PROTECT, related_name="withholdings")
    rate_percent = models.DecimalField(
        max_digits=7, decimal_places=4,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
    )
    applies_to = models.CharField(
        max_length=20,
        choices=[("customer", "Cliente"), ("supplier", "Proveedor")],
        default="supplier",
    )
    valid_from = models.DateField()
    valid_to = models.DateField(null=True, blank=True)

    class Meta:
        unique_together = [("company", "code")]
        verbose_name = "Regla de retención"
