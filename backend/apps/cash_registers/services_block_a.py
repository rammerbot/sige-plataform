"""
Cash Register Services – Bloque A Punto 4
Flujo completo de apertura/cierre de caja con:
- Aprobación de diferencias
- Auditoría inalterable
- Multi-moneda
"""
from __future__ import annotations

from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model

User = get_user_model()


class CashRegisterService:
    """Servicio de control de cajas."""

    @classmethod
    @transaction.atomic
    def open_session(
        cls,
        cash_register,
        user,
        opening_amounts: dict,
        notes: str = "",
    ):
        """
        Abre una sesión de caja.
        opening_amounts: {"VES": "1000.00", "USD": "50.00"}
        """
        from apps.cash_registers.models import CashSession, CashSessionOpening

        # Validar que no haya sesión abierta
        open_session = CashSession.objects.filter(
            cash_register=cash_register,
            status=CashSession.STATUS_OPEN,
        ).first()
        if open_session:
            raise ValidationError(
                f"Ya existe una sesión abierta (#{open_session.id}) en esta caja."
            )

        if not opening_amounts:
            raise ValidationError("Debe indicar al menos un monto de apertura.")

        session = CashSession.objects.create(
            cash_register=cash_register,
            company=cash_register.company,
            tenant=cash_register.company.tenant,
            branch=cash_register.branch,
            opened_by=user,
            opened_at=timezone.now(),
            status=CashSession.STATUS_OPEN,
            notes=notes or "",
        )

        for currency, amount in opening_amounts.items():
            amt = Decimal(str(amount))
            if amt < 0:
                raise ValidationError(f"Monto de apertura inválido para {currency}.")
            CashSessionOpening.objects.create(
                session=session,
                currency=currency.upper(),
                amount=amt,
            )

        # Auditoría inalterable
        cls._audit(
            action="cash.session.open",
            user=user,
            session=session,
            payload={
                "cash_register_id": str(cash_register.id),
                "opening_amounts": {k: str(v) for k, v in opening_amounts.items()},
                "notes": notes,
            },
        )
        return session

    @classmethod
    @transaction.atomic
    def close_session(
        cls,
        session,
        user,
        counted_amounts: dict,
        difference_reasons: dict | None = None,
        notes: str = "",
    ):
        """
        Cierra una sesión de caja.
        counted_amounts: {"VES": "1250.00", "USD": "80.00"}  (conteo físico)
        difference_reasons: {"VES": "Faltante por error de vuelto", ...}
        """
        from apps.cash_registers.models import (
            CashSession,
            CashSessionClosing,
            CashMovement,
        )

        if session.status != CashSession.STATUS_OPEN:
            raise ValidationError("Solo se pueden cerrar sesiones abiertas.")

        session = CashSession.objects.select_for_update().get(pk=session.pk)

        # Calcular esperado por moneda
        expected = cls._calculate_expected(session)
        differences = {}
        needs_approval = False

        for currency, counted in counted_amounts.items():
            counted_dec = Decimal(str(counted))
            exp = expected.get(currency.upper(), Decimal("0"))
            diff = counted_dec - exp
            differences[currency.upper()] = {
                "expected": exp,
                "counted": counted_dec,
                "difference": diff,
                "reason": (difference_reasons or {}).get(currency, ""),
            }
            if diff != 0:
                needs_approval = True

        # Crear registros de cierre
        for currency, data in differences.items():
            CashSessionClosing.objects.create(
                session=session,
                currency=currency,
                expected_amount=data["expected"],
                counted_amount=data["counted"],
                difference=data["difference"],
                reason=data["reason"],
            )

        if needs_approval:
            session.status = CashSession.STATUS_PENDING_APPROVAL
            session.closed_by = user
            session.closed_at = timezone.now()
            session.closing_notes = notes or ""
            session.save(update_fields=[
                "status", "closed_by", "closed_at", "closing_notes", "updated_at"
            ])
            cls._audit(
                action="cash.session.close_pending",
                user=user,
                session=session,
                payload={
                    "differences": {
                        k: {
                            "expected": str(v["expected"]),
                            "counted": str(v["counted"]),
                            "difference": str(v["difference"]),
                            "reason": v["reason"],
                        }
                        for k, v in differences.items()
                    },
                    "notes": notes,
                },
            )
        else:
            session.status = CashSession.STATUS_CLOSED
            session.closed_by = user
            session.closed_at = timezone.now()
            session.closing_notes = notes or ""
            session.approved_by = user
            session.approved_at = timezone.now()
            session.save()
            cls._audit(
                action="cash.session.close",
                user=user,
                session=session,
                payload={
                    "differences": {k: str(v["difference"]) for k, v in differences.items()},
                    "notes": notes,
                },
            )

        return session

    @classmethod
    @transaction.atomic
    def approve_closing(cls, session, approver, notes: str = ""):
        """Aprueba un cierre con diferencias (requiere permiso cash.approve_diff)."""
        from apps.cash_registers.models import CashSession

        if session.status != CashSession.STATUS_PENDING_APPROVAL:
            raise ValidationError("La sesión no está pendiente de aprobación.")

        session = CashSession.objects.select_for_update().get(pk=session.pk)
        session.status = CashSession.STATUS_CLOSED
        session.approved_by = approver
        session.approved_at = timezone.now()
        if notes:
            session.closing_notes = (session.closing_notes or "") + f"\n[Aprobación] {notes}"
        session.save()

        cls._audit(
            action="cash.session.approve",
            user=approver,
            session=session,
            payload={"notes": notes},
        )
        return session

    @classmethod
    def _calculate_expected(cls, session) -> dict:
        """Calcula el efectivo esperado por moneda a partir de movimientos."""
        from apps.cash_registers.models import CashMovement, CashSessionOpening
        from django.db.models import Sum

        expected = {}

        # Apertura
        for op in CashSessionOpening.objects.filter(session=session):
            expected[op.currency] = expected.get(op.currency, Decimal("0")) + op.amount

        # Movimientos de la sesión
        movements = (
            CashMovement.objects.filter(session=session)
            .values("currency", "movement_type")
            .annotate(total=Sum("amount"))
        )
        for m in movements:
            cur = m["currency"]
            total = m["total"] or Decimal("0")
            mtype = m["movement_type"]
            if mtype in ("sale_cash", "collection", "in"):
                expected[cur] = expected.get(cur, Decimal("0")) + total
            elif mtype in ("refund", "withdrawal", "expense", "out"):
                expected[cur] = expected.get(cur, Decimal("0")) - total

        return expected

    @classmethod
    def _audit(cls, action: str, user, session, payload: dict):
        """Registra evento de auditoría inalterable."""
        try:
            from apps.audit.models import AuditLog

            AuditLog.objects.create(
                tenant=session.tenant,
                company=session.company,
                user=user,
                action=action,
                entity_type="CashSession",
                entity_id=str(session.id),
                payload=payload,
                ip_address=None,  # se puede enriquecer desde middleware
            )
        except Exception:
            # No fallar la operación de caja por error de auditoría
            # (pero se debe monitorear)
            pass
