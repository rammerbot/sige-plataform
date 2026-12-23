"""
Servicios de dominio de compras.
CA-04: recepción confirmada actualiza inventario.
Spec 10.2 / 10.4 – crédito genera obligación (marca en factura; CxP completa en Fase 6).
"""
from decimal import Decimal
from datetime import date
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError

from apps.purchasing.models import (
    PurchaseOrder,
    PurchaseOrderLine,
    GoodsReceipt,
    GoodsReceiptLine,
    SupplierInvoice,
)
from apps.inventory.models import StockDocument, StockDocumentLine
from apps.inventory.services import InventoryService


class PurchasingService:
    @classmethod
    @transaction.atomic
    def approve_order(cls, order: PurchaseOrder, user=None):
        order = PurchaseOrder.objects.select_for_update().get(pk=order.pk)
        if order.status not in (PurchaseOrder.STATUS_DRAFT, PurchaseOrder.STATUS_PENDING_APPROVAL):
            raise ValidationError("Solo se aprueban órdenes en borrador o pendientes.")
        order.status = PurchaseOrder.STATUS_APPROVED
        order.approved_at = timezone.now()
        if user:
            order.approved_by = user
        order.save(update_fields=["status", "approved_at", "approved_by", "updated_at"])
        return order

    @classmethod
    @transaction.atomic
    def confirm_receipt(cls, receipt: GoodsReceipt, user=None):
        """
        Confirma recepción:
        1. Valida cantidades vs orden.
        2. Actualiza quantity_received en líneas de OC.
        3. Genera StockDocument TYPE_PURCHASE_RECEIPT y aplica kardex (CA-04).
        4. Actualiza estado de la OC (parcial / recibida).
        """
        receipt = GoodsReceipt.objects.select_for_update().select_related(
            "purchase_order", "warehouse", "company"
        ).get(pk=receipt.pk)

        if receipt.status == GoodsReceipt.STATUS_CONFIRMED:
            return receipt
        if receipt.status == GoodsReceipt.STATUS_CANCELLED:
            raise ValidationError("No se puede confirmar una recepción anulada.")

        lines = list(receipt.lines.select_related("product", "purchase_order_line"))
        if not lines:
            raise ValidationError("La recepción no tiene líneas.")

        company = receipt.company
        order = receipt.purchase_order

        # Documento de inventario
        doc = StockDocument.objects.create(
            tenant=company.tenant,
            company=company,
            document_type=StockDocument.TYPE_PURCHASE_RECEIPT,
            number=f"GR-{receipt.number}",
            status=StockDocument.STATUS_DRAFT,
            branch=receipt.warehouse.branch,
            warehouse=receipt.warehouse,
            document_date=receipt.receipt_date or date.today(),
            reason=f"Recepción {receipt.number} / OC {order.number}",
            reference=str(order.id),
            created_by=user,
        )

        for line in lines:
            qty = Decimal(line.quantity_received)
            if qty <= 0:
                continue
            if line.purchase_order_line_id:
                pol = PurchaseOrderLine.objects.select_for_update().get(
                    pk=line.purchase_order_line_id
                )
                pending = pol.quantity - pol.quantity_received
                if qty > pending:
                    raise ValidationError(
                        f"Cantidad recibida ({qty}) supera pendiente ({pending}) "
                        f"para {line.product.sku}."
                    )
                pol.quantity_received = pol.quantity_received + qty
                pol.save(update_fields=["quantity_received", "updated_at"])

            StockDocumentLine.objects.create(
                tenant=company.tenant,
                company=company,
                document=doc,
                product=line.product,
                variant=line.variant,
                quantity=qty,
                unit_cost=Decimal(line.unit_cost),
                notes=line.lot_number or "",
            )

        InventoryService.apply_document(doc, user=user)

        receipt.stock_document = doc
        receipt.status = GoodsReceipt.STATUS_CONFIRMED
        receipt.confirmed_at = timezone.now()
        if user:
            receipt.confirmed_by = user
        receipt.save(
            update_fields=[
                "stock_document", "status", "confirmed_at", "confirmed_by", "updated_at"
            ]
        )

        # Estado de la orden
        cls._refresh_order_status(order)
        return receipt

    @classmethod
    def _refresh_order_status(cls, order: PurchaseOrder):
        order = PurchaseOrder.objects.select_for_update().get(pk=order.pk)
        lines = list(order.lines.all())
        if not lines:
            return
        all_received = all(ln.quantity_received >= ln.quantity for ln in lines)
        any_received = any(ln.quantity_received > 0 for ln in lines)
        if all_received:
            order.status = PurchaseOrder.STATUS_RECEIVED
        elif any_received:
            order.status = PurchaseOrder.STATUS_PARTIAL
        order.save(update_fields=["status", "updated_at"])

    @classmethod
    @transaction.atomic
    def post_supplier_invoice(cls, invoice: SupplierInvoice, user=None):
        """
        Registra factura de proveedor.
        Si es a crédito, marca payment_status=credit (CxP formal en Fase 6).
        Spec 10.4.
        """
        invoice = SupplierInvoice.objects.select_for_update().get(pk=invoice.pk)
        if invoice.status == SupplierInvoice.STATUS_POSTED:
            return invoice
        if invoice.total <= 0:
            raise ValidationError("El total de la factura debe ser mayor a cero.")
        invoice.status = SupplierInvoice.STATUS_POSTED
        if invoice.payment_status == SupplierInvoice.PAYMENT_CASH:
            # Contado: se asume pagada (salida financiera formal en Fase 6)
            invoice.amount_paid = invoice.total
            invoice.payment_status = SupplierInvoice.PAYMENT_CASH
        elif not invoice.payment_status or invoice.payment_status == SupplierInvoice.PAYMENT_PENDING:
            invoice.payment_status = SupplierInvoice.PAYMENT_CREDIT
        invoice.save(
            update_fields=["status", "amount_paid", "payment_status", "updated_at"]
        )
        return invoice
