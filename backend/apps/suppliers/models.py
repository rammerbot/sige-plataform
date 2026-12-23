"""
Módulo de proveedores – Spec §7.
Catálogo por empresa; sucursales comparten el mismo catálogo (7.2).
"""
import uuid
from decimal import Decimal
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class Supplier(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Proveedor de mercancía o servicios."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30, verbose_name="Código")
    legal_name = models.CharField(max_length=255, verbose_name="Razón social")
    trade_name = models.CharField(max_length=255, blank=True, verbose_name="Nombre comercial")
    tax_id = models.CharField(max_length=30, verbose_name="RIF")

    phone = models.CharField(max_length=30, blank=True, verbose_name="Teléfono")
    email = models.EmailField(blank=True, verbose_name="Correo")
    address = models.TextField(blank=True, verbose_name="Dirección")
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)

    # Condiciones comerciales (spec 7.1)
    payment_terms = models.CharField(max_length=100, blank=True, verbose_name="Condiciones de pago")
    credit_days = models.PositiveIntegerField(default=0, verbose_name="Plazo de crédito (días)")
    currency = models.CharField(max_length=3, default="USD", verbose_name="Moneda habitual")

    bank_name = models.CharField(max_length=150, blank=True, verbose_name="Banco")
    bank_account = models.CharField(max_length=50, blank=True, verbose_name="Cuenta bancaria")
    notes = models.TextField(blank=True, verbose_name="Observaciones")

    class Meta:
        verbose_name = "Proveedor"
        verbose_name_plural = "Proveedores"
        ordering = ["legal_name"]
        unique_together = [("company", "code"), ("company", "tax_id")]
        indexes = [models.Index(fields=["company", "is_active"])]

    def __str__(self):
        return self.trade_name or self.legal_name


class SupplierContact(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    supplier = models.ForeignKey(
        Supplier, on_delete=models.CASCADE, related_name="contacts", verbose_name="Proveedor"
    )
    name = models.CharField(max_length=150, verbose_name="Nombre")
    role = models.CharField(max_length=100, blank=True, verbose_name="Cargo")
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    is_primary = models.BooleanField(default=False, verbose_name="Contacto principal")

    class Meta:
        verbose_name = "Contacto de proveedor"
        verbose_name_plural = "Contactos de proveedor"

    def __str__(self):
        return f"{self.name} ({self.supplier})"


class SupplierDocument(TimeStampedModel, CompanyScopedModel):
    """Adjuntos / documentos del proveedor (spec 7.2)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    supplier = models.ForeignKey(
        Supplier, on_delete=models.CASCADE, related_name="documents", verbose_name="Proveedor"
    )
    title = models.CharField(max_length=200, verbose_name="Título")
    file = models.FileField(upload_to="suppliers/documents/", verbose_name="Archivo")
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "Documento de proveedor"
        verbose_name_plural = "Documentos de proveedor"


class SupplierProduct(TimeStampedModel, CompanyScopedModel):
    """Asociación producto–proveedor con precio de referencia histórico."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    supplier = models.ForeignKey(
        Supplier, on_delete=models.CASCADE, related_name="supplier_products"
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.CASCADE, related_name="supplier_links"
    )
    supplier_sku = models.CharField(max_length=60, blank=True, verbose_name="SKU proveedor")
    last_cost = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Último costo",
    )
    currency = models.CharField(max_length=3, default="USD")
    lead_time_days = models.PositiveIntegerField(default=0, verbose_name="Tiempo de entrega (días)")

    class Meta:
        verbose_name = "Producto de proveedor"
        verbose_name_plural = "Productos de proveedor"
        unique_together = [("supplier", "product")]
