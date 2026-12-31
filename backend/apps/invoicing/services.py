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
    def _tenant_of(cls, obj):
        return getattr(obj, "tenant", None) or getattr(getattr(obj, "company", None), "tenant", None)

    @classmethod
    def _assert_plan_for_series(cls, company, series):
        """Enforcement SaaS: fiscal solo si el plan lo permite."""
        from apps.subscriptions.plan_enforcement import PlanEnforcementService

        tenant = getattr(company, "tenant", None)
        if tenant is None:
            return
        is_fiscal = bool(getattr(series, "is_fiscal", False))
        if is_fiscal:
            PlanEnforcementService.assert_can_issue_fiscal(tenant)
            PlanEnforcementService.assert_fiscal_monthly_quota(tenant, company=company)
        else:
            PlanEnforcementService.assert_can_issue_ticket(tenant)

    @classmethod
    def _force_non_fiscal_if_plan_blocks(cls, company, prefer_non_fiscal: bool) -> bool:
        """Si el plan no tiene fiscal, forzar ticket aunque el cliente pida factura."""
        from apps.subscriptions.plan_enforcement import PlanEnforcementService

        tenant = getattr(company, "tenant", None)
        if tenant is None:
            return prefer_non_fiscal
        limits = PlanEnforcementService.get_limits(tenant)
        if not limits.allow_fiscal_invoicing:
            return True
        return prefer_non_fiscal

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
        if not getattr(sale, "branch_id", None):
            from apps.branches.models import Branch
            sale.branch = (
                Branch.objects.filter(company=company, is_active=True).order_by("id").first()
                or Branch.objects.filter(company=company).order_by("id").first()
            )
            if not sale.branch_id:
                raise ValidationError("La venta no tiene sucursal y la empresa no tiene sucursales.")
        # Receptor: personalizado (cliente con RIF/CI) o Consumidor Final (VE)
        if customer:
            cust_tax = (getattr(customer, "tax_id", None) or "").strip()
            cust_name = (
                getattr(customer, "display_name", None)
                or getattr(customer, "legal_name", None)
                or getattr(customer, "trade_name", None)
                or str(customer)
            )
            cust_addr = getattr(customer, "address", "") or ""
        else:
            cust_tax = ""
            cust_name = "CONSUMIDOR FINAL"
            cust_addr = ""
        doc = FiscalDocument.objects.create(
            tenant=sale.tenant,
            company=company,
            series=series,
            document_type=series.document_type,
            number=f"DRAFT-{sale.number}",  # temporal hasta emitir
            status=FiscalDocument.Status.DRAFT,
            branch=sale.branch,
            customer=customer,
            issuer_tax_id=company.tax_id or "",
            issuer_name=company.legal_name or getattr(company, "name", "") or "",
            issuer_address=getattr(company, "address", "") or "",
            customer_tax_id=cust_tax,
            customer_name=cust_name,
            customer_address=cust_addr,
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
        """Serie por defecto.

        - prefer_non_fiscal=True (POS consumidor final): ticket/comprobante no fiscal.
        - prefer_non_fiscal=False (factura personalizada): serie fiscal tipo invoice.
        """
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
        # Factura personalizada / fiscal
        series = qs.filter(
            document_type=DocumentSeries.DocumentType.INVOICE,
            is_fiscal=True,
        ).order_by("id").first()
        if series:
            return series
        series = qs.filter(is_fiscal=True).order_by("id").first()
        if series:
            return series
        series = qs.filter(
            document_type=DocumentSeries.DocumentType.INVOICE
        ).order_by("id").first()
        return series or qs.order_by("id").first()


    @classmethod
    def ensure_company_series(cls, company):
        """Crea series mínimas (ticket no fiscal + factura) si la empresa no tiene ninguna activa.

        Evita el caso «venta OK sin PDF» por falta de configuración inicial.
        """
        from apps.branches.models import Branch

        qs = DocumentSeries.objects.filter(company=company, is_active=True)
        tenant = company.tenant
        branch = (
            Branch.objects.filter(company=company, is_active=True).order_by("id").first()
            or Branch.objects.filter(company=company).order_by("id").first()
        )
        defaults_common = {"tenant": tenant, "branch": branch, "next_number": 1, "padding": 8}

        # Siempre asegurar ticket no fiscal + factura (get_or_create es idempotente)
        DocumentSeries.objects.get_or_create(
            company=company,
            code="TICKET",
            defaults={
                **defaults_common,
                "name": "Comprobante / ticket (consumidor final)",
                "document_type": DocumentSeries.DocumentType.NON_FISCAL,
                "prefix": "T-",
                "is_fiscal": False,
            },
        )
        DocumentSeries.objects.get_or_create(
            company=company,
            code="FACT",
            defaults={
                **defaults_common,
                "name": "Factura fiscal",
                "document_type": DocumentSeries.DocumentType.INVOICE,
                "prefix": "F-",
                "is_fiscal": True,
                "control_number_next": 1,
            },
        )
        DocumentSeries.objects.get_or_create(
            company=company,
            code="NC",
            defaults={
                **defaults_common,
                "name": "Nota de crédito",
                "document_type": DocumentSeries.DocumentType.CREDIT_NOTE,
                "prefix": "NC-",
                "is_fiscal": True,
                "control_number_next": 1,
            },
        )
        return DocumentSeries.objects.filter(company=company, is_active=True)

    @classmethod
    @transaction.atomic
    def ensure_sale_document(cls, sale, user=None, prefer_non_fiscal=True):
        """
        Garantiza un documento comercial para la venta:
        usa serie no fiscal por defecto (consumidor final) o fiscal (personalizada)
        y la emite con numeración real cuando corresponde.
        """
        existing = (
            FiscalDocument.objects.filter(sale=sale, is_active=True)
            .exclude(status="voided")
            .select_related("series")
            .order_by("-created_at")
            .first()
        )
        if existing:
            return existing

        cls.ensure_company_series(sale.company)
        # Plan básico sin fiscal → siempre TICKET aunque el cliente pida factura
        prefer_non_fiscal = cls._force_non_fiscal_if_plan_blocks(
            sale.company, prefer_non_fiscal
        )
        series = cls.get_default_series(sale.company, prefer_non_fiscal=prefer_non_fiscal)
        if not series:
            # Último recurso: cualquier serie usable desde venta
            series = (
                DocumentSeries.objects.filter(company=sale.company, is_active=True)
                .exclude(
                    document_type__in=[
                        DocumentSeries.DocumentType.CREDIT_NOTE,
                        DocumentSeries.DocumentType.DEBIT_NOTE,
                        DocumentSeries.DocumentType.WITHHOLDING,
                    ]
                )
                .order_by("id")
                .first()
            )
        if not series:
            raise ValidationError(
                "No hay series documentales configuradas para esta empresa. "
                "Cree una serie TICKET o FACT en Facturación."
            )
        return cls.create_from_sale(
            sale, series, user=user, auto_issue=not series.is_fiscal
        )

    @classmethod
    @transaction.atomic
    def issue(cls, document: FiscalDocument, user=None):
        """
        Emite el documento: asigna numeración, congela snapshot, marca inmutable.
        Spec 13.4 – no se puede modificar silenciosamente después.
        Único camino de emisión fiscal del sistema (consolidado).
        """
        if document.status != FiscalDocument.Status.DRAFT:
            raise ValidationError("Solo se emiten documentos en borrador.")
        if not document.lines.exists():
            raise ValidationError("El documento no tiene líneas.")

        # Enforcement por plan SaaS (fiscal vs ticket)
        if document.series_id:
            series = document.series
            cls._assert_plan_for_series(document.company, series)

        cls._recalc_document(document)
        number, control = DocumentSeries.allocate_number(document.series_id)
        document.number = number
        if control is not None:
            document.control_number = str(control)
        elif document.series.is_fiscal and not document.control_number:
            # Fallback: no debería ocurrir tras allocate_number mejorado
            document.control_number = document.number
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
        import hashlib, json
        try:
            payload_bytes = json.dumps(document.issued_payload, sort_keys=True, default=str).encode("utf-8")
            digest = hashlib.sha256(payload_bytes).hexdigest()
            document.issued_payload["content_hash"] = digest
            if hasattr(document, "content_hash"):
                document.content_hash = digest
        except Exception:
            pass
        document.save()

        FiscalDocumentEvent.objects.create(
            tenant=document.tenant, company=document.company, document=document,
            event_type=FiscalDocumentEvent.EventType.ISSUED,
            message=f"Emitido {number}",
            payload=document.issued_payload,
            user=user,
        )

        # Emisión digital solo si el plan lo permite (Profesional+)
        provider = document.emission_provider
        if provider and provider.provider_type != EmissionProvider.ProviderType.MANUAL:
            from apps.subscriptions.plan_enforcement import PlanEnforcementService
            tenant = document.tenant
            try:
                if tenant:
                    PlanEnforcementService.assert_can_use_digital_emission(tenant)
                FiscalDocumentEvent.objects.create(
                    tenant=document.tenant, company=document.company, document=document,
                    event_type=FiscalDocumentEvent.EventType.EMISSION_SENT,
                    message=f"Enviado a medio de emisión: {provider.code} ({provider.provider_type})",
                    payload={
                        "provider": provider.code,
                        "provider_type": provider.provider_type,
                        "config_keys": list((provider.config or {}).keys()),
                        "digital": True,
                    },
                    user=user,
                )
                # Hook adaptador (stub / HTTP) — no es homologación legal por sí solo
                try:
                    from apps.invoicing.providers import get_provider
                    adapter = get_provider(provider)
                    if adapter and hasattr(adapter, "send"):
                        adapter.send(document)
                except Exception as send_exc:
                    FiscalDocumentEvent.objects.create(
                        tenant=document.tenant, company=document.company, document=document,
                        event_type=FiscalDocumentEvent.EventType.EMISSION_ERROR,
                        message=f"Error en emisión digital: {send_exc}",
                        payload={"error": str(send_exc)},
                        user=user,
                    )
            except Exception as plan_exc:
                # Documento ya emitido localmente; no se envía digital
                FiscalDocumentEvent.objects.create(
                    tenant=document.tenant, company=document.company, document=document,
                    event_type=FiscalDocumentEvent.EventType.ISSUED,
                    message=(
                        f"Documento emitido localmente. Emisión digital omitida: {plan_exc}"
                    ),
                    payload={"digital_skipped": True, "reason": str(plan_exc)},
                    user=user,
                )
        return document

    @classmethod
    @transaction.atomic
    def issue_credit_note(cls, original: FiscalDocument, series: DocumentSeries, lines_data, reason, user=None):
        from apps.subscriptions.plan_enforcement import PlanEnforcementService
        tenant = cls._tenant_of(original)
        """Nota de crédito referenciada al documento original (corrección autorizada)."""
        if tenant:
            PlanEnforcementService.assert_can_issue_credit_debit_note(tenant)
            PlanEnforcementService.assert_can_issue_fiscal(tenant)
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
        from apps.subscriptions.plan_enforcement import PlanEnforcementService
        tenant = cls._tenant_of(original)
        if tenant:
            PlanEnforcementService.assert_can_issue_credit_debit_note(tenant)
            PlanEnforcementService.assert_can_issue_fiscal(tenant)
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
