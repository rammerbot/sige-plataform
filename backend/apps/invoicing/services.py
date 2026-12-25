"""
Servicios de facturación – emisión inmutable, numeración segura, adaptador de emisión.
Spec §13 / RB-016.
"""
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError

from apps.taxes.services import TaxEngine
from .models import (
    DocumentSeries, FiscalDocument, FiscalDocumentLine, FiscalDocumentEvent, EmissionProvider,
)


class InvoicingService:
    @classmethod
    def _recalc_document(cls, document: FiscalDocument):
        subtotal = Decimal("0")
        discount_total = Decimal("0")
        tax_total = Decimal("0")
        taxable = Decimal("0")
        for line in document.lines.all():
            calc = TaxEngine.compute_line(
                line.quantity, line.unit_price, line.discount_percent, line.tax_rate_percent
            )
            line.taxable_base = calc["taxable_base"]
            line.tax_amount = calc["tax_amount"]
            line.line_total = calc["total"]
            line.save(update_fields=["taxable_base", "tax_amount", "line_total", "updated_at"])
            subtotal += calc["taxable_base"]
            discount_total += calc["discount"]
            tax_total += calc["tax_amount"]
            taxable += calc["taxable_base"]
        document.subtotal = subtotal
        document.discount_total = discount_total
        document.taxable_base = taxable
        document.tax_total = tax_total
        document.total = subtotal + tax_total
        if document.exchange_rate:
            document.amount_functional = (document.total * document.exchange_rate).quantize(Decimal("0.0001"))
        document.save()

    # Tipos de documento permitidos desde venta comercial
    _SALE_DOC_TYPES = {
        DocumentSeries.DocumentType.INVOICE,
        DocumentSeries.DocumentType.NON_FISCAL,
        DocumentSeries.DocumentType.DELIVERY_NOTE,
        DocumentSeries.DocumentType.DISPATCH_GUIDE,
        DocumentSeries.DocumentType.CONTINGENCY,
    }

    @classmethod
    @transaction.atomic
    def create_from_sale(
        cls,
        sale,
        series: DocumentSeries,
        user=None,
        emission_provider=None,
        template=None,
        auto_issue: bool = False,
    ):
        """
        Genera documento (fiscal o no fiscal) a partir de una venta comercial.

        - Serie fiscal (invoice): queda en DRAFT hasta issue().
        - Serie no fiscal / contingencia / nota de entrega: puede auto_issue=True
          para numerar y congelar de inmediato (uso POS / ticket).
        """
        if series.document_type not in cls._SALE_DOC_TYPES:
            raise ValidationError(
                f"Tipo de serie no permitido desde venta: {series.document_type}"
            )
        company = sale.company
        customer = sale.customer
        doc = FiscalDocument.objects.create(
            tenant=sale.tenant,
            company=company,
            series=series,
            document_type=series.document_type,
            number=f"DRAFT-{sale.number}",  # temporal hasta emitir
            status=FiscalDocument.Status.DRAFT,
            branch=sale.branch,
            customer=customer,
            issuer_tax_id=company.tax_id,
            issuer_name=company.legal_name,
            issuer_address=getattr(company, "address", "") or "",
            customer_tax_id=getattr(customer, "tax_id", "") or "",
            customer_name=customer.display_name if customer else "",
            customer_address=getattr(customer, "address", "") or "",
            sale=sale,
            currency=sale.currency,
            emission_provider=emission_provider,
            template=template,
            created_by=user,
        )
        for i, line in enumerate(sale.lines.select_related("product")):
            FiscalDocumentLine.objects.create(
                tenant=sale.tenant,
                company=company,
                document=doc,
                product=line.product,
                description=line.description or (line.product.name if line.product_id else ""),
                quantity=line.quantity,
                unit_price=line.unit_price,
                discount_percent=line.discount_percent,
                tax_rate_percent=line.tax_rate,
                sort_order=i,
            )
        cls._recalc_document(doc)
        FiscalDocumentEvent.objects.create(
            tenant=sale.tenant, company=company, document=doc,
            event_type=FiscalDocumentEvent.EventType.CREATED,
            message=f"Borrador desde venta {sale.number} ({series.document_type})",
            user=user,
        )

        # No fiscal / contingencia / guía: emitir de inmediato si se solicita
        should_auto = auto_issue or (
            series.document_type in (
                DocumentSeries.DocumentType.NON_FISCAL,
                DocumentSeries.DocumentType.CONTINGENCY,
                DocumentSeries.DocumentType.DELIVERY_NOTE,
            )
            and not series.is_fiscal
        )
        if should_auto:
            doc = cls.issue(doc, user=user)
        return doc

    @classmethod
    def get_default_series(cls, company, document_type=None, prefer_non_fiscal=True):
        """Obtiene serie por defecto para la empresa (no fiscal primero si aplica)."""
        qs = DocumentSeries.objects.filter(company=company, is_active=True)
        if document_type:
            qs = qs.filter(document_type=document_type)
        if prefer_non_fiscal:
            series = qs.filter(
                document_type=DocumentSeries.DocumentType.NON_FISCAL
            ).order_by("id").first()
            if series:
                return series
            series = qs.filter(is_fiscal=False).order_by("id").first()
            if series:
                return series
        return qs.order_by("id").first()

    @classmethod
    @transaction.atomic
    def ensure_sale_document(cls, sale, user=None, prefer_non_fiscal=True):
        """
        Garantiza un documento comercial para la venta:
        usa serie no fiscal por defecto y la emite con numeración real.
        """
        existing = FiscalDocument.objects.filter(sale=sale).exclude(
            status=FiscalDocument.Status.VOIDED
            if hasattr(FiscalDocument.Status, "VOIDED")
            else "voided"
        ).first()
        if existing:
            return existing
        series = cls.get_default_series(sale.company, prefer_non_fiscal=prefer_non_fiscal)
        if not series:
            return None
        return cls.create_from_sale(
            sale, series, user=user, auto_issue=not series.is_fiscal
        )

    @classmethod
    @transaction.atomic
    def issue(cls, document: FiscalDocument, user=None):
        """
        Emite el documento: asigna numeración, congela snapshot, marca inmutable.
        Spec 13.4 – no se puede modificar silenciosamente después.
        """
        if document.status != FiscalDocument.Status.DRAFT:
            raise ValidationError("Solo se emiten documentos en borrador.")
        if not document.lines.exists():
            raise ValidationError("El documento no tiene líneas.")

        cls._recalc_document(document)
        number, control = DocumentSeries.allocate_number(document.series_id)
        document.number = number
        if control is not None:
            document.control_number = str(control)
        document.status = FiscalDocument.Status.ISSUED
        document.issued_at = timezone.now()
        document.issued_by = user
        document.issued_payload = {
            "number": number,
            "control_number": document.control_number,
            "issuer_tax_id": document.issuer_tax_id,
            "issuer_name": document.issuer_name,
            "customer_tax_id": document.customer_tax_id,
            "customer_name": document.customer_name,
            "currency": document.currency,
            "subtotal": str(document.subtotal),
            "tax_total": str(document.tax_total),
            "total": str(document.total),
            "lines": [
                {
                    "description": ln.description,
                    "quantity": str(ln.quantity),
                    "unit_price": str(ln.unit_price),
                    "tax_rate_percent": str(ln.tax_rate_percent),
                    "taxable_base": str(ln.taxable_base),
                    "tax_amount": str(ln.tax_amount),
                    "line_total": str(ln.line_total),
                }
                for ln in document.lines.all()
            ],
            "issued_at": document.issued_at.isoformat(),
        }
        document.save()

        FiscalDocumentEvent.objects.create(
            tenant=document.tenant, company=document.company, document=document,
            event_type=FiscalDocumentEvent.EventType.ISSUED,
            message=f"Emitido {number}",
            payload=document.issued_payload,
            user=user,
        )

        # Adaptador de emisión (placeholder – no constituye cumplimiento legal por sí solo)
        provider = document.emission_provider
        if provider and provider.provider_type != EmissionProvider.ProviderType.MANUAL:
            FiscalDocumentEvent.objects.create(
                tenant=document.tenant, company=document.company, document=document,
                event_type=FiscalDocumentEvent.EventType.EMISSION_SENT,
                message=f"Enviado a medio de emisión: {provider.code} ({provider.provider_type})",
                payload={"provider": provider.code, "config_keys": list((provider.config or {}).keys())},
                user=user,
            )
        return document

    @classmethod
    @transaction.atomic
    def issue_credit_note(cls, original: FiscalDocument, series: DocumentSeries, lines_data, reason, user=None):
        """Nota de crédito referenciada al documento original (corrección autorizada)."""
        if original.status != FiscalDocument.Status.ISSUED:
            raise ValidationError("Solo se corrigen documentos emitidos.")
        if series.document_type != DocumentSeries.DocumentType.CREDIT_NOTE:
            raise ValidationError("La serie debe ser de nota de crédito.")
        doc = FiscalDocument.objects.create(
            tenant=original.tenant,
            company=original.company,
            series=series,
            document_type=series.document_type,
            number=f"DRAFT-NC-{original.number}",
            status=FiscalDocument.Status.DRAFT,
            branch=original.branch,
            customer=original.customer,
            issuer_tax_id=original.issuer_tax_id,
            issuer_name=original.issuer_name,
            issuer_address=original.issuer_address,
            customer_tax_id=original.customer_tax_id,
            customer_name=original.customer_name,
            customer_address=original.customer_address,
            related_document=original,
            currency=original.currency,
            exchange_rate=original.exchange_rate,
            notes=reason or "",
            created_by=user,
        )
        for i, ld in enumerate(lines_data):
            FiscalDocumentLine.objects.create(
                tenant=original.tenant, company=original.company, document=doc,
                description=ld.get("description", ""),
                quantity=ld["quantity"],
                unit_price=ld["unit_price"],
                discount_percent=ld.get("discount_percent", 0),
                tax_rate_percent=ld.get("tax_rate_percent", 0),
                product_id=ld.get("product"),
                sort_order=i,
            )
        cls._recalc_document(doc)
        return cls.issue(doc, user=user)

    @classmethod
    @transaction.atomic

    @classmethod
    @transaction.atomic
    def issue_debit_note(cls, original: FiscalDocument, series: DocumentSeries, lines_data, reason, user=None):
        """Nota de débito referenciada al documento original (auditoría / contabilidad)."""
        if original.status != FiscalDocument.Status.ISSUED:
            raise ValidationError("Solo se emite ND sobre documentos emitidos.")
        if series.document_type != DocumentSeries.DocumentType.DEBIT_NOTE:
            # allow if series is debit or fallback if type name matches
            if getattr(series, "document_type", "") not in (
                DocumentSeries.DocumentType.DEBIT_NOTE,
                "debit_note",
            ):
                raise ValidationError("La serie debe ser de tipo nota de débito.")
        doc = FiscalDocument.objects.create(
            tenant=original.tenant,
            company=original.company,
            series=series,
            document_type=DocumentSeries.DocumentType.DEBIT_NOTE,
            number="DRAFT-TMP",
            branch=original.branch,
            customer=original.customer,
            issuer_tax_id=original.issuer_tax_id,
            issuer_name=original.issuer_name,
            issuer_address=original.issuer_address,
            customer_tax_id=original.customer_tax_id,
            customer_name=original.customer_name,
            customer_address=original.customer_address,
            related_document=original,
            currency=original.currency,
            exchange_rate=original.exchange_rate,
            notes=reason or "",
            created_by=user,
        )
        for i, ld in enumerate(lines_data):
            FiscalDocumentLine.objects.create(
                tenant=original.tenant, company=original.company, document=doc,
                description=ld.get("description", ""),
                quantity=ld["quantity"],
                unit_price=ld["unit_price"],
                discount_percent=ld.get("discount_percent", 0),
                tax_rate_percent=ld.get("tax_rate_percent", 0),
                product_id=ld.get("product"),
                sort_order=i,
            )
        cls._recalc_document(doc)
        return cls.issue(doc, user=user)

    @classmethod
    def mark_contingency(cls, document: FiscalDocument, reason: str, user=None):
        """Pasa a modo contingencia (Spec 13.3)."""
        if document.status not in (FiscalDocument.Status.DRAFT, FiscalDocument.Status.ISSUED):
            raise ValidationError("Estado no válido para contingencia.")
        document.status = FiscalDocument.Status.CONTINGENCY
        document.contingency_reason = reason
        document.save(update_fields=["status", "contingency_reason", "updated_at"])
        FiscalDocumentEvent.objects.create(
            tenant=document.tenant, company=document.company, document=document,
            event_type=FiscalDocumentEvent.EventType.CONTINGENCY,
            message=reason,
            user=user,
        )
        return document
