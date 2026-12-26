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
    """
    Conciliación bancaria usable (Spec 14.3 – Bloque A punto 16).

    Flujo:
      start → listar movimientos del período → marcar/desmarcar →
      refresh balances → complete (exige diferencia 0 salvo force)
    """

    @classmethod
    def _parse_date(cls, value):
        from datetime import date as date_cls
        if value is None:
            return None
        if hasattr(value, "isoformat") and not isinstance(value, str):
            return value
        return date_cls.fromisoformat(str(value)[:10])

    @classmethod
    def compute_system_balance(cls, account, as_of=None):
        """
        Saldo sistema = balance actual de cuenta, o recalculado por movimientos
        hasta as_of si se indica.
        """
        from decimal import Decimal
        from apps.treasury.models import FinancialMovement

        if as_of is None:
            return Decimal(str(account.balance or 0))

        # Recalcular: sumar signos según tipo hasta period_end
        qs = FinancialMovement.objects.filter(
            company=account.company,
            account=account,
            movement_date__lte=as_of,
        )
        total = Decimal("0")
        in_types = {
            "income", "transfer_in", "deposit", "collection", "adjustment",
        }
        # adjustment puede ser +/-; por convención amount siempre positivo y tipo define signo
        out_types = {
            "expense", "transfer_out", "withdrawal", "payment",
        }
        for m in qs.iterator():
            amt = Decimal(str(m.amount or 0))
            t = m.movement_type
            if t in out_types:
                total -= amt
            else:
                total += amt
        return total

    @classmethod
    @transaction.atomic
    def start(cls, company, account, period_start, period_end, statement_balance, notes="", user=None):
        from decimal import Decimal
        from apps.treasury.models import BankReconciliation

        period_start = cls._parse_date(period_start)
        period_end = cls._parse_date(period_end)
        if not period_start or not period_end:
            raise ValidationError("period_start y period_end son requeridos.")
        if period_end < period_start:
            raise ValidationError("period_end debe ser >= period_start.")

        # Una sola conciliación abierta por cuenta
        open_rec = BankReconciliation.objects.filter(
            company=company,
            account=account,
            status__in=[
                BankReconciliation.Status.DRAFT,
                BankReconciliation.Status.IN_PROGRESS,
            ],
            is_active=True,
        ).first()
        if open_rec:
            raise ValidationError(
                f"Ya hay una conciliación abierta ({open_rec.id}) para esta cuenta "
                f"({open_rec.period_start} – {open_rec.period_end})."
            )

        statement_balance = Decimal(str(statement_balance))
        system_balance = cls.compute_system_balance(account, as_of=period_end)

        rec = BankReconciliation.objects.create(
            tenant=company.tenant,
            company=company,
            account=account,
            period_start=period_start,
            period_end=period_end,
            statement_balance=statement_balance,
            system_balance=system_balance,
            difference=(statement_balance - system_balance).quantize(Decimal("0.0001")),
            status=BankReconciliation.Status.IN_PROGRESS,
            notes=notes or "",
            created_by=user,
        )
        return rec

    @classmethod
    def movements_for_period(cls, reconciliation, only_unreconciled=False):
        from apps.treasury.models import FinancialMovement

        qs = FinancialMovement.objects.filter(
            company=reconciliation.company,
            account=reconciliation.account,
            movement_date__gte=reconciliation.period_start,
            movement_date__lte=reconciliation.period_end,
        ).select_related("account").order_by("movement_date", "created_at")
        if only_unreconciled:
            qs = qs.filter(is_reconciled=False)
        return qs

    @classmethod
    def summary(cls, reconciliation):
        from decimal import Decimal
        from django.db.models import Sum, Count, Q

        qs = cls.movements_for_period(reconciliation)
        total_count = qs.count()
        rec_qs = qs.filter(is_reconciled=True)
        unrec_qs = qs.filter(is_reconciled=False)

        def _net(q):
            net = Decimal("0")
            in_types = {"income", "transfer_in", "deposit", "collection", "adjustment"}
            out_types = {"expense", "transfer_out", "withdrawal", "payment"}
            for m in q.iterator():
                amt = Decimal(str(m.amount or 0))
                if m.movement_type in out_types:
                    net -= amt
                else:
                    net += amt
            return net

        reconciled_net = _net(rec_qs)
        unreconciled_net = _net(unrec_qs)

        system = Decimal(str(reconciliation.system_balance or 0))
        statement = Decimal(str(reconciliation.statement_balance or 0))
        # Diferencia restante aproximada: statement vs system, informando pendientes
        return {
            "reconciliation_id": str(reconciliation.id),
            "account_id": str(reconciliation.account_id),
            "period_start": str(reconciliation.period_start),
            "period_end": str(reconciliation.period_end),
            "status": reconciliation.status,
            "statement_balance": str(statement),
            "system_balance": str(system),
            "difference": str((statement - system).quantize(Decimal("0.0001"))),
            "movements_total": total_count,
            "movements_reconciled": rec_qs.count(),
            "movements_unreconciled": unrec_qs.count(),
            "reconciled_net": str(reconciled_net),
            "unreconciled_net": str(unreconciled_net),
            "ready_to_complete": abs(statement - system) < Decimal("0.01")
            and unrec_qs.count() == 0,
        }

    @classmethod
    @transaction.atomic
    def mark_reconciled(cls, reconciliation, movement_ids, reconciled=True):
        from apps.treasury.models import FinancialMovement, BankReconciliation

        if reconciliation.status == BankReconciliation.Status.COMPLETED:
            raise ValidationError("La conciliación ya está completada.")
        if reconciliation.status == BankReconciliation.Status.DRAFT:
            reconciliation.status = BankReconciliation.Status.IN_PROGRESS
            reconciliation.save(update_fields=["status", "updated_at"])

        ids = list(movement_ids or [])
        if not ids:
            raise ValidationError("movement_ids requerido.")

        updated = FinancialMovement.objects.filter(
            company=reconciliation.company,
            account=reconciliation.account,
            movement_date__gte=reconciliation.period_start,
            movement_date__lte=reconciliation.period_end,
            id__in=ids,
        ).update(is_reconciled=bool(reconciled))
        return updated

    @classmethod
    @transaction.atomic
    def mark_all_reconciled(cls, reconciliation):
        from apps.treasury.models import FinancialMovement, BankReconciliation

        if reconciliation.status == BankReconciliation.Status.COMPLETED:
            raise ValidationError("La conciliación ya está completada.")
        return FinancialMovement.objects.filter(
            company=reconciliation.company,
            account=reconciliation.account,
            movement_date__gte=reconciliation.period_start,
            movement_date__lte=reconciliation.period_end,
            is_reconciled=False,
        ).update(is_reconciled=True)

    @classmethod
    @transaction.atomic
    def refresh(cls, reconciliation, statement_balance=None):
        """Recalcula system_balance y difference."""
        from decimal import Decimal
        from apps.treasury.models import BankReconciliation

        if reconciliation.status == BankReconciliation.Status.COMPLETED:
            raise ValidationError("No se refresca una conciliación completada.")

        account = reconciliation.account
        system = cls.compute_system_balance(account, as_of=reconciliation.period_end)
        reconciliation.system_balance = system
        if statement_balance is not None:
            reconciliation.statement_balance = Decimal(str(statement_balance))
        reconciliation.difference = (
            Decimal(str(reconciliation.statement_balance)) - system
        ).quantize(Decimal("0.0001"))
        reconciliation.save(
            update_fields=["system_balance", "statement_balance", "difference", "updated_at"]
        )
        return reconciliation

    @classmethod
    @transaction.atomic
    def complete(cls, reconciliation, force=False, notes=""):
        from decimal import Decimal
        from django.utils import timezone
        from apps.treasury.models import BankReconciliation

        if reconciliation.status == BankReconciliation.Status.COMPLETED:
            return reconciliation

        reconciliation = cls.refresh(reconciliation)
        diff = abs(Decimal(str(reconciliation.difference or 0)))
        pending = cls.movements_for_period(reconciliation, only_unreconciled=True).count()

        if not force:
            if pending > 0:
                raise ValidationError(
                    f"Quedan {pending} movimiento(s) sin conciliar. "
                    "Márquelo o complete con force=true."
                )
            if diff >= Decimal("0.01"):
                raise ValidationError(
                    f"Diferencia {reconciliation.difference} distinta de cero. "
                    "Ajuste el saldo del extracto o complete con force=true."
                )

        reconciliation.status = BankReconciliation.Status.COMPLETED
        reconciliation.completed_at = timezone.now()
        if notes:
            reconciliation.notes = ((reconciliation.notes or "") + f"\n{notes}").strip()
        reconciliation.save(
            update_fields=["status", "completed_at", "notes", "difference", "system_balance", "updated_at"]
        )
        return reconciliation

    @classmethod
    @transaction.atomic
    def cancel(cls, reconciliation, reason=""):
        from apps.treasury.models import BankReconciliation, FinancialMovement

        if reconciliation.status == BankReconciliation.Status.COMPLETED:
            raise ValidationError("No se anula una conciliación completada.")
        # Desmarcar movimientos del período (opcional limpio)
        FinancialMovement.objects.filter(
            company=reconciliation.company,
            account=reconciliation.account,
            movement_date__gte=reconciliation.period_start,
            movement_date__lte=reconciliation.period_end,
            is_reconciled=True,
        ).update(is_reconciled=False)
        reconciliation.status = BankReconciliation.Status.DRAFT
        if reason:
            reconciliation.notes = ((reconciliation.notes or "") + f"\nCancelada: {reason}").strip()
        reconciliation.save(update_fields=["status", "notes", "updated_at"])
        # Soft-delete preferible
        if hasattr(reconciliation, "soft_delete"):
            reconciliation.soft_delete()
        else:
            reconciliation.is_active = False
            reconciliation.save(update_fields=["is_active", "updated_at"])
        return reconciliation
