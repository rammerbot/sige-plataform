"""
Empresas legales del sistema SIGE.
Una cuenta SaaS (tenant) puede administrar una o varias empresas según el plan.
"""
import uuid
from django.db import models
from apps.core.models import TimeStampedModel, SoftDeleteModel, TenantScopedModel


class Company(TimeStampedModel, SoftDeleteModel, TenantScopedModel):
    """
    Empresa legal (razón social independiente).
    Tiene su propio RIF, configuración tributaria, moneda funcional y zona horaria.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30, verbose_name="Código interno")
    legal_name = models.CharField(max_length=255, verbose_name="Razón social")
    trade_name = models.CharField(max_length=255, blank=True, verbose_name="Nombre comercial")
    tax_id = models.CharField(max_length=30, verbose_name="RIF")

    TAXPAYER_ORDINARY = "ordinary"
    TAXPAYER_SPECIAL = "special"
    TAXPAYER_FORMAL = "formal"
    TAXPAYER_CHOICES = [
        (TAXPAYER_ORDINARY, "Ordinario"),
        (TAXPAYER_SPECIAL, "Especial"),
        (TAXPAYER_FORMAL, "Formal"),
    ]
    taxpayer_type = models.CharField(
        max_length=20, choices=TAXPAYER_CHOICES, default=TAXPAYER_ORDINARY, verbose_name="Tipo de contribuyente"
    )
    economic_activity = models.CharField(max_length=255, blank=True, verbose_name="Actividad económica")

    # Dirección fiscal
    address = models.TextField(blank=True, verbose_name="Dirección fiscal")
    state = models.CharField(max_length=100, blank=True, verbose_name="Estado")
    municipality = models.CharField(max_length=100, blank=True, verbose_name="Municipio")
    city = models.CharField(max_length=100, blank=True, verbose_name="Ciudad")
    phone = models.CharField(max_length=30, blank=True, verbose_name="Teléfono")
    email = models.EmailField(blank=True, verbose_name="Correo")
    logo = models.ImageField(upload_to="companies/logos/", null=True, blank=True, verbose_name="Logotipo")

    # Configuración operativa
    functional_currency = models.CharField(max_length=3, default="VES", verbose_name="Moneda funcional")
    timezone = models.CharField(max_length=50, default="America/Caracas", verbose_name="Zona horaria")

    class Meta:
        verbose_name = "Empresa"
        verbose_name_plural = "Empresas"
        ordering = ["legal_name"]
        unique_together = [
            ("tenant", "code"),
            ("tenant", "tax_id"),
        ]
        indexes = [
            models.Index(fields=["tenant", "is_active"]),
        ]

    def __str__(self):
        return self.trade_name or self.legal_name

    @property
    def display_name(self):
        return self.trade_name or self.legal_name


class CompanySettings(TimeStampedModel):
    """Configuración parametrizable por empresa."""

    company = models.OneToOneField(
        Company, on_delete=models.CASCADE, related_name="settings", verbose_name="Empresa"
    )

    # Inventario
    allow_negative_stock = models.BooleanField(default=False, verbose_name="Permitir stock negativo")
    cost_method = models.CharField(
        max_length=20,
        choices=[("fifo", "FIFO"), ("weighted_average", "Promedio ponderado")],
        default="weighted_average",
        verbose_name="Método de costeo",
    )

    # Ventas
    require_customer_on_sale = models.BooleanField(default=False, verbose_name="Exigir cliente en venta")
    require_cash_session_on_sale = models.BooleanField(
        default=False, verbose_name="Exigir sesión de caja abierta en venta"
    )
    max_line_discount_percent = models.DecimalField(
        max_digits=7, decimal_places=2, default=20,
        verbose_name="Descuento máx. % por línea sin autorización especial",
    )
    default_sales_channel = models.CharField(max_length=50, blank=True, verbose_name="Canal de venta por defecto")

    # Fiscal
    fiscal_enabled = models.BooleanField(default=False, verbose_name="Facturación fiscal activa")
    default_tax_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=16, verbose_name="Alícuota IVA por defecto (%)"
    )

    # Otros
    extra = models.JSONField(default=dict, blank=True, verbose_name="Configuración adicional")

    class Meta:
        verbose_name = "Configuración de empresa"
        verbose_name_plural = "Configuraciones de empresa"

    def __str__(self):
        return f"Config · {self.company}"
    # Imprenta digital autorizada (SENIAT Providencia 102 / 93)
    imprenta_name = models.CharField(max_length=255, blank=True, help_text="Razón social de la imprenta digital")
    imprenta_tax_id = models.CharField(max_length=30, blank=True, help_text="RIF de la imprenta digital")
    imprenta_authorization = models.CharField(max_length=80, blank=True, help_text="Nomenclatura y fecha de la Providencia de autorización")
    control_assignment_date = models.DateField(null=True, blank=True, help_text="Fecha de asignación del número de control (DDMMAAAA)")

