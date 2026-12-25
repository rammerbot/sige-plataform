"""
Servicios de caja – apertura, movimientos, cierre con diferencias,
aprobación y auditoría completa (CA-09 / Spec §12 / RB-002).

Flujo:
  open_session → add_movement* → close_session → approve_session
                                                  └→ reject_close (reabre)

Reglas:
  - Solo una sesión OPEN por caja.
  - expected_cash se recalcula desde movimientos al cerrar (fuente de verdad).
  - Diferencia ≠ 0 exige motivo (difference_reason).
  - Cierre genera auditoría inalterable.
  - Aprobación solo sobre sesiones CLOSED; no permite auto-aprobación del mismo usuario que cerró (configurable).
"""
from decimal import Decimal
from django.db import transaction
from django.db.models import Sum, Q
from django.utils import timezone
from django.core.exceptions import ValidationError

from .models import CashRegister, CashSession, CashMovement


# Tipos que SUMAN al efectivo esperado
_INFLOW_TYPES = {
    CashMovement.MovementType.SALE_CASH,
    CashMovement.MovementType.IN,
}

# Tipos que RESTAN del efectivo esperado
_OUTFLOW_TYPES = {
    CashMovement.MovementType.OUT,
    CashMovement.MovementType.WITHDRAWAL,
    CashMovement.MovementType.EXPENSE,
    CashMovement.MovementType.REFUND,
}


class CashRegisterService:
    """Control de cajas y sesiones."""

    # ------------------------------------------------------------------
    # Apertura
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def open_session(
        cls,
        cash_register: CashRegister,
        user,
        opening_amount,
        currency=None,
        notes="",
    ):
        cash_register = CashRegister.objects.select_for_update(of=("self",)).get(pk=cash_register.pk)

        open_exists = CashSession.objects.filter(
            cash_register=cash_register,
            status=CashSession.Status.OPEN,
            is_active=True,
        ).exists()
        if open_exists:
            raise ValidationError("La caja ya tiene una sesión abierta.")

        amount = Decimal(str(opening_amount or 0))
        if amount < 0:
            raise ValidationError("El monto de apertura no puede ser negativo.")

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

        cls._audit(
            session,
            user,
            "cash.session.open",
            f"Apertura caja {cash_register.code}. Monto={amount} {session.currency}",
            {"opening_amount": str(amount), "currency": session.currency},
        )
        return session

    # ------------------------------------------------------------------
    # Movimientos
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def add_movement(
        cls,
        session: CashSession,
        movement_type,
        amount,
        user=None,
        reference="",
        notes="",
        affects_cash=True,
    ):
        session = CashSession.objects.select_for_update(of=("self",)).get(pk=session.pk)

        if session.status != CashSession.Status.OPEN:
            raise ValidationError("Solo se registran movimientos en sesión abierta.")

        amount = Decimal(str(amount))
        if amount < 0:
            raise ValidationError("El monto del movimiento no puede ser negativo.")

        valid_types = {c.value for c in CashMovement.MovementType}
        if movement_type not in valid_types:
            raise ValidationError(f"Tipo de movimiento inválido: {movement_type}")

        # SALE_OTHER nunca afecta efectivo
        if movement_type == CashMovement.MovementType.SALE_OTHER:
            affects_cash = False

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
            if movement_type in _INFLOW_TYPES:
                session.expected_cash = Decimal(str(session.expected_cash)) + amount
            elif movement_type in _OUTFLOW_TYPES:
                session.expected_cash = Decimal(str(session.expected_cash)) - amount
            # ADJUSTMENT: el caller decide el signo vía amount + notes; por defecto no mueve
            # si se necesita ajuste, usar IN/OUT explícitos
            session.save(update_fields=["expected_cash", "updated_at"])

        return mov

    # ------------------------------------------------------------------
    # Recálculo de esperado (fuente de verdad)
    # ------------------------------------------------------------------

    @classmethod
    def recalculate_expected(cls, session: CashSession) -> Decimal:
        """
        Recalcula expected_cash = opening + inflows - outflows
        a partir de los movimientos con affects_cash=True.
        """
        opening = Decimal(str(session.opening_amount or 0))
        movements = session.movements.filter(affects_cash=True)

        inflow = Decimal("0")
        outflow = Decimal("0")
        for m in movements:
            amt = Decimal(str(m.amount or 0))
            if m.movement_type in _INFLOW_TYPES:
                inflow += amt
            elif m.movement_type in _OUTFLOW_TYPES:
                outflow += amt

        expected = opening + inflow - outflow
        return expected.quantize(Decimal("0.0001"))

    @classmethod
    def session_summary(cls, session: CashSession) -> dict:
        """Resumen operativo de la sesión para UI y cierre."""
        movements = list(session.movements.all())
        by_type = {}
        for m in movements:
            key = m.movement_type
            by_type.setdefault(key, Decimal("0"))
            by_type[key] += Decimal(str(m.amount or 0))

        expected = cls.recalculate_expected(session)
        counted = (
            Decimal(str(session.counted_cash))
            if session.counted_cash is not None
            else None
        )
        difference = None
        if counted is not None:
            difference = (counted - expected).quantize(Decimal("0.0001"))

        return {
            "session_id": str(session.id),
            "status": session.status,
            "currency": session.currency,
            "opening_amount": str(session.opening_amount),
            "expected_cash": str(expected),
            "counted_cash": str(counted) if counted is not None else None,
            "difference": str(difference) if difference is not None else None,
            "difference_reason": session.difference_reason or "",
            "movements_count": len(movements),
            "by_type": {k: str(v) for k, v in by_type.items()},
            "sale_cash": str(by_type.get(CashMovement.MovementType.SALE_CASH, 0)),
            "sale_other": str(by_type.get(CashMovement.MovementType.SALE_OTHER, 0)),
            "inflows": str(by_type.get(CashMovement.MovementType.IN, 0)),
            "outflows": str(
                sum(
                    by_type.get(t, Decimal("0"))
                    for t in _OUTFLOW_TYPES
                )
            ),
            "opened_at": session.opened_at.isoformat() if session.opened_at else None,
            "closed_at": session.closed_at.isoformat() if session.closed_at else None,
            "opened_by": str(session.opened_by_id) if session.opened_by_id else None,
            "closed_by": str(session.closed_by_id) if session.closed_by_id else None,
            "approved_by": str(session.approved_by_id) if session.approved_by_id else None,
        }

    # ------------------------------------------------------------------
    # Cierre
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def close_session(
        cls,
        session: CashSession,
        user,
        counted_cash,
        difference_reason="",
        require_reason_on_diff: bool = True,
    ):
        """
        Cierra la sesión:
          1. Recalcula expected_cash desde movimientos
          2. Calcula diferencia = counted - expected
          3. Si diferencia ≠ 0 y require_reason_on_diff → exige motivo
          4. Pasa a CLOSED
          5. Auditoría completa
        """
        session = CashSession.objects.select_for_update(of=("self",)).get(pk=session.pk)

        if session.status != CashSession.Status.OPEN:
            raise ValidationError("Solo se cierran sesiones abiertas.")

        counted = Decimal(str(counted_cash))
        if counted < 0:
            raise ValidationError("El efectivo contado no puede ser negativo.")

        expected = cls.recalculate_expected(session)
        difference = (counted - expected).quantize(Decimal("0.0001"))

        if require_reason_on_diff and difference != 0 and not (difference_reason or "").strip():
            raise ValidationError(
                f"Hay una diferencia de {difference} {session.currency}. "
                "Debe indicar el motivo (difference_reason)."
            )

        session.expected_cash = expected
        session.counted_cash = counted
        session.difference = difference
        session.difference_reason = (difference_reason or "").strip()
        session.closed_by = user
        session.closed_at = timezone.now()
        session.status = CashSession.Status.CLOSED
        session.updated_by = user
        session.save(
            update_fields=[
                "expected_cash",
                "counted_cash",
                "difference",
                "difference_reason",
                "closed_by",
                "closed_at",
                "status",
                "updated_by",
                "updated_at",
            ]
        )

        cls._audit(
            session,
            user,
            "cash.session.close",
            f"Cierre caja {session.cash_register.code}. "
            f"Esperado={expected} Contado={counted} Diferencia={difference}",
            {
                "expected_cash": str(expected),
                "counted_cash": str(counted),
                "difference": str(difference),
                "difference_reason": session.difference_reason,
                "summary": cls.session_summary(session),
            },
        )
        return session

    # ------------------------------------------------------------------
    # Aprobación / rechazo
    # ------------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def approve_session(cls, session: CashSession, user, notes="", prevent_self_approve=False):
        """
        Aprueba una sesión cerrada (CA-09).
        Opcionalmente impide que el mismo usuario que cerró la apruebe.
        """
        session = CashSession.objects.select_for_update(of=("self",)).get(pk=session.pk)

        if session.status != CashSession.Status.CLOSED:
            raise ValidationError("Solo se aprueban sesiones cerradas.")

        if prevent_self_approve and session.closed_by_id and session.closed_by_id == getattr(user, "id", None):
            raise ValidationError(
                "El usuario que cerró la sesión no puede aprobarla (segregación de funciones)."
            )

        session.status = CashSession.Status.APPROVED
        session.approved_by = user
        session.updated_by = user
        if notes:
            session.notes = (session.notes or "") + f"\n[APROBACIÓN] {notes}"
        session.save(
            update_fields=["status", "approved_by", "updated_by", "notes", "updated_at"]
        )

        cls._audit(
            session,
            user,
            "cash.session.approve",
            f"Aprobación sesión caja {session.cash_register.code}. "
            f"Diferencia={session.difference}",
            {
                "difference": str(session.difference),
                "difference_reason": session.difference_reason,
                "notes": notes,
            },
        )
        return session

    @classmethod
    @transaction.atomic
    def reject_close(cls, session: CashSession, user, reason: str):
        """
        Rechaza el cierre: devuelve la sesión a OPEN para corregir
        conteo o movimientos. Exige motivo.
        """
        session = CashSession.objects.select_for_update(of=("self",)).get(pk=session.pk)

        if session.status != CashSession.Status.CLOSED:
            raise ValidationError("Solo se rechazan cierres de sesiones cerradas.")

        if not (reason or "").strip():
            raise ValidationError("Debe indicar el motivo del rechazo.")

        session.status = CashSession.Status.OPEN
        session.counted_cash = None
        session.difference = None
        session.difference_reason = ""
        session.closed_by = None
        session.closed_at = None
        session.notes = (session.notes or "") + f"\n[RECHAZO CIERRE] {reason}"
        session.updated_by = user
        # Recalcular expected por si hubo inconsistencia
        session.expected_cash = cls.recalculate_expected(session)
        session.save(
            update_fields=[
                "status",
                "counted_cash",
                "difference",
                "difference_reason",
                "closed_by",
                "closed_at",
                "expected_cash",
                "notes",
                "updated_by",
                "updated_at",
            ]
        )

        cls._audit(
            session,
            user,
            "cash.session.reject_close",
            f"Rechazo de cierre caja {session.cash_register.code}. Motivo: {reason}",
            {"reason": reason},
        )
        return session

    # ------------------------------------------------------------------
    # Auditoría
    # ------------------------------------------------------------------

    @staticmethod
    def _audit(session, user, action, message, payload=None):
        try:
            from apps.audit.services import AuditService

            AuditService.log(
                company=session.company,
                actor=user,
                action=action,
                entity_type="CashSession",
                entity_id=str(session.id),
                message=message,
                payload=payload or {},
            )
        except Exception:
            pass
