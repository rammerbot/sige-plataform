"""Servicios de tesorería – movimientos y transferencias internas (Spec 14.1–14.2)."""
import uuid
from decimal import Decimal
from django.db import transaction
from django.core.exceptions import ValidationError
from django.utils import timezone
from .models import FinancialAccount, FinancialMovement


class TreasuryService:
    @classmethod
    @transaction.atomic
    def post_movement(cls, *, account, movement_type, amount, movement_date=None, currency=None,
                      exchange_rate=None, reference="", notes="", user=None, counterparty=None, transfer_group=None):
        amount = Decimal(amount)
        currency = currency or account.currency
        mov = FinancialMovement.objects.create(
            tenant=account.tenant,
            company=account.company,
            account=account,
            counterparty_account=counterparty,
            movement_type=movement_type,
            amount=amount,
            currency=currency,
            exchange_rate=exchange_rate,
            amount_functional=amount if not exchange_rate else (amount * Decimal(exchange_rate)).quantize(Decimal("0.0001")),
            movement_date=movement_date or timezone.localdate(),
            reference=reference or "",
            notes=notes or "",
            transfer_group=transfer_group,
            created_by=user,
        )
        # Actualizar saldo
        if movement_type in (
            FinancialMovement.MovementType.INCOME,
            FinancialMovement.MovementType.TRANSFER_IN,
            FinancialMovement.MovementType.DEPOSIT,
            FinancialMovement.MovementType.COLLECTION,
        ):
            account.balance += amount
        elif movement_type in (
            FinancialMovement.MovementType.EXPENSE,
            FinancialMovement.MovementType.TRANSFER_OUT,
            FinancialMovement.MovementType.WITHDRAWAL,
            FinancialMovement.MovementType.PAYMENT,
        ):
            account.balance -= amount
        account.save(update_fields=["balance", "updated_at"])
        return mov

    @classmethod
    @transaction.atomic
    def transfer(cls, *, from_account, to_account, amount, movement_date=None, exchange_rate=None, notes="", user=None):
        if from_account.company_id != to_account.company_id:
            raise ValidationError("Las transferencias internas deben ser de la misma empresa.")
        amount = Decimal(amount)
        group = uuid.uuid4()
        out_mov = cls.post_movement(
            account=from_account,
            movement_type=FinancialMovement.MovementType.TRANSFER_OUT,
            amount=amount,
            movement_date=movement_date,
            currency=from_account.currency,
            exchange_rate=exchange_rate,
            notes=notes,
            user=user,
            counterparty=to_account,
            transfer_group=group,
        )
        # Destino: si monedas distintas, aplicar tasa
        dest_amount = amount
        if from_account.currency != to_account.currency:
            if not exchange_rate:
                raise ValidationError("Se requiere tasa de cambio entre monedas distintas.")
            dest_amount = (amount * Decimal(exchange_rate)).quantize(Decimal("0.0001"))
        in_mov = cls.post_movement(
            account=to_account,
            movement_type=FinancialMovement.MovementType.TRANSFER_IN,
            amount=dest_amount,
            movement_date=movement_date,
            currency=to_account.currency,
            exchange_rate=exchange_rate,
            notes=notes,
            user=user,
            counterparty=from_account,
            transfer_group=group,
        )
        return out_mov, in_mov


class ReconciliationService:
    """Conciliación bancaria con matching de movimientos (spec 14.3)."""

    @classmethod
    def start(cls, company, account, period_start, period_end, statement_balance):
        from apps.treasury.models import BankReconciliation, FinancialMovement
        from django.db.models import Sum
        system_balance = account.balance
        rec = BankReconciliation.objects.create(
            tenant=company.tenant,
            company=company,
            account=account,
            period_start=period_start,
            period_end=period_end,
            statement_balance=statement_balance,
            system_balance=system_balance,
            difference=statement_balance - system_balance,
            status=BankReconciliation.Status.IN_PROGRESS,
        )
        return rec

    @classmethod
    def mark_reconciled(cls, reconciliation, movement_ids):
        from apps.treasury.models import FinancialMovement
        FinancialMovement.objects.filter(
            company=reconciliation.company,
            account=reconciliation.account,
            id__in=movement_ids,
        ).update(is_reconciled=True)
        return reconciliation

    @classmethod
    def complete(cls, reconciliation):
        from django.utils import timezone
        from apps.treasury.models import BankReconciliation
        reconciliation.status = BankReconciliation.Status.COMPLETED
        reconciliation.completed_at = timezone.now()
        reconciliation.difference = reconciliation.statement_balance - reconciliation.system_balance
        reconciliation.save()
        return reconciliation
