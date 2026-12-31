"""
Servicios de gastos: aprobación por monto + generación de recurrentes.
Spec §17 / Fase 1 del plan 80→90%.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from calendar import monthrange

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.expenses.models import (
    Expense,
    ExpenseApprovalLog,
    ExpenseApprovalPolicy,
    RecurringExpense,
)


def _d(val) -> Decimal:
    if val is None:
        return Decimal("0")
    return Decimal(str(val))


class ExpenseApprovalService:
    """Resuelve políticas y ejecuta el flujo draft → pending → approved/rejected → confirmed."""

    @classmethod
    def resolve_policy(cls, company, amount: Decimal, currency: str = "USD"):
        """
        Política aplicable = mayor min_amount <= amount (misma moneda o cualquier si no hay match).
        """
        amount = _d(amount)
        qs = ExpenseApprovalPolicy.objects.filter(
            company=company, is_active=True, is_enabled=True, min_amount__lte=amount
        )
        same_cur = qs.filter(currency__iexact=currency).order_by("-min_amount", "priority").first()
        if same_cur:
            return same_cur
        return qs.order_by("-min_amount", "priority").first()

    @classmethod
    def requires_approval(cls, company, amount: Decimal, currency: str = "USD") -> tuple[bool, ExpenseApprovalPolicy | None]:
        policy = cls.resolve_policy(company, amount, currency)
        return (policy is not None, policy)

    @classmethod
    def user_can_approve(cls, user, policy: ExpenseApprovalPolicy | None) -> bool:
        if getattr(user, "is_platform_admin", False) or getattr(user, "is_superuser", False):
            return True
        if policy is None:
            return True
        code = (policy.required_permission or "expenses.approve").strip()
        # permission codes en memberships
        try:
            from apps.permissions.enforcement import assert_permission

            assert_permission(user, code)
            return True
        except Exception:
            pass
        # fallback: codes en user
        codes = getattr(user, "permission_codes", None) or []
        if code in codes or "expenses.approve" in codes or "expenses.*" in codes:
            return True
        # super membership company admin
        if getattr(user, "is_staff", False):
            return True
        return False

    @classmethod
    def _log(cls, expense: Expense, action: str, actor, notes: str = ""):
        ExpenseApprovalLog.objects.create(
            tenant=expense.tenant,
            company=expense.company,
            expense=expense,
            action=action,
            actor=actor,
            notes=notes or "",
            amount_snapshot=expense.amount,
            created_by=actor,
        )

    @classmethod
    @transaction.atomic
    def submit(cls, expense: Expense, user) -> Expense:
        if expense.status not in (Expense.Status.DRAFT, Expense.Status.REJECTED):
            raise ValidationError("Solo se envían a aprobación gastos en borrador o rechazados.")
        needs, policy = cls.requires_approval(
            expense.company, expense.amount, expense.currency or "USD"
        )
        expense.requires_approval = needs
        expense.approval_policy = policy
        expense.submitted_at = timezone.now()
        expense.submitted_by = user
        expense.rejection_reason = ""
        if needs:
            expense.status = Expense.Status.PENDING_APPROVAL
            expense.save(
                update_fields=[
                    "status",
                    "requires_approval",
                    "approval_policy",
                    "submitted_at",
                    "submitted_by",
                    "rejection_reason",
                    "updated_at",
                ]
            )
            cls._log(expense, ExpenseApprovalLog.Action.SUBMIT, user, f"Política: {policy}")
        else:
            # sin umbral → aprobado implícito
            expense.status = Expense.Status.APPROVED
            expense.approved_at = timezone.now()
            expense.approved_by = user
            expense.save(
                update_fields=[
                    "status",
                    "requires_approval",
                    "approval_policy",
                    "submitted_at",
                    "submitted_by",
                    "approved_at",
                    "approved_by",
                    "rejection_reason",
                    "updated_at",
                ]
            )
            cls._log(expense, ExpenseApprovalLog.Action.APPROVE, user, "Auto-aprobado (sin política)")
        return expense

    @classmethod
    @transaction.atomic
    def approve(cls, expense: Expense, user, notes: str = "") -> Expense:
        if expense.status != Expense.Status.PENDING_APPROVAL:
            raise ValidationError("Solo se aprueban gastos pendientes de aprobación.")
        if not cls.user_can_approve(user, expense.approval_policy):
            raise ValidationError("No tiene permiso para aprobar este gasto.")
        expense.status = Expense.Status.APPROVED
        expense.approved_at = timezone.now()
        expense.approved_by = user
        expense.save(
            update_fields=["status", "approved_at", "approved_by", "updated_at"]
        )
        cls._log(expense, ExpenseApprovalLog.Action.APPROVE, user, notes)
        return expense

    @classmethod
    @transaction.atomic
    def reject(cls, expense: Expense, user, reason: str = "") -> Expense:
        if expense.status != Expense.Status.PENDING_APPROVAL:
            raise ValidationError("Solo se rechazan gastos pendientes de aprobación.")
        if not cls.user_can_approve(user, expense.approval_policy):
            raise ValidationError("No tiene permiso para rechazar este gasto.")
        expense.status = Expense.Status.REJECTED
        expense.rejection_reason = reason or "Rechazado"
        expense.save(update_fields=["status", "rejection_reason", "updated_at"])
        cls._log(expense, ExpenseApprovalLog.Action.REJECT, user, reason)
        return expense

    @classmethod
    @transaction.atomic
    def confirm(cls, expense: Expense, user) -> Expense:
        """
        Confirmación final: impacta tesorería.
        Si requiere aprobación, debe estar APPROVED.
        Si no requiere, puede confirmarse desde DRAFT o APPROVED.
        """
        allowed = {Expense.Status.APPROVED, Expense.Status.DRAFT}
        if expense.status not in allowed:
            raise ValidationError(
                f"No se puede confirmar un gasto en estado '{expense.status}'."
            )
        # Si hay política aplicable y está en DRAFT, forzar submit primero
        needs, policy = cls.requires_approval(
            expense.company, expense.amount, expense.currency or "USD"
        )
        if needs and expense.status == Expense.Status.DRAFT:
            raise ValidationError(
                "Este gasto requiere aprobación por monto. Usa la acción «Enviar a aprobación» y luego «Aprobar» antes de confirmar."
            )

        expense.status = Expense.Status.CONFIRMED
        expense.save(update_fields=["status", "updated_at"])
        cls._log(expense, ExpenseApprovalLog.Action.CONFIRM, user)

        if expense.financial_account_id:
            from apps.treasury.services import TreasuryService
            from apps.treasury.models import FinancialMovement

            TreasuryService.post_movement(
                account=expense.financial_account,
                movement_type=FinancialMovement.MovementType.EXPENSE,
                amount=expense.amount,
                movement_date=expense.expense_date,
                currency=expense.currency,
                exchange_rate=expense.exchange_rate,
                reference=expense.number,
                notes=expense.description,
                user=user,
            )
        return expense

    @classmethod
    @transaction.atomic
    def void(cls, expense: Expense, user, reason: str = "") -> Expense:
        if expense.status == Expense.Status.VOIDED:
            return expense
        if expense.status not in (
            Expense.Status.DRAFT,
            Expense.Status.REJECTED,
            Expense.Status.APPROVED,
            Expense.Status.CONFIRMED,
        ):
            raise ValidationError("Estado no anulable.")
        expense.status = Expense.Status.VOIDED
        expense.notes = ((expense.notes or "") + f"\nAnulado: {reason}").strip()
        expense.save(update_fields=["status", "notes", "updated_at"])
        cls._log(expense, ExpenseApprovalLog.Action.VOID, user, reason)
        return expense


class RecurringExpenseService:
    """Generación de gastos desde plantillas recurrentes."""

    @classmethod
    def advance_next_run(cls, template: RecurringExpense, from_date: date | None = None) -> date:
        base = from_date or template.next_run
        freq = template.frequency
        if freq == RecurringExpense.Frequency.DAILY:
            return base + timedelta(days=1)
        if freq == RecurringExpense.Frequency.WEEKLY:
            return base + timedelta(days=7)
        if freq == RecurringExpense.Frequency.MONTHLY:
            return cls._add_months(base, 1, template.day_of_month)
        if freq == RecurringExpense.Frequency.QUARTERLY:
            return cls._add_months(base, 3, template.day_of_month)
        if freq == RecurringExpense.Frequency.YEARLY:
            return cls._add_months(base, 12, template.day_of_month)
        return base + timedelta(days=30)

    @staticmethod
    def _add_months(d: date, months: int, day_of_month: int | None = None) -> date:
        y, m = d.year, d.month + months
        while m > 12:
            y += 1
            m -= 12
        while m < 1:
            y -= 1
            m += 12
        dom = day_of_month or d.day
        last = monthrange(y, m)[1]
        return date(y, m, min(dom, last))

    @classmethod
    @transaction.atomic
    def generate_one(cls, template: RecurringExpense, user=None, as_of: date | None = None) -> Expense:
        import uuid

        as_of = as_of or timezone.localdate()
        if not template.is_enabled or not template.is_active:
            raise ValidationError("Plantilla inactiva.")
        if template.end_date and as_of > template.end_date:
            raise ValidationError("Plantilla vencida.")
        if template.next_run > as_of:
            raise ValidationError(f"Aún no corresponde generar (next_run={template.next_run}).")

        number = f"GST-R-{uuid.uuid4().hex[:8].upper()}"
        expense = Expense.objects.create(
            tenant=template.tenant,
            company=template.company,
            number=number,
            category=template.category,
            branch=template.branch,
            expense_date=template.next_run,
            description=template.description or template.name,
            amount=template.amount,
            currency=template.currency,
            financial_account=template.financial_account,
            status=Expense.Status.DRAFT,
            recurring_source=template,
            notes=f"Generado desde recurrente {template.code}",
            created_by=user,
        )
        template.last_generated_at = timezone.now()
        template.next_run = cls.advance_next_run(template)
        template.save(update_fields=["last_generated_at", "next_run", "updated_at"])

        if template.auto_submit:
            ExpenseApprovalService.submit(expense, user or template.created_by)
            expense.refresh_from_db()
        return expense

    @classmethod
    def generate_due(cls, company=None, as_of: date | None = None, user=None) -> list[Expense]:
        """Genera todos los recurrentes vencidos (next_run <= as_of)."""
        as_of = as_of or timezone.localdate()
        qs = RecurringExpense.objects.filter(
            is_active=True, is_enabled=True, next_run__lte=as_of
        ).select_related("category", "branch", "company")
        if company:
            qs = qs.filter(company=company)
        # no generar si end_date pasada
        generated = []
        for tpl in qs:
            if tpl.end_date and tpl.next_run > tpl.end_date:
                continue
            try:
                # puede deber varias corridas si el worker estuvo caído
                safety = 0
                while tpl.next_run <= as_of and safety < 36:
                    if tpl.end_date and tpl.next_run > tpl.end_date:
                        break
                    exp = cls.generate_one(tpl, user=user, as_of=as_of)
                    generated.append(exp)
                    tpl.refresh_from_db()
                    safety += 1
            except ValidationError:
                continue
        return generated
