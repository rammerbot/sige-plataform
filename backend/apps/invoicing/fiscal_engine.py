"""
Motor Fiscal Configurable – Bloque A Punto 5
Preparación para régimen venezolano 2027 (SNAT/2026/00093).

Principios:
- Documentos emitidos son inmutables.
- Correcciones solo vía Nota de Crédito / Nota de Débito.
- Numeración de control y series versionadas.
- Reglas fiscales parametrizables (no hardcodeadas).
"""
from __future__ import annotations

from decimal import Decimal
from django.db import transaction
from apps.invoicing.providers import get_provider
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.db.models import F


class FiscalEngine:
    """Motor de emisión fiscal."""

    DOCUMENT_TYPES = {
        "invoice": "Factura",
        "credit_note": "Nota de Crédito",
        "debit_note": "Nota de Débito",
        "delivery_note": "Nota de Entrega",
        "dispatch_guide": "Guía de Despacho",
        "retention": "Comprobante de Retención",
        "contingency": "Documento de Contingencia",
    }

    @classmethod
    @transaction.atomic
    def issue_document(
        cls,
        company,
        document_type: str,
        series_code: str,
        lines: list,
        customer=None,
        sale=None,
        related_document=None,
        currency: str = "VES",
        exchange_rate: Decimal = Decimal("1"),
        user=None,
        notes: str = "",
        is_contingency: bool = False,
    ):
        """
        Emite un documento fiscal.
        lines: [{"product_id": ..., "description": ..., "quantity": ..., "unit_price": ...,
                 "discount_percent": 0, "tax_rate": 16, "tax_code": "IVA_G"}]
        """
        from apps.invoicing.models import FiscalDocument, FiscalDocumentLine, FiscalSeries
        from apps.taxes.models import TaxRule

        if document_type not in cls.DOCUMENT_TYPES:
            raise ValidationError(f"Tipo de documento no soportado: {document_type}")

        # Obtener serie activa
        series = (
            FiscalSeries.objects.select_for_update()
            .filter(
                company=company,
                code=series_code,
                document_type=document_type,
                is_active=True,
            )
            .first()
        )
        if not series:
            raise ValidationError(
                f"No existe serie activa '{series_code}' para {document_type}."
            )

        # Numeración atómica
        next_number = series.current_number + 1
        if series.max_number and next_number > series.max_number:
            raise ValidationError("La serie ha agotado su numeración.")

        series.current_number = next_number
        series.save(update_fields=["current_number", "updated_at"])

        # Número de control (preparado para régimen 2027)
        control_number = cls._generate_control_number(company, series, next_number)

        # Calcular totales
        subtotal = Decimal("0")
        tax_total = Decimal("0")
        discount_total = Decimal("0")
        line_objs = []

        for idx, line in enumerate(lines):
            qty = Decimal(str(line["quantity"]))
            price = Decimal(str(line["unit_price"]))
            disc_pct = Decimal(str(line.get("discount_percent", 0)))
            tax_rate = Decimal(str(line.get("tax_rate", 0)))

            gross = qty * price
            discount = (gross * disc_pct / Decimal("100")).quantize(Decimal("0.01"))
            net = gross - discount
            tax = (net * tax_rate / Decimal("100")).quantize(Decimal("0.01"))

            subtotal += net
            tax_total += tax
            discount_total += discount

            line_objs.append({
                "line_number": idx + 1,
                "description": line.get("description", ""),
                "quantity": qty,
                "unit_price": price,
                "discount_percent": disc_pct,
                "discount_amount": discount,
                "tax_rate": tax_rate,
                "tax_amount": tax,
                "tax_code": line.get("tax_code", ""),
                "subtotal": net,
                "total": net + tax,
                "product_id": line.get("product_id"),
            })

        total = subtotal + tax_total

        doc = FiscalDocument.objects.create(
            company=company,
            tenant=company.tenant,
            branch=getattr(sale, "branch", None) if sale else None,
            document_type=document_type,
            series=series,
            number=next_number,
            full_number=f"{series.prefix}-{next_number:08d}",
            control_number=control_number,
            customer=customer,
            sale=sale,
            related_document=related_document,
            currency=currency.upper(),
            exchange_rate=exchange_rate,
            subtotal=subtotal,
            discount_total=discount_total,
            tax_total=tax_total,
            total=total,
            status="issued",
            issued_at=timezone.now(),
            issued_by=user,
            notes=notes,
            is_contingency=is_contingency,
            # Snapshot fiscal inmutable
            issuer_name=company.legal_name or company.name,
            issuer_tax_id=company.tax_id or "",
            issuer_address=getattr(company, "fiscal_address", "") or "",
            customer_name=getattr(customer, "name", "") if customer else "Consumidor Final",
            customer_tax_id=getattr(customer, "tax_id", "") if customer else "",
        )

        for lo in line_objs:
            FiscalDocumentLine.objects.create(
                document=doc,
                line_number=lo["line_number"],
                description=lo["description"],
                quantity=lo["quantity"],
                unit_price=lo["unit_price"],
                discount_percent=lo["discount_percent"],
                discount_amount=lo["discount_amount"],
                tax_rate=lo["tax_rate"],
                tax_amount=lo["tax_amount"],
                tax_code=lo["tax_code"],
                subtotal=lo["subtotal"],
                total=lo["total"],
                product_id=lo.get("product_id"),
            )

        # Auditoría
        cls._audit(doc, user, "fiscal.issue")

        # Envío a proveedor digital si está configurado
        try:
            from apps.invoicing.models import EmissionProvider
            provider_model = EmissionProvider.objects.filter(
                company=company, is_default=True, is_active=True
            ).first()
            if provider_model:
                adapter = get_provider(provider_model)
                if adapter:
                    result = adapter.send_document(doc)
                    doc.meta = doc.meta or {}
                    doc.meta["provider_result"] = result
                    if result.get("success"):
                        doc.external_id = result.get("external_id") or ""
                    else:
                        doc.meta["provider_error"] = result.get("error")
                    doc.save(update_fields=["meta", "external_id", "updated_at"])
        except Exception:
            pass  # no bloquear la emisión local

        return doc

    @classmethod
    @transaction.atomic
    def issue_credit_note(cls, original_document, lines, user, reason: str, series_code: str = "NC-A"):
        """Emite Nota de Crédito asociada a un documento original (inmutable)."""
        if original_document.status != "issued":
            raise ValidationError("Solo se puede emitir NC sobre documentos emitidos.")

        return cls.issue_document(
            company=original_document.company,
            document_type="credit_note",
            series_code=series_code,
            lines=lines,
            customer=original_document.customer,
            sale=original_document.sale,
            related_document=original_document,
            currency=original_document.currency,
            exchange_rate=original_document.exchange_rate,
            user=user,
            notes=f"NC por: {reason}",
        )

    @classmethod
    @transaction.atomic
    def issue_debit_note(cls, original_document, lines, user, reason: str, series_code: str = "ND-A"):
        """Emite Nota de Débito asociada a un documento original."""
        if original_document.status != "issued":
            raise ValidationError("Solo se puede emitir ND sobre documentos emitidos.")

        return cls.issue_document(
            company=original_document.company,
            document_type="debit_note",
            series_code=series_code,
            lines=lines,
            customer=original_document.customer,
            sale=original_document.sale,
            related_document=original_document,
            currency=original_document.currency,
            exchange_rate=original_document.exchange_rate,
            user=user,
            notes=f"ND por: {reason}",
        )

    @classmethod
    def _generate_control_number(cls, company, series, number) -> str:
        """
        Genera número de control.
        Preparado para el formato que exija el régimen 2027.
        Actualmente: SERIE-YYYYMMDD-NNNNNNNN + checksum simple.
        """
        from datetime import date
        today = date.today().strftime("%Y%m%d")
        raw = f"{series.prefix}{today}{number:08d}"
        # Checksum simple (módulo 97) – se reemplazará por el algoritmo oficial 2027
        checksum = sum(ord(c) for c in raw) % 97
        return f"{raw}{checksum:02d}"

    @classmethod
    def _audit(cls, document, user, action: str):
        try:
            from apps.audit.models import AuditLog
            AuditLog.objects.create(
                tenant=document.tenant,
                company=document.company,
                user=user,
                action=action,
                entity_type="FiscalDocument",
                entity_id=str(document.id),
                payload={
                    "full_number": document.full_number,
                    "control_number": document.control_number,
                    "document_type": document.document_type,
                    "total": str(document.total),
                    "currency": document.currency,
                },
            )
        except Exception:
            pass
