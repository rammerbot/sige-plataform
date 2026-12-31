"""
Servicios de dominio de compras – Spec §10 / §32.1 / CA-04 / RB-002 / RB-011.

Flujo atómico completo:
  OC → Aprobación → Recepción (inventario) → Factura proveedor → CxP → Pago

Reglas:
  - Una recepción confirmada actualiza inventario de forma atómica.
  - Una factura a crédito genera AccountPayable (sin duplicar).
  - Una factura de contado puede registrar salida financiera inmediata.
  - Los pagos se aplican a la CxP y a la factura sin doble contabilización.
  - Costos adicionales se pueden distribuir al costo unitario de recepción.
"""
import uuid
from decimal import Decimal
from datetime import date, timedelta
from django.db import transaction
from django.db.models import Sum, F
from django.utils import timezone
from django.core.exceptions import ValidationError

from apps.purchasing.models import (
    PurchaseOrder,
    PurchaseOrderLine,
    GoodsReceipt,
    GoodsReceiptLine,
    SupplierInvoice,
    SupplierInvoiceLine,
    PurchaseCostAllocation,
)
from apps.inventory.models import StockDocument, StockDocumentLine
from apps.inventory.services import InventoryService


class PurchasingService:
    """Orquestador del ciclo de compras."""

    # ------------------------------------------------------------------
    # Órdenes de compra
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def approve_order(cls, order: PurchaseOrder, user=None):
        order = PurchaseOrder.objects.select_for_update(of=("self",)).get(pk=order.pk)
        if order.status not in (
            PurchaseOrder.STATUS_DRAFT,
            PurchaseOrder.STATUS_PENDING_APPROVAL,
        ):
            raise ValidationError("Solo se aprueban órdenes en borrador o pendientes.")
        if not order.lines.exists():
            raise ValidationError("La orden no tiene líneas.")
        order.status = PurchaseOrder.STATUS_APPROVED
        order.approved_at = timezone.now()
        if user:
            order.approved_by = user
        order.save(update_fields=["status", "approved_at", "approved_by", "updated_at"])
        return order

    @classmethod
    @transaction.atomic
    def send_order(cls, order: PurchaseOrder, user=None):
        """Marca la OC como enviada al proveedor."""
        order = PurchaseOrder.objects.select_for_update(of=("self",)).get(pk=order.pk)
        if order.status not in (
            PurchaseOrder.STATUS_APPROVED,
            PurchaseOrder.STATUS_SENT,
        ):
            raise ValidationError("Solo se envían órdenes aprobadas.")
        order.status = PurchaseOrder.STATUS_SENT
        order.updated_by = user
        order.save(update_fields=["status", "updated_by", "updated_at"])
        return order

    # ------------------------------------------------------------------
    # Recepción de mercancía (CA-04)
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def confirm_receipt(cls, receipt: GoodsReceipt, user=None, allocate_extra_costs: bool = True):
        """
        Confirma recepción de forma atómica:
          1. Lock recepción + líneas de OC
          2. Valida cantidades vs pendiente
          3. Actualiza quantity_received en OC
          4. Crea StockDocument TYPE_PURCHASE_RECEIPT y aplica kardex
          5. Distribuye costos adicionales (si existen y allocate_extra_costs)
          6. Actualiza estado de la OC (parcial / recibida)
          7. Auditoría

        Idempotente: si ya está confirmada, retorna sin cambios.
        """
        receipt = (
            GoodsReceipt.objects.select_for_update(of=("self",))
            .select_related("purchase_order", "warehouse", "company", "warehouse__branch")
            .get(pk=receipt.pk)
        )

        if receipt.status == GoodsReceipt.STATUS_CONFIRMED:
            return receipt
        if receipt.status == GoodsReceipt.STATUS_CANCELLED:
            raise ValidationError("No se puede confirmar una recepción anulada.")

        lines = list(
            receipt.lines.select_related("product", "variant", "purchase_order_line")
        )
        if not lines:
            raise ValidationError("La recepción no tiene líneas.")

        company = receipt.company
        order = receipt.purchase_order
        if order:
            order = PurchaseOrder.objects.select_for_update(of=("self",)).get(pk=order.pk)

        # Validar y actualizar cantidades pendientes de la OC
        for line in lines:
            qty = Decimal(str(line.quantity_received or 0))
            if qty <= 0:
                continue
            if line.purchase_order_line_id:
                pol = PurchaseOrderLine.objects.select_for_update(of=("self",)).get(
                    pk=line.purchase_order_line_id
                )
                pending = Decimal(str(pol.quantity)) - Decimal(str(pol.quantity_received or 0))
                if qty > pending + Decimal("0.0001"):  # tolerancia mínima
                    raise ValidationError(
                        f"Cantidad recibida ({qty}) supera pendiente ({pending}) "
                        f"para {getattr(line.product, 'sku', line.product_id)}."
                    )
                pol.quantity_received = Decimal(str(pol.quantity_received or 0)) + qty
                pol.save(update_fields=["quantity_received", "updated_at"])

        # Documento de inventario
        branch = None
        if receipt.warehouse_id:
            branch = getattr(receipt.warehouse, "branch", None)

        doc = StockDocument.objects.create(
            tenant=company.tenant,
            company=company,
            document_type=StockDocument.TYPE_PURCHASE_RECEIPT,
            number=f"GR-{receipt.number}",
            status=StockDocument.STATUS_DRAFT,
            branch=branch,
            warehouse=receipt.warehouse,
            document_date=receipt.receipt_date or date.today(),
            reason=f"Recepción {receipt.number}"
            + (f" / OC {order.number}" if order else ""),
            reference=str(order.id) if order else str(receipt.id),
            created_by=user,
        )

        for line in lines:
            qty = Decimal(str(line.quantity_received or 0))
            if qty <= 0:
                continue
            if not getattr(line.product, "is_inventoriable", True):
                continue
            unit_cost = Decimal(str(line.unit_cost or 0))
            StockDocumentLine.objects.create(
                tenant=company.tenant,
                company=company,
                document=doc,
                product=line.product,
                variant=line.variant,
                quantity=qty,
                unit_cost=unit_cost,
                notes=getattr(line, "lot_number", "") or "",
            )

        if doc.lines.exists():
            InventoryService.apply_document(doc, user=user)

        # Distribución de costos adicionales al costo de recepción
        if allocate_extra_costs and order:
            cls._allocate_extra_costs_to_receipt(order, receipt, doc, user=user)

        receipt.stock_document = doc
        receipt.status = GoodsReceipt.STATUS_CONFIRMED
        receipt.confirmed_at = timezone.now()
        if user:
            receipt.confirmed_by = user
        receipt.save(
            update_fields=[
                "stock_document",
                "status",
                "confirmed_at",
                "confirmed_by",
                "updated_at",
            ]
        )

        if order:
            cls._refresh_order_status(order)

        try:
            from apps.audit.services import AuditService
            AuditService.log(
                company=company,
                actor=user,
                action="purchasing.receipt.confirm",
                entity_type="GoodsReceipt",
                entity_id=str(receipt.id),
                message=f"Recepción {receipt.number} confirmada.",
                payload={"number": receipt.number, "order": order.number if order else None},
            )
        except Exception:
            pass

        return receipt

    @classmethod
    def _allocate_extra_costs_to_receipt(cls, order, receipt, stock_document, user=None):
        """
        Distribuye costos adicionales no asignados de la OC al costo unitario
        de las líneas de la recepción (proporcional al valor de línea).
        Spec 10.5.
        """
        extras = list(
            PurchaseCostAllocation.objects.filter(
                purchase_order=order, allocated=False
            )
        )
        if not extras:
            return

        total_extra = sum(Decimal(str(e.amount or 0)) for e in extras)
        if total_extra <= 0:
            return

        lines = list(stock_document.lines.all())
        if not lines:
            return

        line_values = []
        total_value = Decimal("0")
        for ln in lines:
            val = Decimal(str(ln.quantity)) * Decimal(str(ln.unit_cost or 0))
            line_values.append((ln, val))
            total_value += val

        if total_value <= 0:
            # Distribuir por cantidad
            total_qty = sum(Decimal(str(ln.quantity)) for ln, _ in line_values)
            if total_qty <= 0:
                return
            for ln, _ in line_values:
                share = (Decimal(str(ln.quantity)) / total_qty) * total_extra
                new_cost = Decimal(str(ln.unit_cost or 0)) + (
                    share / Decimal(str(ln.quantity))
                ).quantize(Decimal("0.000001"))
                ln.unit_cost = new_cost
                ln.save(update_fields=["unit_cost", "updated_at"])
        else:
            for ln, val in line_values:
                share = (val / total_value) * total_extra
                new_cost = Decimal(str(ln.unit_cost or 0)) + (
                    share / Decimal(str(ln.quantity))
                ).quantize(Decimal("0.000001"))
                ln.unit_cost = new_cost
                ln.save(update_fields=["unit_cost", "updated_at"])

        # Re-aplicar el documento no es viable (ya confirmado); el costo
        # histórico del movimiento ya se registró. Marcamos extras como
        # asignados para no duplicar en futuras recepciones.
        for e in extras:
            e.allocated = True
            e.goods_receipt = receipt
            e.save(update_fields=["allocated", "goods_receipt", "updated_at"])

    @classmethod
    def _refresh_order_status(cls, order: PurchaseOrder):
        order = PurchaseOrder.objects.select_for_update(of=("self",)).get(pk=order.pk)
        lines = list(order.lines.all())
        if not lines:
            return
        all_received = all(
            Decimal(str(ln.quantity_received or 0)) >= Decimal(str(ln.quantity))
            for ln in lines
        )
        any_received = any(
            Decimal(str(ln.quantity_received or 0)) > 0 for ln in lines
        )
        if all_received:
            order.status = PurchaseOrder.STATUS_RECEIVED
        elif any_received:
            order.status = PurchaseOrder.STATUS_PARTIAL
        order.save(update_fields=["status", "updated_at"])

    # ------------------------------------------------------------------
    # Factura de proveedor → CxP (Spec 10.3 / 10.4 / CA-04)
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def post_supplier_invoice(
        cls,
        invoice: SupplierInvoice,
        user=None,
        branch=None,
        credit_days: int = 0,
        financial_account=None,
        create_payable: bool = True,
    ):
        """
        Registra (posta) una factura de proveedor de forma atómica.

        - Contado (PAYMENT_CASH): marca como pagada y, si se indica
          financial_account, registra salida en tesorería.
        - Crédito / pendiente: genera AccountPayable vía PayableService
          (sin duplicar si ya existe).
        - Idempotente: si ya está POSTED, retorna.
        """
        invoice = (
            SupplierInvoice.objects.select_for_update(of=("self",))
            .select_related("supplier", "company", "purchase_order", "goods_receipt")
            .get(pk=invoice.pk)
        )

        if invoice.status == SupplierInvoice.STATUS_POSTED:
            return invoice
        if invoice.status == SupplierInvoice.STATUS_CANCELLED:
            raise ValidationError("No se puede registrar una factura anulada.")

        total = Decimal(str(invoice.total or 0))
        if total <= 0:
            raise ValidationError("El total de la factura debe ser mayor a cero.")

        # Recalcular balance
        amount_paid = Decimal(str(invoice.amount_paid or 0))
        balance = total - amount_paid

        payment_status = invoice.payment_status or SupplierInvoice.PAYMENT_PENDING

        if payment_status == SupplierInvoice.PAYMENT_CASH or (
            payment_status == SupplierInvoice.PAYMENT_PENDING and balance <= 0
        ):
            # Contado: se considera pagada
            invoice.amount_paid = total
            invoice.payment_status = SupplierInvoice.PAYMENT_CASH
            invoice.status = SupplierInvoice.STATUS_POSTED
            invoice.save(
                update_fields=[
                    "amount_paid",
                    "payment_status",
                    "status",
                    "updated_at",
                ]
            )
            # Salida financiera inmediata si hay cuenta
            if financial_account:
                try:
                    from apps.treasury.services import TreasuryService
                    from apps.treasury.models import FinancialMovement
                    TreasuryService.post_movement(
                        account=financial_account,
                        movement_type=FinancialMovement.MovementType.PAYMENT,
                        amount=total,
                        movement_date=invoice.issue_date or date.today(),
                        currency=invoice.currency,
                        exchange_rate=getattr(invoice, "exchange_rate", None),
                        reference=invoice.number,
                        notes=f"Pago contado factura {invoice.number}",
                        user=user,
                    )
                except Exception:
                    pass
        else:
            # Crédito / parcial / pendiente con saldo
            invoice.payment_status = (
                SupplierInvoice.PAYMENT_CREDIT
                if payment_status in (
                    SupplierInvoice.PAYMENT_PENDING,
                    SupplierInvoice.PAYMENT_CREDIT,
                )
                else payment_status
            )
            invoice.status = SupplierInvoice.STATUS_POSTED
            invoice.save(
                update_fields=["payment_status", "status", "updated_at"]
            )

            if create_payable and balance > 0:
                from apps.payables.services import PayableService
                from apps.payables.models import AccountPayable

                existing = AccountPayable.objects.filter(
                    supplier_invoice=invoice
                ).first()
                if not existing:
                    days = credit_days
                    if not days and invoice.due_date and invoice.issue_date:
                        days = max((invoice.due_date - invoice.issue_date).days, 0)
                    PayableService.create_from_invoice(
                        invoice,
                        user=user,
                        branch=branch
                        or (invoice.purchase_order.branch if invoice.purchase_order_id else None),
                        credit_days=days,
                    )

        try:
            from apps.audit.services import AuditService
            AuditService.log(
                company=invoice.company,
                actor=user,
                action="purchasing.invoice.post",
                entity_type="SupplierInvoice",
                entity_id=str(invoice.id),
                message=f"Factura proveedor {invoice.number} registrada. "
                f"Estado pago={invoice.payment_status}",
                payload={
                    "number": invoice.number,
                    "total": str(invoice.total),
                    "payment_status": invoice.payment_status,
                },
            )
        except Exception:
            pass

        return invoice

    # ------------------------------------------------------------------
    # Pago de factura / CxP
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def register_invoice_payment(
        cls,
        invoice: SupplierInvoice,
        amount,
        *,
        financial_account=None,
        payment_date=None,
        currency=None,
        exchange_rate=None,
        reference="",
        notes="",
        user=None,
    ):
        """
        Registra un pago (parcial o total) sobre una factura de proveedor.

        - Actualiza amount_paid / payment_status de la factura.
        - Aplica el abono a la AccountPayable vinculada (si existe).
        - Registra movimiento de tesorería si se indica financial_account.
        - Evita doble contabilización (una sola salida financiera).
        """
        invoice = SupplierInvoice.objects.select_for_update(of=("self",)).get(pk=invoice.pk)

        if invoice.status != SupplierInvoice.STATUS_POSTED:
            raise ValidationError(
                "Solo se registran pagos sobre facturas registradas (posted)."
            )

        amount = Decimal(str(amount))
        if amount <= 0:
            raise ValidationError("El monto del pago debe ser mayor que cero.")

        total = Decimal(str(invoice.total or 0))
        already_paid = Decimal(str(invoice.amount_paid or 0))
        remaining = total - already_paid
        if amount > remaining + Decimal("0.0001"):
            raise ValidationError(
                f"El pago ({amount}) supera el saldo pendiente ({remaining})."
            )

        applied_to_invoice = min(amount, remaining)
        invoice.amount_paid = already_paid + applied_to_invoice

        if invoice.amount_paid >= total:
            invoice.payment_status = SupplierInvoice.PAYMENT_CASH  # liquidada
        else:
            invoice.payment_status = SupplierInvoice.PAYMENT_PARTIAL
        invoice.save(
            update_fields=["amount_paid", "payment_status", "updated_at"]
        )

        # Aplicar a CxP si existe
        payable_payment = None
        try:
            from apps.payables.models import AccountPayable
            from apps.payables.services import PayableService

            payable = (
                AccountPayable.objects.select_for_update(of=("self",))
                .filter(supplier_invoice=invoice)
                .exclude(
                    status__in=[
                        AccountPayable.Status.PAID,
                        AccountPayable.Status.CANCELLED,
                    ]
                )
                .first()
            )
            if payable and payable.balance > 0:
                # apply_payment ya registra el movimiento de tesorería si
                # se pasa financial_account → no duplicar abajo
                payable_payment = PayableService.apply_payment(
                    payable=payable,
                    amount=min(amount, payable.balance),
                    payment_date=payment_date,
                    currency=currency or invoice.currency,
                    exchange_rate=exchange_rate,
                    financial_account=financial_account,
                    reference=reference or invoice.number,
                    notes=notes or f"Pago factura {invoice.number}",
                    user=user,
                )
                financial_account = None  # ya se usó en apply_payment
        except Exception:
            pass

        # Si no hubo CxP (factura de contado residual o sin payable),
        # registrar salida de tesorería directamente
        if financial_account:
            try:
                from apps.treasury.services import TreasuryService
                from apps.treasury.models import FinancialMovement

                TreasuryService.post_movement(
                    account=financial_account,
                    movement_type=FinancialMovement.MovementType.PAYMENT,
                    amount=amount,
                    movement_date=payment_date or date.today(),
                    currency=currency or invoice.currency,
                    exchange_rate=exchange_rate,
                    reference=reference or invoice.number,
                    notes=notes or f"Pago factura {invoice.number}",
                    user=user,
                )
            except Exception:
                pass

        try:
            from apps.audit.services import AuditService
            AuditService.log(
                company=invoice.company,
                actor=user,
                action="purchasing.invoice.payment",
                entity_type="SupplierInvoice",
                entity_id=str(invoice.id),
                message=f"Pago {amount} sobre factura {invoice.number}",
                payload={
                    "amount": str(amount),
                    "amount_paid": str(invoice.amount_paid),
                    "payment_status": invoice.payment_status,
                },
            )
        except Exception:
            pass

        return invoice, payable_payment

    # ------------------------------------------------------------------
    # Anulación de recepción (reversa de inventario)
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def void_receipt(cls, receipt: GoodsReceipt, reason: str, user=None):
        """
        Anula una recepción confirmada:
          - Genera documento de salida inverso (devolución a proveedor)
          - Revierte quantity_received en la OC
          - Conserva el documento original (RB-005 / RB-006)
        """
        receipt = GoodsReceipt.objects.select_for_update(of=("self",)).get(pk=receipt.pk)

        if receipt.status != GoodsReceipt.STATUS_CONFIRMED:
            raise ValidationError("Solo se anulan recepciones confirmadas.")

        company = receipt.company
        order = receipt.purchase_order

        # Reverso de inventario
        branch = getattr(receipt.warehouse, "branch", None) if receipt.warehouse_id else None
        doc = StockDocument.objects.create(
            tenant=company.tenant,
            company=company,
            document_type=StockDocument.TYPE_RETURN_SUPPLIER
            if hasattr(StockDocument, "TYPE_RETURN_SUPPLIER")
            else StockDocument.TYPE_OTHER,
            number=f"ANR-{uuid.uuid4().hex[:12]}",
            status=StockDocument.STATUS_DRAFT,
            branch=branch,
            warehouse=receipt.warehouse,
            document_date=date.today(),
            reason=f"Anulación recepción {receipt.number}: {reason}",
            reference=str(receipt.id),
            created_by=user,
        )

        for line in receipt.lines.select_related("product", "variant"):
            qty = Decimal(str(line.quantity_received or 0))
            if qty <= 0:
                continue
            if not getattr(line.product, "is_inventoriable", True):
                continue
            StockDocumentLine.objects.create(
                tenant=company.tenant,
                company=company,
                document=doc,
                product=line.product,
                variant=line.variant,
                quantity=qty,
                unit_cost=Decimal(str(line.unit_cost or 0)),
            )
            if line.purchase_order_line_id:
                pol = PurchaseOrderLine.objects.select_for_update(of=("self",)).get(
                    pk=line.purchase_order_line_id
                )
                pol.quantity_received = max(
                    Decimal(str(pol.quantity_received or 0)) - qty,
                    Decimal("0"),
                )
                pol.save(update_fields=["quantity_received", "updated_at"])

        if doc.lines.exists():
            InventoryService.apply_document(doc, user=user)

        receipt.status = GoodsReceipt.STATUS_CANCELLED
        receipt.notes = (receipt.notes or "") + f"\n[ANULADA] {reason}"
        receipt.updated_by = user
        receipt.save(update_fields=["status", "notes", "updated_by", "updated_at"])

        if order:
            cls._refresh_order_status(order)

        try:
            from apps.audit.services import AuditService
            AuditService.log(
                company=company,
                actor=user,
                action="purchasing.receipt.void",
                entity_type="GoodsReceipt",
                entity_id=str(receipt.id),
                message=f"Recepción {receipt.number} anulada. Motivo: {reason}",
            )
        except Exception:
            pass

        return receipt

    # ------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def close_order(cls, order: PurchaseOrder, user=None):
        """Cierra una OC recibida o parcial (no admite más recepciones)."""
        order = PurchaseOrder.objects.select_for_update(of=("self",)).get(pk=order.pk)
        if order.status not in (
            PurchaseOrder.STATUS_RECEIVED,
            PurchaseOrder.STATUS_PARTIAL,
            PurchaseOrder.STATUS_SENT,
            PurchaseOrder.STATUS_APPROVED,
        ):
            raise ValidationError("Estado de orden no permite cierre.")
        order.status = PurchaseOrder.STATUS_CLOSED
        order.updated_by = user
        order.save(update_fields=["status", "updated_by", "updated_at"])
        return order

    # ------------------------------------------------------------------
    # Registro integral de factura de compra (stock + CxP + documento)
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def register_purchase_invoice(cls, company, user, data: dict):
        """
        Crea de forma atómica:
          1. Orden de compra (aprobada)
          2. Recepción confirmada → kardex / stock
          3. Factura de proveedor con líneas e IVA
          4. Posteo → cuenta por pagar (si es crédito/pendiente)

        data keys:
          supplier_id, number, control_number, issue_date, due_date,
          branch_id, warehouse_id, currency, exchange_rate,
          payment_status (credit|cash|pending), notes,
          lines: [{product_id, quantity, unit_cost, tax_rate, description?}]
        """
        from apps.suppliers.models import Supplier
        from apps.warehouses.models import Warehouse
        from apps.branches.models import Branch
        from apps.catalog.models import Product

        supplier_id = data.get("supplier_id") or data.get("supplier")
        warehouse_id = data.get("warehouse_id") or data.get("warehouse")
        branch_id = data.get("branch_id") or data.get("branch")
        number = (data.get("number") or "").strip()
        control_number = (data.get("control_number") or "").strip()
        lines_data = data.get("lines") or []

        if not supplier_id:
            raise ValidationError({"supplier": "Proveedor obligatorio."})
        if not warehouse_id:
            raise ValidationError({"warehouse": "Almacén obligatorio."})
        if not number:
            raise ValidationError({"number": "Número de factura obligatorio."})
        if not lines_data:
            raise ValidationError({"lines": "Debe incluir al menos una línea."})

        supplier = Supplier.objects.get(pk=supplier_id, company=company)
        warehouse = Warehouse.objects.select_related("branch").get(
            pk=warehouse_id, company=company
        )
        if branch_id:
            branch = Branch.objects.get(pk=branch_id, company=company)
        else:
            branch = warehouse.branch

        issue_date = data.get("issue_date") or timezone.localdate()
        if isinstance(issue_date, str):
            from datetime import date as date_cls
            issue_date = date_cls.fromisoformat(issue_date[:10])

        due_date = data.get("due_date")
        if isinstance(due_date, str) and due_date:
            from datetime import date as date_cls
            due_date = date_cls.fromisoformat(due_date[:10])
        elif not due_date:
            due_date = issue_date + timedelta(days=int(data.get("credit_days") or 0))

        currency = (data.get("currency") or "USD").upper()[:3]
        exchange_rate = Decimal(str(data.get("exchange_rate") or "1"))
        if exchange_rate <= 0:
            exchange_rate = Decimal("1")

        payment_status = data.get("payment_status") or SupplierInvoice.PAYMENT_PENDING
        if payment_status not in (
            SupplierInvoice.PAYMENT_CASH,
            SupplierInvoice.PAYMENT_CREDIT,
            SupplierInvoice.PAYMENT_PENDING,
            SupplierInvoice.PAYMENT_PARTIAL,
        ):
            payment_status = SupplierInvoice.PAYMENT_PENDING

        # Duplicado factura proveedor
        if SupplierInvoice.objects.filter(
            company=company, supplier=supplier, number=number, is_active=True
        ).exists():
            raise ValidationError(
                {"number": f"Ya existe la factura {number} para este proveedor."}
            )

        # --- Totales ---
        subtotal = Decimal("0")
        tax_total = Decimal("0")
        parsed_lines = []
        for raw in lines_data:
            product_id = raw.get("product_id") or raw.get("product")
            if not product_id:
                raise ValidationError({"lines": "Cada línea requiere producto."})
            product = Product.objects.get(pk=product_id, company=company)
            qty = Decimal(str(raw.get("quantity") or 0))
            cost = Decimal(str(raw.get("unit_cost") or 0))
            rate = Decimal(str(raw.get("tax_rate") if raw.get("tax_rate") is not None else product.tax_rate or 16))
            if qty <= 0:
                raise ValidationError({"lines": f"Cantidad inválida para {product.sku}."})
            if cost < 0:
                raise ValidationError({"lines": f"Costo inválido para {product.sku}."})
            line_sub = (qty * cost).quantize(Decimal("0.000001"))
            line_tax = (line_sub * rate / Decimal("100")).quantize(Decimal("0.000001"))
            subtotal += line_sub
            tax_total += line_tax
            parsed_lines.append(
                {
                    "product": product,
                    "quantity": qty,
                    "unit_cost": cost,
                    "tax_rate": rate,
                    "line_subtotal": line_sub,
                    "tax_amount": line_tax,
                    "line_total": line_sub + line_tax,
                    "description": (raw.get("description") or product.name or "")[:255],
                }
            )

        total = subtotal + tax_total
        notes = (data.get("notes") or "").strip()

        # 1) OC
        po = PurchaseOrder.objects.create(
            tenant=company.tenant,
            company=company,
            number=f"OC-{uuid.uuid4().hex[:10].upper()}",
            status=PurchaseOrder.STATUS_APPROVED,
            branch=branch,
            warehouse=warehouse,
            supplier=supplier,
            order_date=issue_date,
            currency=currency,
            exchange_rate=exchange_rate,
            notes=f"Generada desde factura {number}" + (f" / {notes}" if notes else ""),
            requested_by=user,
            created_by=user,
            subtotal=subtotal,
            tax_total=tax_total,
            total=total,
        )
        po_lines = []
        for pl in parsed_lines:
            pol = PurchaseOrderLine.objects.create(
                tenant=company.tenant,
                company=company,
                purchase_order=po,
                product=pl["product"],
                description=pl["description"],
                quantity=pl["quantity"],
                unit_cost=pl["unit_cost"],
                tax_rate=pl["tax_rate"],
            )
            po_lines.append(pol)

        # 2) Recepción
        gr = GoodsReceipt.objects.create(
            tenant=company.tenant,
            company=company,
            number=f"GR-{uuid.uuid4().hex[:10].upper()}",
            status=GoodsReceipt.STATUS_DRAFT,
            purchase_order=po,
            warehouse=warehouse,
            receipt_date=issue_date,
            notes=f"Recepción automática factura {number}",
            created_by=user,
        )
        for pol, pl in zip(po_lines, parsed_lines):
            GoodsReceiptLine.objects.create(
                tenant=company.tenant,
                company=company,
                receipt=gr,
                purchase_order_line=pol,
                product=pl["product"],
                quantity_ordered=pl["quantity"],
                quantity_received=pl["quantity"],
                quantity_rejected=Decimal("0"),
                unit_cost=pl["unit_cost"],
            )

        cls.confirm_receipt(gr, user=user)

        # 3) Factura
        inv = SupplierInvoice.objects.create(
            tenant=company.tenant,
            company=company,
            number=number,
            control_number=control_number,
            supplier=supplier,
            purchase_order=po,
            goods_receipt=gr,
            status=SupplierInvoice.STATUS_DRAFT,
            payment_status=payment_status,
            issue_date=issue_date,
            due_date=due_date,
            currency=currency,
            exchange_rate=exchange_rate,
            subtotal=subtotal,
            tax_total=tax_total,
            discount_total=Decimal("0"),
            total=total,
            notes=notes,
            created_by=user,
        )
        for pl in parsed_lines:
            SupplierInvoiceLine.objects.create(
                tenant=company.tenant,
                company=company,
                invoice=inv,
                product=pl["product"],
                description=pl["description"],
                quantity=pl["quantity"],
                unit_cost=pl["unit_cost"],
                tax_rate=pl["tax_rate"],
                line_subtotal=pl["line_subtotal"],
                tax_amount=pl["tax_amount"],
                line_total=pl["line_total"],
                created_by=user,
            )

        # 4) Posteo + CxP
        branch_for_ap = branch
        inv = cls.post_supplier_invoice(
            inv,
            user=user,
            branch=branch_for_ap,
            credit_days=int(data.get("credit_days") or 0),
            create_payable=payment_status != SupplierInvoice.PAYMENT_CASH,
        )

        return {
            "invoice": inv,
            "purchase_order": po,
            "goods_receipt": gr,
        }

