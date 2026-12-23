import uuid
from decimal import Decimal
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from django.utils import timezone
from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from .models import ExpenseCategory, Expense
from .serializers import ExpenseCategorySerializer, ExpenseSerializer

class ExpenseCategoryViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ExpenseCategorySerializer
    search_fields = ["code", "name"]
    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(ExpenseCategory.objects.filter(is_active=True))

class ExpenseViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ExpenseSerializer
    search_fields = ["number", "description"]
    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(Expense.objects.filter(is_active=True).select_related("category"))

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        number = f"GST-{uuid.uuid4().hex[:10].upper()}"
        amount = serializer.validated_data.get("amount")
        rate = serializer.validated_data.get("exchange_rate")
        amount_func = amount if not rate else (Decimal(amount) * Decimal(rate)).quantize(Decimal("0.0001"))
        serializer.save(
            company=company, tenant=company.tenant, number=number,
            amount_functional=amount_func, created_by=self.request.user,
            paid_by=self.request.user,
        )

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        expense = self.get_object()
        if expense.status != Expense.Status.DRAFT:
            raise ValidationError("Solo se confirman gastos en borrador.")
        expense.status = Expense.Status.CONFIRMED
        expense.save(update_fields=["status", "updated_at"])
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
                user=request.user,
            )
        return Response(ExpenseSerializer(expense).data)
