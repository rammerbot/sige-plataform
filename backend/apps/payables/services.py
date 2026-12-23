import uuid
from decimal import Decimal
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError
from .models import AccountPayable, PayablePayment


class PayableService:
    @classmethod
    @transaction.atomic
    def create_from_invoice(cls, invoice, user=None, branch=None, credit_days=0):
        total = Decimal(invoice.total or 0)
        paid = Decimal(getattr(invoice, "amount_paid", 0) or 0)
        balance = total - paid
        if balance <= 0:
            return None
        issue = getattr(invoice, "invoice_date", None) or timezone.localdate()
        due = issue + timedelta(days=credit_days)
        ap = AccountPayable.objects.create(
            tenant=invoice.tenant,
            company=invoice.company,
            number=f"CXP-{uuid.uuid4().hex[:10].upper()}",
            supplier=invoice.supplier,
            supplier_invoice=invoice,
            branch=branch,
            issue_date=issue,
            due_date=due,
            currency=getattr(invoice, "currency", "USD") or "USD",
            original_amount=balance,
            amount_paid=Decimal("0"),
            balance=balance,
            status=AccountPayable.Status.OPEN,
            created_by=user,
        )
        return ap

    @classmethod
    @transaction.atomic
    def apply_payment(cls, payable, amount, payment_date=None, currency=None, exchange_rate=None,
                      financial_account=None, reference="", notes="", user=None):
        if payable.status in (AccountPayable.Status.PAID, AccountPayable.Status.CANCELLED):
            raise ValidationError("La cuenta por pagar ya está cerrada.")
        amount = Decimal(amount)
        currency = currency or payable.currency
        applied = amount if (currency == payable.currency or not exchange_rate) else (
            amount * Decimal(exchange_rate)
        ).quantize(Decimal("0.0001"))
        if applied > payable.balance:
            applied = payable.balance
        payment = PayablePayment.objects.create(
            tenant=payable.tenant,
            company=payable.company,
            payable=payable,
            amount=amount,
            currency=currency,
            exchange_rate=exchange_rate,
            amount_applied=applied,
            payment_date=payment_date or timezone.localdate(),
            financial_account=financial_account,
            reference=reference or "",
            notes=notes or "",
            created_by=user,
        )
        payable.amount_paid += applied
        payable.balance = payable.original_amount - payable.amount_paid
        if payable.balance <= 0:
            payable.balance = Decimal("0")
            payable.status = AccountPayable.Status.PAID
        else:
            payable.status = AccountPayable.Status.PARTIAL
        payable.save()
        if financial_account:
            from apps.treasury.services import TreasuryService
            from apps.treasury.models import FinancialMovement
            TreasuryService.post_movement(
                account=financial_account,
                movement_type=FinancialMovement.MovementType.PAYMENT,
                amount=amount,
                movement_date=payment.payment_date,
                currency=currency,
                exchange_rate=exchange_rate,
                reference=payable.number,
                notes=f"Pago CxP {payable.number}",
                user=user,
            )
        return payment
