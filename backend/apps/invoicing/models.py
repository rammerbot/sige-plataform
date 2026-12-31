"""
Facturación y documentos fiscales – Spec §13.
Independiente de la lógica comercial de ventas.
Documentos inmutables tras emisión (13.4). Numeración segura (RB-016).
"""
import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models, transaction
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class DocumentSeries(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Serie y numeración documental. Spec 13.2 / RB-016."""

    class DocumentType(models.TextChoices):
        INVOICE = "invoice", "Factura fiscal"
        CREDIT_NOTE = "credit_note", "Nota de crédito"
        DEBIT_NOTE = "debit_note", "Nota de débito"
        DELIVERY_NOTE = "delivery_note", "Nota de entrega"
        DISPATCH_GUIDE = "dispatch_guide", "Guía de despacho"
        WITHHOLDING = "withholding", "Comprobante de retención"
        NON_FISCAL = "non_fiscal", "Comprobante no fiscal"
        CONTINGENCY = "contingency", "Documento de contingencia"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=20)
    name = models.CharField(max_length=120)
    document_type = models.CharField(max_length=30, choices=DocumentType.choices)
    prefix = models.CharField(max_length=20, blank=True)
    next_number = models.PositiveIntegerField(default=1)
    padding = models.PositiveSmallIntegerField(default=8)
    is_fiscal = models.BooleanField(default=True)
    control_number_next = models.PositiveIntegerField(null=True, blank=True)
    control_identifier = models.CharField(max_length=2, default="00", help_text="Identificador de 2 dígitos (SENIAT)")
    control_number_from = models.PositiveIntegerField(null=True, blank=True, help_text="Inicio del rango asignado")
    control_number_to = models.PositiveIntegerField(null=True, blank=True, help_text="Fin del rango asignado")
    branch = models.ForeignKey(
        "branches.Branch", on_delete=models.SET_NULL, null=True, blank=True, related_name="document_series"
    )

    class Meta:
        unique_together = [("company", "code")]
        verbose_name = "Serie documental"

    def __str__(self):
        return f"{self.code} ({self.get_document_type_display()})"

    @classmethod
    def allocate_number(cls, series_id):
        """Asigna número de documento y de control de forma atómica (RB-016).

        - Número de documento: ``prefix + next_number`` con padding.
        - Número de control: obligatorio en series fiscales.
          Si ``control_number_next`` no está configurado, se genera un control
          correlativo interno ``CTRL-{padding}`` para trazabilidad (no sustituye
          un rango SENIAT / proveedor autorizado cuando el régimen lo exija).
        """
        with transaction.atomic():
            series = cls.objects.select_for_update(of=("self",)).get(pk=series_id)
            num = series.next_number
            series.next_number = num + 1
            doc_number = f"{series.prefix}{str(num).zfill(series.padding)}"
            control = None
            if series.is_fiscal:
                if series.control_number_next is not None:
                    control = series.control_number_next
                    series.control_number_next = control + 1
                else:
                    # Control interno correlativo hasta integrar rango oficial / proveedor digital
                    control = num
                    series.control_number_next = num + 1
            elif series.control_number_next is not None:
                control = series.control_number_next
                series.control_number_next = control + 1
            series.save(update_fields=["next_number", "control_number_next", "updated_at"])
            if control is not None:
                ident = (series.control_identifier or "00")[:2]
                control = f"{ident}-{str(control).zfill(8)}"
            return doc_number, control


class DocumentTemplate(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Plantilla de impresión / representación del documento."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=120)
    document_type = models.CharField(max_length=30, choices=DocumentSeries.DocumentType.choices)
    body_html = models.TextField(blank=True, help_text="Plantilla HTML con placeholders")
    is_default = models.BooleanField(default=False)

    class Meta:
        unique_together = [("company", "code")]
        verbose_name = "Plantilla de documento"


class EmissionProvider(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """
    Medio de emisión fiscal (impresora fiscal, proveedor digital, contingencia).
    Spec 13.3 – preparado para régimen digital/electrónico y contingencia.
    """

    class ProviderType(models.TextChoices):
        MANUAL = "manual", "Emisión manual / plantilla"
        FISCAL_PRINTER = "fiscal_printer", "Impresora fiscal"
        DIGITAL = "digital", "Proveedor digital / electrónico"
        CONTINGENCY = "contingency", "Modo contingencia"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=120)
    provider_type = models.CharField(max_length=30, choices=ProviderType.choices, default=ProviderType.MANUAL)
    config = models.JSONField(default=dict, blank=True, help_text="Parámetros del adaptador")
    is_default = models.BooleanField(default=False)

    class Meta:
        unique_together = [("company", "code")]
        verbose_name = "Medio de emisión"


class FiscalDocument(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """
    Documento fiscal/comercial emitido. Spec 13.1 / 13.4.
    Tras status=issued es inmutable (correcciones vía NC/ND).
    """

    class Status(models.TextChoices):
        DRAFT = "draft", "Borrador"
        ISSUED = "issued", "Emitido"
        CANCELLED = "cancelled", "Anulado"
        CONTINGENCY = "contingency", "Contingencia"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    series = models.ForeignKey(DocumentSeries, on_delete=models.PROTECT, related_name="documents")
    document_type = models.CharField(max_length=30, choices=DocumentSeries.DocumentType.choices)
    number = models.CharField(max_length=40)
    control_number = models.CharField(max_length=40, blank=True)
    external_id = models.CharField(max_length=80, blank=True, help_text="ID del proveedor fiscal")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)

    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="fiscal_documents")
    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.PROTECT, null=True, blank=True, related_name="fiscal_documents"
    )
    # Snapshot fiscal emisor / receptor (13.1) – no depende de cambios posteriores
    issuer_tax_id = models.CharField(max_length=30)
    issuer_name = models.CharField(max_length=255)
    issuer_address = models.TextField(blank=True)
    customer_tax_id = models.CharField(max_length=30, blank=True)
    customer_name = models.CharField(max_length=255, blank=True)
    customer_address = models.TextField(blank=True)

    sale = models.ForeignKey(
        "sales.Sale", on_delete=models.SET_NULL, null=True, blank=True, related_name="fiscal_documents"
    )
    related_document = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="corrections",
        help_text="NC/ND o anulación referencian el documento original",
    )

    issued_at = models.DateTimeField(null=True, blank=True)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="fiscal_documents_issued",
    )
    emission_provider = models.ForeignKey(
        EmissionProvider, on_delete=models.SET_NULL, null=True, blank=True, related_name="documents"
    )
    template = models.ForeignKey(
        DocumentTemplate, on_delete=models.SET_NULL, null=True, blank=True, related_name="documents"
    )

    currency = models.CharField(max_length=3, default="VES")
    exchange_rate = models.DecimalField(max_digits=18, decimal_places=8, null=True, blank=True)
    amount_functional = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)

    subtotal = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    discount_total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    taxable_base = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    tax_total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))

    notes = models.TextField(blank=True)
    contingency_reason = models.TextField(blank=True)
    # Snapshot inmutable del payload emitido
    issued_payload = models.JSONField(null=True, blank=True)
    content_hash = models.CharField(
        max_length=64, blank=True,
        help_text="SHA-256 del snapshot emitido (integridad / auditoría).",
    )

    class Meta:
        unique_together = [("company", "series", "number")]
        ordering = ["-created_at"]
        verbose_name = "Documento fiscal"
        indexes = [
            models.Index(fields=["company", "document_type", "status"]),
            models.Index(fields=["company", "issued_at"]),
        ]

    def __str__(self):
        return f"{self.get_document_type_display()} {self.number}"


    # Campos congelados tras emisión (no se permiten cambios silenciosos)
    _IMMUTABLE_FIELDS = (
        "number", "control_number", "document_type", "series_id",
        "issuer_tax_id", "issuer_name", "issuer_address",
        "customer_tax_id", "customer_name", "customer_address",
        "currency", "exchange_rate", "subtotal", "discount_total",
        "taxable_base", "tax_total", "total", "amount_functional",
        "issued_payload", "content_hash", "issued_at", "issued_by_id",
        "sale_id", "related_document_id", "branch_id",
    )

    def save(self, *args, **kwargs):
        """RB-005 / Spec 13.4: documento emitido es inmutable.

        Solo se permiten cambios de estado controlados (p. ej. contingencia)
        y campos operativos no fiscales. Cualquier intento de alterar montos,
        numeración o identidad fiscal se rechaza.
        """
        if self.pk and self.status == self.Status.ISSUED:
            try:
                original = FiscalDocument.objects.filter(pk=self.pk).values(
                    *self._IMMUTABLE_FIELDS, "status"
                ).get()
            except FiscalDocument.DoesNotExist:
                original = None
            if original and original.get("status") == self.Status.ISSUED:
                from django.core.exceptions import ValidationError
                for field in self._IMMUTABLE_FIELDS:
                    # Comparar IDs de FK con sufijo _id
                    current = getattr(self, field, None)
                    prev = original.get(field)
                    if current is None and prev in (None, ""):
                        continue
                    if str(current or "") != str(prev or ""):
                        raise ValidationError(
                            f"Documento emitido inmutable: no se puede modificar '{field}'. "
                            "Use Nota de Crédito / Nota de Débito."
                        )
        super().save(*args, **kwargs)


class FiscalDocumentLine(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(FiscalDocument, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0.0001"))])
    unit_price = models.DecimalField(max_digits=18, decimal_places=4, validators=[MinValueValidator(Decimal("0"))])
    discount_percent = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal("0"))
    tax_rate = models.ForeignKey(
        "taxes.TaxRate", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    tax_rate_percent = models.DecimalField(max_digits=7, decimal_places=4, default=Decimal("0"))
    # Snapshot de cálculo al emitir
    taxable_base = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    tax_amount = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    line_total = models.DecimalField(max_digits=18, decimal_places=4, default=Decimal("0"))
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "created_at"]
        verbose_name = "Línea de documento fiscal"


class FiscalDocumentEvent(TimeStampedModel, CompanyScopedModel):
    """Historial de eventos inmutable del documento (13.4)."""

    class EventType(models.TextChoices):
        CREATED = "created", "Creado"
        ISSUED = "issued", "Emitido"
        CANCELLED = "cancelled", "Anulado"
        CORRECTED = "corrected", "Corregido por NC/ND"
        CONTINGENCY = "contingency", "Pasado a contingencia"
        EMISSION_SENT = "emission_sent", "Enviado a medio de emisión"
        EMISSION_ACK = "emission_ack", "Acuse de medio de emisión"
        EMISSION_ERROR = "emission_error", "Error de emisión"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(FiscalDocument, on_delete=models.CASCADE, related_name="events")
    event_type = models.CharField(max_length=30, choices=EventType.choices)
    message = models.TextField(blank=True)
    payload = models.JSONField(null=True, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )

    class Meta:
        ordering = ["created_at"]
        verbose_name = "Evento de documento fiscal"
