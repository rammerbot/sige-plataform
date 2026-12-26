"""
Sub-servicio de pagos de ventas.
Extraído de sales/services.py para reducir su tamaño.
"""
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError


class PaymentService:
    """Manejo de pagos de una venta (contado, crédito, multi-método)."""

    @staticmethod
    def is_cash_method(payment_method) -> bool:
        from apps.sales.models import PaymentMethod
        return getattr(payment_method, "is_cash", False) or (
            getattr(payment_method, "code", "") in ("CASH", "EFECTIVO", "CASH_USD", "CASH_VES")
        )

    @classmethod
    @transaction.atomic
    def register_payment(cls, sale, payment_method, amount, currency="USD", reference="", user=None, change_amount=None):
        """Registra un pago contra una venta confirmada."""
        from apps.sales.models import SalePayment, Sale

        if sale.status not in (Sale.Status.CONFIRMED, Sale.Status.PARTIALLY_PAID):
            raise ValidationError("Solo se pueden pagar ventas confirmadas.")

        amount = Decimal(str(amount or 0))
        if amount <= 0:
            raise ValidationError("El monto debe ser mayor a cero.")

        payment = SalePayment.objects.create(
            sale=sale,
            company=sale.company,
            tenant=sale.tenant,
            payment_method=payment_method,
            amount=amount,
            currency=currency,
            reference=reference or "",
            change_amount=Decimal(str(change_amount or 0)),
            paid_at=timezone.now(),
            created_by=user,
        )

        # Actualizar estado de la venta según saldo
        paid = sum((p.amount for p in sale.payments.all()), Decimal("0"))
        if paid >= sale.total:
            sale.status = Sale.Status.PAID
        elif paid > 0:
            sale.status = Sale.Status.PARTIALLY_PAID
        sale.save(update_fields=["status", "updated_at"])

        return payment
