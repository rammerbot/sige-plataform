"""
Servicios de ventas – Spec §11 / §32.
Confirmación de venta descuenta inventario; devolución puede reingresar stock.
"""
import uuid
from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from datetime import date
from django.utils import timezone
from django.core.exceptions import ValidationError

from apps.inventory.models import StockDocument, StockDocumentLine
from apps.inventory.services import InventoryService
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
    qty = Decimal(qty)
    unit_price = Decimal(unit_price)
    discount_percent = Decimal(discount_percent or 0)
    tax_rate = Decimal(tax_rate or 0)
    gross = qty * unit_price
    discount = (gross * discount_percent / Decimal("100")).quantize(Decimal("0.0001"))
    subtotal = gross - discount
    tax = (subtotal * tax_rate / Decimal("100")).quantize(Decimal("0.0001"))
    total = subtotal + tax
    return subtotal, discount, tax, total


class SalesService:
    @staticmethod
    def _check_credit(customer, amount_on_credit):
        if amount_on_credit <= 0:
            return
        if customer.credit_blocked:
            raise ValidationError("El crédito del cliente está bloqueado.")
        # Saldo pendiente aproximado: ventas a crédito no pagadas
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
        if pending + amount_on_credit > customer.credit_limit:
            raise ValidationError(
                f"Límite de crédito excedido. Límite={customer.credit_limit}, "
                f"pendiente={pending}, nuevo={amount_on_credit}."
            )

    @classmethod
    @transaction.atomic
    def confirm_sale(cls, sale: Sale, user=None):
        if sale.status != Sale.Status.DRAFT:
            raise ValidationError("Solo se confirman ventas en borrador.")
        if not sale.lines.exists():
            raise ValidationError("La venta no tiene líneas.")

        # Políticas de empresa (V1)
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
        if settings and settings.max_line_discount_percent is not None:
            max_disc = Decimal(str(settings.max_line_discount_percent))
        for line in sale.lines.all():
            if Decimal(str(line.discount_percent or 0)) > max_disc:
                raise ValidationError(
                    f"Descuento {line.discount_percent}% en línea supera el máximo "
                    f"permitido ({max_disc}%)."
                )

        # Recalcular totales
        subtotal = Decimal("0")
        discount_total = Decimal("0")
        tax_total = Decimal("0")
        for line in sale.lines.select_related("product"):
            ls, disc, tax, lt = _line_totals(
                line.quantity, line.unit_price, line.discount_percent, line.tax_rate
            )
            line.line_subtotal = ls
            line.line_total = lt
            line.save(update_fields=["line_subtotal", "line_total", "updated_at"])
            subtotal += ls
            discount_total += disc
            tax_total += tax

        sale.subtotal = subtotal
        sale.discount_total = discount_total
        sale.tax_total = tax_total
        sale.total = subtotal + tax_total
        sale.amount_due = sale.total - sale.amount_paid
        if sale.amount_due < 0:
            sale.amount_due = Decimal("0")

        # Validar crédito si hay saldo a crédito
        credit_part = sale.amount_due
        cls._check_credit(sale.customer, credit_part)

        # Documento de salida de inventario
        doc = StockDocument.objects.create(
            company=sale.company,
            tenant=sale.tenant,
            branch=sale.branch,
            warehouse=sale.warehouse,
            document_type=StockDocument.TYPE_SALE,
            number=f"SAL-{uuid.uuid4().hex[:12]}",
            document_date=date.today(),
            status=StockDocument.STATUS_DRAFT,
            notes=f"Venta {sale.number}",
            reference=str(sale.id),
            created_by=user,
        )
        for line in sale.lines.all():
            StockDocumentLine.objects.create(
                document=doc,
                company=sale.company,
                tenant=sale.tenant,
                product=line.product,
                variant=line.variant,
                quantity=line.quantity,
                unit_cost=line.unit_cost or Decimal("0"),
            )
        InventoryService.apply_document(doc, user=user)

        sale.status = Sale.Status.CONFIRMED
        try:
            from apps.commissions.services import CommissionService
            CommissionService.calculate_for_sale(sale)
        except Exception:
            pass
        sale.confirmed_at = timezone.now()
        if sale.amount_paid <= 0 and sale.amount_due > 0:
            sale.payment_status = Sale.PaymentStatus.CREDIT
        elif sale.amount_due <= 0:
            sale.payment_status = Sale.PaymentStatus.PAID
        elif sale.amount_paid > 0:
            sale.payment_status = Sale.PaymentStatus.PARTIAL
        sale.updated_by = user
        sale.save()

        # CxC automática por saldo a crédito (Spec §15 / CA-08)
        if sale.amount_due and sale.amount_due > 0:
            from apps.receivables.services import ReceivableService
            ReceivableService.create_from_sale(sale, user=user)

        cls._generate_commission(sale)
        return sale

    @classmethod
    def _generate_commission(cls, sale: Sale):
        if not sale.seller_id:
            return
        rule = (
            CommissionRule.objects.filter(
                company=sale.company, is_active=True, seller=sale.seller
            ).first()
            or CommissionRule.objects.filter(
                company=sale.company, is_active=True, channel=sale.channel, seller__isnull=True
            ).first()
            or CommissionRule.objects.filter(
                company=sale.company, is_active=True, seller__isnull=True, channel__isnull=True
            ).first()
        )
        if not rule or rule.percent <= 0:
            return
        amount = (sale.total * rule.percent / Decimal("100")).quantize(Decimal("0.0001"))
        CommissionEntry.objects.create(
            company=sale.company,
            tenant=sale.tenant,
            sale=sale,
            seller=sale.seller,
            rule=rule,
            base_amount=sale.total,
            percent=rule.percent,
            amount=amount,
        )

    @classmethod
    @transaction.atomic
    def register_payment(cls, sale: Sale, payment_method: PaymentMethod, amount, currency=None, reference="", change_amount=0, user=None):
        if sale.status not in (Sale.Status.CONFIRMED, Sale.Status.PARTIALLY_RETURNED):
            raise ValidationError("Solo se registran pagos en ventas confirmadas.")
        amount = Decimal(amount)
        payment = SalePayment.objects.create(
            company=sale.company,
            tenant=sale.tenant,
            sale=sale,
            payment_method=payment_method,
            amount=amount,
            currency=currency or sale.currency,
            reference=reference or "",
            change_amount=Decimal(change_amount or 0),
            created_by=user,
        )
        sale.amount_paid = (sale.amount_paid or Decimal("0")) + amount
        sale.amount_due = max(sale.total - sale.amount_paid, Decimal("0"))
        if sale.amount_due <= 0:
            sale.payment_status = Sale.PaymentStatus.PAID
        else:
            sale.payment_status = Sale.PaymentStatus.PARTIAL
        sale.save(update_fields=["amount_paid", "amount_due", "payment_status", "updated_at"])
        return payment

    @classmethod
    @transaction.atomic
    def void_sale(cls, sale: Sale, reason: str, user=None):
        if sale.status != Sale.Status.CONFIRMED:
            raise ValidationError("Solo se anulan ventas confirmadas.")
        # Reingreso inventario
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
            remaining = line.quantity - line.quantity_returned
            if remaining <= 0:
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

        sale.status = Sale.Status.VOIDED
        sale.void_reason = reason
        sale.voided_at = timezone.now()
        sale.updated_by = user
        sale.save()
        return sale

    @classmethod
    @transaction.atomic
    def confirm_return(cls, sales_return: SalesReturn, user=None):
        if sales_return.status != SalesReturn.Status.DRAFT:
            raise ValidationError("Solo se confirman devoluciones en borrador.")
        sale = sales_return.sale
        if sale.status not in (Sale.Status.CONFIRMED, Sale.Status.PARTIALLY_RETURNED):
            raise ValidationError("La venta original no admite devolución.")

        total = Decimal("0")
        for line in sales_return.lines.select_related("sale_line"):
            max_qty = line.sale_line.quantity - line.sale_line.quantity_returned
            if line.quantity > max_qty:
                raise ValidationError(
                    f"Cantidad a devolver ({line.quantity}) supera lo disponible ({max_qty})."
                )
            line.line_total = (line.quantity * line.unit_price).quantize(Decimal("0.0001"))
            line.save(update_fields=["line_total", "updated_at"])
            total += line.line_total
            line.sale_line.quantity_returned += line.quantity
            line.sale_line.save(update_fields=["quantity_returned", "updated_at"])

        sales_return.total = total

        if sales_return.restock:
            doc = StockDocument.objects.create(
                company=sales_return.company,
                tenant=sales_return.tenant,
                branch=sales_return.sale.branch,
                warehouse=sales_return.warehouse,
                document_type=StockDocument.TYPE_RETURN_CUSTOMER,
                number=f"DEV-{uuid.uuid4().hex[:12]}",
                document_date=date.today(),
                status=StockDocument.STATUS_DRAFT,
                notes=f"Devolución {sales_return.number}",
                reference=str(sales_return.id),
                created_by=user,
            )
            for line in sales_return.lines.all():
                if line.condition and line.condition.lower() not in ("good", "ok", "nuevo", "sellable"):
                    continue  # no reingresa dañado
                StockDocumentLine.objects.create(
                    document=doc,
                    company=sales_return.company,
                    tenant=sales_return.tenant,
                    product=line.product,
                    variant=line.variant,
                    quantity=line.quantity,
                    unit_cost=line.sale_line.unit_cost or Decimal("0"),
                )
            if doc.lines.exists():
                InventoryService.apply_document(doc, user=user)

        sales_return.status = SalesReturn.Status.CONFIRMED
        sales_return.confirmed_at = timezone.now()
        sales_return.updated_by = user
        sales_return.save()

        # Estado de venta
        all_returned = all(
            (ln.quantity_returned >= ln.quantity) for ln in sale.lines.all()
        )
        sale.status = Sale.Status.RETURNED if all_returned else Sale.Status.PARTIALLY_RETURNED
        sale.save(update_fields=["status", "updated_at"])
        return sales_return


# Avoid circular import at module level for Sum
