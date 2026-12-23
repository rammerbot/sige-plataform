"""Servicios CxC – creación desde venta a crédito y abonos (CA-08)."""
import uuid
from decimal import Decimal
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError
from .models import AccountReceivable, ReceivablePayment


class ReceivableService:
    @classmethod
    @transaction.atomic
    def create_from_sale(cls, sale, user=None):
        """Genera CxC por el saldo a crédito de la venta confirmada."""
        amount_due = Decimal(sale.amount_due or 0)
        if amount_due <= 0:
            return None
        customer = sale.customer
        days = customer.credit_days or 0
        issue = timezone.localdate()
        due = issue + timedelta(days=days)
        ar = AccountReceivable.objects.create(
            tenant=sale.tenant,
            company=sale.company,
            number=f"CXC-{uuid.uuid4().hex[:10].upper()}",
            customer=customer,
            sale=sale,
            branch=sale.branch,
            issue_date=issue,
            due_date=due,
            currency=sale.currency,
            original_amount=amount_due,
            amount_paid=Decimal("0"),
            balance=amount_due,
            status=AccountReceivable.Status.OPEN,
            created_by=user,
        )
        return ar

    @classmethod
    @transaction.atomic
    def apply_payment(cls, receivable, amount, payment_date=None, currency=None, exchange_rate=None,
                      payment_method=None, financial_account=None, reference="", notes="", user=None):
        if receivable.status in (AccountReceivable.Status.PAID, AccountReceivable.Status.WRITTEN_OFF):
            raise ValidationError("La cuenta por cobrar ya está cerrada.")
        amount = Decimal(amount)
        currency = currency or receivable.currency
        # Aplicación en moneda de la deuda
        if currency == receivable.currency or not exchange_rate:
            applied = amount
        else:
            applied = (amount * Decimal(exchange_rate)).quantize(Decimal("0.0001"))
        if applied > receivable.balance:
            applied = receivable.balance

        payment = ReceivablePayment.objects.create(
            tenant=receivable.tenant,
            company=receivable.company,
            receivable=receivable,
            amount=amount,
            currency=currency,
            exchange_rate=exchange_rate,
            amount_applied=applied,
            payment_date=payment_date or timezone.localdate(),
            payment_method=payment_method,
            financial_account=financial_account,
            reference=reference or "",
            notes=notes or "",
            created_by=user,
        )
        receivable.amount_paid += applied
        receivable.balance = receivable.original_amount - receivable.amount_paid
        if receivable.balance <= 0:
            receivable.balance = Decimal("0")
            receivable.status = AccountReceivable.Status.PAID
        else:
            receivable.status = AccountReceivable.Status.PARTIAL
        receivable.save()

        # Tesorería opcional
        if financial_account:
            from apps.treasury.services import TreasuryService
            from apps.treasury.models import FinancialMovement
            TreasuryService.post_movement(
                account=financial_account,
                movement_type=FinancialMovement.MovementType.COLLECTION,
                amount=amount,
                movement_date=payment.payment_date,
                currency=currency,
                exchange_rate=exchange_rate,
                reference=receivable.number,
                notes=f"Abono CxC {receivable.number}",
                user=user,
            )
        return payment
