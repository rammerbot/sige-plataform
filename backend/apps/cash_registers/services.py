"""Servicios de caja – apertura, movimientos y cierre con diferencia (CA-09)."""
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError
from .models import CashRegister, CashSession, CashMovement


class CashRegisterService:
    @classmethod
    @transaction.atomic
    def open_session(cls, cash_register: CashRegister, user, opening_amount, currency=None, notes=""):
        open_exists = CashSession.objects.filter(
            cash_register=cash_register, status=CashSession.Status.OPEN, is_active=True
        ).exists()
        if open_exists:
            raise ValidationError("La caja ya tiene una sesión abierta.")
        amount = Decimal(opening_amount)
        session = CashSession.objects.create(
            tenant=cash_register.tenant,
            company=cash_register.company,
            cash_register=cash_register,
            branch=cash_register.branch,
            opened_by=user,
            status=CashSession.Status.OPEN,
            currency=currency or cash_register.currency,
            opening_amount=amount,
            expected_cash=amount,
            opened_at=timezone.now(),
            notes=notes or "",
            created_by=user,
        )
        return session

    @classmethod
    @transaction.atomic
    def add_movement(cls, session: CashSession, movement_type, amount, user=None, reference="", notes="", affects_cash=True):
        if session.status != CashSession.Status.OPEN:
            raise ValidationError("Solo se registran movimientos en sesión abierta.")
        amount = Decimal(amount)
        mov = CashMovement.objects.create(
            tenant=session.tenant,
            company=session.company,
            session=session,
            movement_type=movement_type,
            amount=amount,
            currency=session.currency,
            reference=reference or "",
            notes=notes or "",
            affects_cash=affects_cash,
            created_by=user,
        )
        if affects_cash:
            # Entradas suman; salidas/retiros/gastos/reembolsos restan
            if movement_type in (
                CashMovement.MovementType.SALE_CASH,
                CashMovement.MovementType.IN,
            ):
                session.expected_cash += amount
            elif movement_type in (
                CashMovement.MovementType.OUT,
                CashMovement.MovementType.WITHDRAWAL,
                CashMovement.MovementType.EXPENSE,
                CashMovement.MovementType.REFUND,
            ):
                session.expected_cash -= amount
            session.save(update_fields=["expected_cash", "updated_at"])
        return mov

    @classmethod
    @transaction.atomic
    def close_session(cls, session: CashSession, user, counted_cash, difference_reason=""):
        if session.status != CashSession.Status.OPEN:
            raise ValidationError("La sesión no está abierta.")
        counted = Decimal(counted_cash)
        diff = counted - session.expected_cash
        session.counted_cash = counted
        session.difference = diff
        session.difference_reason = difference_reason or ""
        session.closed_by = user
        session.closed_at = timezone.now()
        session.status = CashSession.Status.CLOSED
        session.updated_by = user
        session.save()
        return session

    @classmethod
    def approve_session(cls, session: CashSession, user):
        if session.status != CashSession.Status.CLOSED:
            raise ValidationError("Solo se aprueban sesiones cerradas.")
        session.status = CashSession.Status.APPROVED
        session.approved_by = user
        session.save(update_fields=["status", "approved_by", "updated_at"])
        return session
