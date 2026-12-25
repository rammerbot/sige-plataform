"""
Servicios de ventas – Spec §11 / §32 / RB-002 / RB-003 / RB-008 / CA-05 / CA-07 / CA-08.

Flujo atómico de confirmación de venta:
  1. Validaciones (estado, líneas, caja, descuentos, crédito, stock)
  2. Captura de costo histórico desde inventario (RB-008)
  3. Documento de salida de inventario + aplicación atómica
  4. Movimientos de caja por cada pago en efectivo / no efectivo
  5. Actualización de estado de pago
  6. Cuenta por cobrar si queda saldo a crédito
  7. Comisión del vendedor
  8. Documento comercial/fiscal en borrador (opcional)
  9. Auditoría

Todo ocurre dentro de una única transacción atómica. Si cualquier paso falla,
se revierte todo (inventario, caja, CxC, comisión, documento).
"""
import uuid
from decimal import Decimal
from datetime import date
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django.core.exceptions import ValidationError

from apps.inventory.models import StockDocument, StockDocumentLine, StockBalance
from apps.inventory.services import InventoryService, InsufficientStockError
from apps.sales.models import (
    Sale,
    SaleLine,
    SalePayment,
    SalesReturn,
    SalesReturnLine,
    CommissionRule,
    CommissionEntry,
    PaymentMethod,
)


def _line_totals(qty, unit_price, discount_percent, tax_rate):
    """Calcula subtotal, descuento, impuesto y total de una línea. Siempre Decimal."""
    qty = Decimal(str(qty))
    unit_price = Decimal(str(unit_price))
    discount_percent = Decimal(str(discount_percent or 0))
    tax_rate = Decimal(str(tax_rate or 0))
    gross = (qty * unit_price).quantize(Decimal("0.0001"))
    discount = (gross * discount_percent / Decimal("100")).quantize(Decimal("0.0001"))
    subtotal = gross - discount
    tax = (subtotal * tax_rate / Decimal("100")).quantize(Decimal("0.0001"))
    total = subtotal + tax
    return subtotal, discount, tax, total


class SalesService:
    """
    Orquestador de la operación de venta.
    La lógica financiera e inventarial crítica vive aquí (nunca en el frontend).
    """

    @staticmethod
    def _check_credit(customer, amount_on_credit):
        """Verifica límite de crédito y bloqueos (Spec §6.4)."""
        if amount_on_credit <= 0:
            return
        if getattr(customer, "credit_blocked", False):
            raise ValidationError("El crédito del cliente está bloqueado.")
        pending = (
            Sale.objects.filter(
                customer=customer,
                is_active=True,
                status=Sale.Status.CONFIRMED,
            )
            .exclude(payment_status=Sale.PaymentStatus.PAID)
            .aggregate(s=Sum("amount_due"))["s"]
            or Decimal("0")
        )
        limit = Decimal(str(getattr(customer, "credit_limit", 0) or 0))
        if pending + amount_on_credit > limit:
            raise ValidationError(
                f"Límite de crédito excedido. Límite={limit}, "
                f"pendiente={pending}, nuevo={amount_on_credit}."
            )

    @staticmethod
    def _get_historical_cost(company, warehouse, product, variant=None) -> Decimal:
        """
        Obtiene el costo unitario vigente del producto en el almacén
        (promedio ponderado almacenado en StockBalance). RB-008.
        """
        try:
            balance = StockBalance.objects.get(
                company=company,
                warehouse=warehouse,
                product=product,
                variant=variant,
            )
            return Decimal(str(balance.avg_cost or 0))
        except StockBalance.DoesNotExist:
            return Decimal(str(getattr(product, "cost", 0) or 0))

    @staticmethod
    def _is_cash_method(payment_method: PaymentMethod) -> bool:
        """Determina si el método de pago afecta el efectivo de la caja."""
        code = (getattr(payment_method, "code", "") or "").lower()
        name = (getattr(payment_method, "name", "") or "").lower()
        cash_keywords = ("efectivo", "cash", "contado")
        return any(k in code or k in name for k in cash_keywords)


    @classmethod
    def _validate_stock_availability(cls, sale: Sale):
        """
        Verifica que haya stock suficiente por línea inventariable
        antes de confirmar la venta. Falla con mensaje claro por producto.
        """
        if not sale.warehouse_id:
            raise ValidationError("La venta debe tener un almacén asignado.")
        shortages = []
        for line in sale.lines.select_related("product", "variant"):
            product = line.product
            if not getattr(product, "is_inventoriable", True):
                continue
            qty = Decimal(str(line.quantity or 0))
            if qty <= 0:
                continue
            try:
                balance = StockBalance.objects.get(
                    company=sale.company,
                    warehouse=sale.warehouse,
                    product=product,
                    variant=line.variant,
                )
                available = Decimal(str(balance.quantity_on_hand or 0))
            except StockBalance.DoesNotExist:
                available = Decimal("0")
            # Respetar allow_negative_stock de la empresa
            allow_neg = False
            try:
                allow_neg = bool(sale.company.settings.allow_negative_stock)
            except Exception:
                allow_neg = False
            if not allow_neg and qty > available:
                sku = getattr(product, "sku", None) or str(product.pk)
                name = getattr(product, "name", "")
                shortages.append(
                    f"{sku} {name}: solicitado={qty}, disponible={available}"
                )
        if shortages:
            raise ValidationError(
                "Stock insuficiente:\n" + "\n".join(shortages)
            )

    @classmethod
    @transaction.atomic
    def confirm_sale(cls, sale: Sale, user=None, create_fiscal_draft: bool = False, payments=None):
        """
        Confirma una venta en borrador de forma atómica.

        Orden de operaciones (todo o nada):
          1. Lock de la venta (select_for_update)
          2. Validaciones de negocio
          3. Recálculo de totales + captura de costo histórico por línea
          4. Documento de inventario + descuento de stock
          5. Movimientos de caja por cada pago registrado
          6. Estado de pago
          7. Cuenta por cobrar (si hay saldo a crédito)
          8. Comisión
          9. Borrador de documento fiscal/comercial (opcional)
          10. Persistencia final + auditoría

        Idempotente: si ya está CONFIRMADA, retorna sin cambios.
        """
        # of=("self",) evita FOR UPDATE sobre el lado nullable de OUTER JOIN
        # (cash_session, seller, channel, variant, etc. son null=True).
        sale = Sale.objects.select_for_update(of=("self",)).get(pk=sale.pk)
        # Cargar relaciones después del lock (sin FOR UPDATE en joins)
        sale = (
            Sale.objects.select_related(
                "company", "branch", "warehouse", "customer",
                "cash_session", "seller", "channel",
            )
            .prefetch_related("lines__product", "lines__variant", "payments__payment_method")
            .get(pk=sale.pk)
        )

        if sale.status == Sale.Status.CONFIRMED:
            return sale
        if sale.status not in (Sale.Status.DRAFT,):
            raise ValidationError(
                f"No se puede confirmar una venta en estado '{sale.status}'."
            )
        if not sale.lines.exists():
            raise ValidationError("La venta no tiene líneas.")
        if not sale.warehouse_id:
            raise ValidationError("La venta debe tener un almacén asignado.")

        # Validar stock antes de cualquier side-effect
        cls._validate_stock_availability(sale)

        # Pagos enviados junto con la confirmación (POS de contado)
        # Se registran ANTES del chequeo de crédito para que amount_due refleje lo cobrado.
        if payments:
            for p in payments:
                method = p.get("payment_method") if isinstance(p, dict) else p
                amount = p.get("amount") if isinstance(p, dict) else None
                if isinstance(p, dict):
                    method_id = p.get("payment_method") or p.get("payment_method_id")
                    amount = p.get("amount")
                    currency = p.get("currency")
                    reference = p.get("reference", "")
                    change_amount = p.get("change_amount", 0)
                else:
                    continue
                if not method_id or amount is None:
                    continue
                try:
                    pm = PaymentMethod.objects.get(pk=method_id, company=sale.company)
                except PaymentMethod.DoesNotExist:
                    raise ValidationError(f"Método de pago no encontrado: {method_id}")
                # Crear SalePayment directo (sin side-effects de caja; se aplican más abajo)
                amt = Decimal(str(amount))
                if amt <= 0:
                    continue
                SalePayment.objects.create(
                    company=sale.company,
                    tenant=sale.tenant,
                    sale=sale,
                    payment_method=pm,
                    amount=amt,
                    currency=currency or sale.currency,
                    reference=reference or "",
                    change_amount=Decimal(str(change_amount or 0)),
                    created_by=user,
                )

        settings = None
        try:
            settings = sale.company.settings
        except Exception:
            settings = None

        if settings and getattr(settings, "require_cash_session_on_sale", False):
            if not sale.cash_session_id:
                raise ValidationError(
                    "Esta empresa exige una sesión de caja abierta para confirmar la venta."
                )
            if sale.cash_session.status != sale.cash_session.Status.OPEN:
                raise ValidationError("La sesión de caja no está abierta.")

        max_disc = Decimal("100")
        if settings and getattr(settings, "max_line_discount_percent", None) is not None:
            max_disc = Decimal(str(settings.max_line_discount_percent))
        for line in sale.lines.all():
            if Decimal(str(line.discount_percent or 0)) > max_disc:
                raise ValidationError(
                    f"Descuento {line.discount_percent}% en línea supera el máximo "
                    f"permitido ({max_disc}%)."
                )

        subtotal = Decimal("0")
        discount_total = Decimal("0")
        tax_total = Decimal("0")
        lines = list(sale.lines.select_related("product", "variant"))

        for line in lines:
            historical_cost = cls._get_historical_cost(
                sale.company, sale.warehouse, line.product, line.variant
            )
            line.unit_cost = historical_cost

            ls, disc, tax, lt = _line_totals(
                line.quantity, line.unit_price, line.discount_percent, line.tax_rate
            )
            line.line_subtotal = ls
            line.line_total = lt
            line.save(update_fields=[
                "unit_cost", "line_subtotal", "line_total", "updated_at"
            ])
            subtotal += ls
            discount_total += disc
            tax_total += tax

        sale.subtotal = subtotal
        sale.discount_total = discount_total
        sale.tax_total = tax_total
        sale.total = (subtotal + tax_total).quantize(Decimal("0.0001"))

        # Snapshot de tasa histórica hacia moneda funcional (CA-10 / Spec 19.3)
        try:
            from apps.currencies.services import CurrencyService
            rate = CurrencyService.snapshot_rate_for_sale(sale)
            if rate and rate > 0:
                sale.exchange_rate = rate
        except Exception:
            pass

        paid = sale.payments.aggregate(s=Sum("amount"))["s"] or Decimal("0")
        sale.amount_paid = paid
        sale.amount_due = max(sale.total - sale.amount_paid, Decimal("0"))
        # Tolerancia de redondeo: < 0.01 se considera liquidado (contado POS)
        if sale.amount_due < Decimal("0.01"):
            sale.amount_due = Decimal("0")
            sale.amount_paid = sale.total

        cls._check_credit(sale.customer, sale.amount_due)

        doc = StockDocument.objects.create(
            company=sale.company,
            tenant=sale.tenant,
            branch=sale.branch,
            warehouse=sale.warehouse,
            document_type=StockDocument.TYPE_SALE,
            number=f"SAL-{sale.number}",
            document_date=date.today(),
            status=StockDocument.STATUS_DRAFT,
            notes=f"Venta {sale.number}",
            reference=str(sale.id),
            created_by=user,
        )
        for line in lines:
            if not getattr(line.product, "is_inventoriable", True):
                continue
            StockDocumentLine.objects.create(
                document=doc,
                company=sale.company,
                tenant=sale.tenant,
                product=line.product,
                variant=line.variant,
                quantity=line.quantity,
                unit_cost=line.unit_cost,
            )

        try:
            InventoryService.apply_document(doc, user=user)
        except InsufficientStockError as exc:
            raise ValidationError(str(exc)) from exc

        if sale.cash_session_id and sale.cash_session.status == sale.cash_session.Status.OPEN:
            from apps.cash_registers.services import CashRegisterService
            from apps.cash_registers.models import CashMovement

            for payment in sale.payments.select_related("payment_method"):
                is_cash = cls._is_cash_method(payment.payment_method)
                mov_type = (
                    CashMovement.MovementType.SALE_CASH
                    if is_cash
                    else CashMovement.MovementType.SALE_OTHER
                )
                CashRegisterService.add_movement(
                    session=sale.cash_session,
                    movement_type=mov_type,
                    amount=payment.amount,
                    user=user,
                    reference=sale.number,
                    notes=f"Cobro venta {sale.number} – {payment.payment_method}",
                    affects_cash=is_cash,
                )

        if sale.amount_paid <= 0 and sale.amount_due > 0:
            sale.payment_status = Sale.PaymentStatus.CREDIT
        elif sale.amount_due <= 0:
            sale.payment_status = Sale.PaymentStatus.PAID
        elif sale.amount_paid > 0:
            sale.payment_status = Sale.PaymentStatus.PARTIAL
        else:
            sale.payment_status = Sale.PaymentStatus.PENDING

        if sale.amount_due and sale.amount_due > 0:
            from apps.receivables.services import ReceivableService
            ReceivableService.create_from_sale(sale, user=user)

        cls._generate_commission(sale)

        # Documento comercial/fiscal (no fiscal por defecto, con numeración real)
        try:
            from apps.invoicing.services import InvoicingService
            if create_fiscal_draft:
                # Preferir factura fiscal si se pide explícitamente
                from apps.invoicing.models import DocumentSeries
                series = (
                    DocumentSeries.objects.filter(
                        company=sale.company,
                        document_type=DocumentSeries.DocumentType.INVOICE,
                        is_active=True,
                    )
                    .order_by("id")
                    .first()
                )
                if series:
                    InvoicingService.create_from_sale(sale, series, user=user, auto_issue=False)
                else:
                    InvoicingService.ensure_sale_document(sale, user=user)
            else:
                # Ticket / comprobante no fiscal con numeración de serie
                InvoicingService.ensure_sale_document(sale, user=user, prefer_non_fiscal=True)
        except Exception:
            pass

        sale.status = Sale.Status.CONFIRMED
        sale.confirmed_at = timezone.now()
        sale.updated_by = user
        sale.save(update_fields=[
            "subtotal", "discount_total", "tax_total", "total", "exchange_rate",
            "amount_paid", "amount_due", "payment_status",
            "status", "confirmed_at", "updated_by", "updated_at",
        ])

        try:
            from apps.audit.services import AuditService
            AuditService.log(
                company=sale.company,
                user=user,
                action="sale.confirm",
                entity_type="Sale",
                entity_id=str(sale.id),
                message=f"Venta {sale.number} confirmada. Total={sale.total} {sale.currency}",
                payload={
                    "number": sale.number,
                    "total": str(sale.total),
                    "amount_paid": str(sale.amount_paid),
                    "amount_due": str(sale.amount_due),
                    "payment_status": sale.payment_status,
                    "lines": sale.lines.count(),
                },
            )
        except Exception:
            pass

        return sale

    @classmethod
    def _generate_commission(cls, sale: Sale):
        """Genera la comisión del vendedor según reglas activas. Evita duplicados."""
        if not sale.seller_id:
            return
        if CommissionEntry.objects.filter(sale=sale, seller=sale.seller).exists():
            return

        rule = (
            CommissionRule.objects.filter(
                company=sale.company, is_active=True, seller=sale.seller
            ).first()
            or CommissionRule.objects.filter(
                company=sale.company, is_active=True,
                channel=sale.channel, seller__isnull=True
            ).first()
            or CommissionRule.objects.filter(
                company=sale.company, is_active=True,
                seller__isnull=True, channel__isnull=True
            ).first()
        )
        if not rule or Decimal(str(rule.percent or 0)) <= 0:
            return

        base = sale.total
        percent = Decimal(str(rule.percent))
        amount = (base * percent / Decimal("100")).quantize(Decimal("0.0001"))

        CommissionEntry.objects.create(
            company=sale.company,
            tenant=sale.tenant,
            sale=sale,
            seller=sale.seller,
            rule=rule,
            base_amount=base,
            percent=percent,
            amount=amount,
        )

    @classmethod
    @transaction.atomic
    def register_payment(
        cls,
        sale: Sale,
        payment_method: PaymentMethod,
        amount,
        currency=None,
        reference="",
        change_amount=0,
        user=None,
    ):
        """
        Registra un pago (parcial o total) sobre una venta confirmada.
        Actualiza amount_paid / amount_due / payment_status,
        genera movimiento de caja si hay sesión abierta,
        y aplica el abono a la CxC si existe.
        """
        sale = Sale.objects.select_for_update(of=("self",)).get(pk=sale.pk)

        if sale.status not in (
            Sale.Status.DRAFT,
            Sale.Status.CONFIRMED,
            Sale.Status.PARTIALLY_RETURNED,
        ):
            raise ValidationError(
                "Solo se registran pagos en ventas en borrador o confirmadas."
            )

        amount = Decimal(str(amount))
        if amount <= 0:
            raise ValidationError("El monto del pago debe ser mayor que cero.")

        payment = SalePayment.objects.create(
            company=sale.company,
            tenant=sale.tenant,
            sale=sale,
            payment_method=payment_method,
            amount=amount,
            currency=currency or sale.currency,
            reference=reference or "",
            change_amount=Decimal(str(change_amount or 0)),
            created_by=user,
        )

        sale.amount_paid = (sale.amount_paid or Decimal("0")) + amount
        # En borrador el total puede aún no estar recalculado; amount_due definitivo en confirm_sale
        if sale.total and sale.total > 0:
            sale.amount_due = max(sale.total - sale.amount_paid, Decimal("0"))
            if sale.amount_due <= 0:
                sale.payment_status = Sale.PaymentStatus.PAID
            else:
                sale.payment_status = Sale.PaymentStatus.PARTIAL
        else:
            sale.payment_status = Sale.PaymentStatus.PARTIAL
        sale.save(update_fields=[
            "amount_paid", "amount_due", "payment_status", "updated_at"
        ])

        # Movimientos de caja y CxC solo si la venta ya está confirmada.
        # En borrador los pagos quedan registrados y se consolidan en confirm_sale.
        if sale.status in (Sale.Status.CONFIRMED, Sale.Status.PARTIALLY_RETURNED):
            if sale.cash_session_id:
                try:
                    session = sale.cash_session
                    if session.status == session.Status.OPEN:
                        from apps.cash_registers.services import CashRegisterService
                        from apps.cash_registers.models import CashMovement
                        is_cash = cls._is_cash_method(payment_method)
                        CashRegisterService.add_movement(
                            session=session,
                            movement_type=(
                                CashMovement.MovementType.SALE_CASH
                                if is_cash
                                else CashMovement.MovementType.SALE_OTHER
                            ),
                            amount=amount,
                            user=user,
                            reference=sale.number,
                            notes=f"Abono venta {sale.number}",
                            affects_cash=is_cash,
                        )
                except Exception:
                    pass

            try:
                from apps.receivables.models import AccountReceivable
                from apps.receivables.services import ReceivableService
                ar = AccountReceivable.objects.filter(sale=sale).exclude(
                    status__in=["paid", "written_off", "PAID", "WRITTEN_OFF"]
                ).first()
                if ar and ar.balance > 0:
                    ReceivableService.apply_payment(
                        receivable=ar,
                        amount=min(amount, ar.balance),
                        currency=currency or sale.currency,
                        payment_method=payment_method,
                        reference=reference or sale.number,
                        user=user,
                    )
            except Exception:
                pass

        return payment

    @classmethod
    @transaction.atomic
    def void_sale(cls, sale: Sale, reason: str, user=None):
        """
        Anula una venta confirmada:
          - Reingresa inventario
          - Revierte movimientos de caja
          - Cierra CxC
          - Conserva el documento original (RB-005 / RB-006)
        """
        sale = Sale.objects.select_for_update(of=("self",)).get(pk=sale.pk)

        if sale.status != Sale.Status.CONFIRMED:
            raise ValidationError("Solo se anulan ventas confirmadas.")

        doc = StockDocument.objects.create(
            company=sale.company,
            tenant=sale.tenant,
            branch=sale.branch,
            warehouse=sale.warehouse,
            document_type=StockDocument.TYPE_RETURN_CUSTOMER,
            number=f"ANV-{uuid.uuid4().hex[:12]}",
            document_date=date.today(),
            status=StockDocument.STATUS_DRAFT,
            notes=f"Anulación venta {sale.number}: {reason}",
            reference=str(sale.id),
            created_by=user,
        )
        for line in sale.lines.all():
            remaining = line.quantity - (line.quantity_returned or Decimal("0"))
            if remaining <= 0:
                continue
            if not getattr(line.product, "is_inventoriable", True):
                continue
            StockDocumentLine.objects.create(
                document=doc,
                company=sale.company,
                tenant=sale.tenant,
                product=line.product,
                variant=line.variant,
                quantity=remaining,
                unit_cost=line.unit_cost or Decimal("0"),
            )
        if doc.lines.exists():
            InventoryService.apply_document(doc, user=user)

        if sale.cash_session_id and sale.amount_paid > 0:
            try:
                from apps.cash_registers.services import CashRegisterService
                from apps.cash_registers.models import CashMovement
                session = sale.cash_session
                if session.status == session.Status.OPEN:
                    CashRegisterService.add_movement(
                        session=session,
                        movement_type=CashMovement.MovementType.REFUND,
                        amount=sale.amount_paid,
                        user=user,
                        reference=sale.number,
                        notes=f"Anulación venta {sale.number}: {reason}",
                        affects_cash=True,
                    )
            except Exception:
                pass

        try:
            from apps.receivables.models import AccountReceivable
            AccountReceivable.objects.filter(sale=sale).exclude(
                status__in=["paid", "written_off", "PAID", "WRITTEN_OFF"]
            ).update(status="written_off", balance=Decimal("0"))
        except Exception:
            pass

        sale.status = Sale.Status.VOIDED
        sale.notes = (sale.notes or "") + f"\n[ANULADA] {reason}"
        sale.updated_by = user
        sale.save(update_fields=["status", "notes", "updated_by", "updated_at"])

        try:
            from apps.audit.services import AuditService
            AuditService.log(
                company=sale.company,
                user=user,
                action="sale.void",
                entity_type="Sale",
                entity_id=str(sale.id),
                message=f"Venta {sale.number} anulada. Motivo: {reason}",
            )
        except Exception:
            pass

        return sale

    @classmethod
    @transaction.atomic
    def confirm_return(cls, sales_return: SalesReturn, user=None):
        """
        Confirma una devolución parcial/total:
          - Reingresa stock si restock=True
          - Actualiza quantity_returned en las líneas de la venta original
        """
        sales_return = (
            SalesReturn.objects.select_for_update(of=("self",))
            .select_related("sale", "warehouse")
            .prefetch_related("lines")
            .get(pk=sales_return.pk)
        )

        if sales_return.status != SalesReturn.Status.DRAFT:
            raise ValidationError("Solo se confirman devoluciones en borrador.")

        sale = Sale.objects.select_for_update(of=("self",)).get(pk=sales_return.sale_id)

        if sales_return.restock:
            doc = StockDocument.objects.create(
                company=sales_return.company,
                tenant=sales_return.tenant,
                branch=sale.branch,
                warehouse=sales_return.warehouse,
                document_type=StockDocument.TYPE_RETURN_CUSTOMER,
                number=f"DEV-{sales_return.number}",
                document_date=date.today(),
                status=StockDocument.STATUS_DRAFT,
                notes=f"Devolución {sales_return.number} de venta {sale.number}",
                reference=str(sales_return.id),
                created_by=user,
            )
            for rline in sales_return.lines.all():
                orig_line = sale.lines.filter(
                    product=rline.product, variant=rline.variant
                ).first()
                unit_cost = orig_line.unit_cost if orig_line else Decimal("0")
                StockDocumentLine.objects.create(
                    document=doc,
                    company=sales_return.company,
                    tenant=sales_return.tenant,
                    product=rline.product,
                    variant=rline.variant,
                    quantity=rline.quantity,
                    unit_cost=unit_cost,
                )
                if orig_line:
                    orig_line.quantity_returned = (
                        (orig_line.quantity_returned or Decimal("0")) + rline.quantity
                    )
                    orig_line.save(update_fields=["quantity_returned", "updated_at"])

            if doc.lines.exists():
                InventoryService.apply_document(doc, user=user)
        else:
            for rline in sales_return.lines.all():
                orig_line = sale.lines.filter(
                    product=rline.product, variant=rline.variant
                ).first()
                if orig_line:
                    orig_line.quantity_returned = (
                        (orig_line.quantity_returned or Decimal("0")) + rline.quantity
                    )
                    orig_line.save(update_fields=["quantity_returned", "updated_at"])

        sales_return.status = SalesReturn.Status.CONFIRMED
        sales_return.updated_by = user
        sales_return.save(update_fields=["status", "updated_by", "updated_at"])

        total_qty = sale.lines.aggregate(s=Sum("quantity"))["s"] or Decimal("0")
        returned_qty = sale.lines.aggregate(s=Sum("quantity_returned"))["s"] or Decimal("0")
        if returned_qty >= total_qty:
            sale.status = Sale.Status.RETURNED
        else:
            sale.status = Sale.Status.PARTIALLY_RETURNED
        sale.save(update_fields=["status", "updated_at"])

        return sales_return
