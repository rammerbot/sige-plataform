"""
Servicio de pagos de ventas.
Extraído de SalesService para reducir acoplamiento y facilitar tests.
"""
from decimal import Decimal
from django.db import transaction
from django.core.exceptions import ValidationError

from apps.sales.models import Sale, SalePayment, PaymentMethod


class PaymentService:
    """Registro y aplicación de pagos sobre ventas."""

    @staticmethod
    def is_cash_method(payment_method: PaymentMethod) -> bool:
        if not payment_method:
            return False
        mt = getattr(payment_method, "method_type", "") or ""
        return mt in ("cash", "CASH")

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
        Registra un pago (parcial o total) sobre una venta.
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

        if sale.status in (Sale.Status.CONFIRMED, Sale.Status.PARTIALLY_RETURNED):
            cls._apply_cash_and_receivable(sale, payment, payment_method, amount, currency, reference, user)

        return payment

    @classmethod
    def _apply_cash_and_receivable(cls, sale, payment, payment_method, amount, currency, reference, user):
        if sale.cash_session_id:
            try:
                session = sale.cash_session
                if session.status == session.Status.OPEN:
                    from apps.cash_registers.services import CashService
                    is_cash = cls.is_cash_method(payment_method)
                    CashService.register_movement(
                        session=session,
                        amount=amount,
                        direction="in",
                        description=f"Pago venta {sale.number}",
                        affects_cash=is_cash,
                        user=user,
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
