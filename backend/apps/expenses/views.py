import uuid
from decimal import Decimal

from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from .models import (
    ExpenseCategory,
    Expense,
    ExpenseApprovalPolicy,
    ExpenseApprovalLog,
    RecurringExpense,
)
from .serializers import (
    ExpenseCategorySerializer,
    ExpenseSerializer,
    ExpenseApprovalPolicySerializer,
    ExpenseApprovalLogSerializer,
    RecurringExpenseSerializer,
)
from .services import ExpenseApprovalService, RecurringExpenseService


class ExpenseCategoryViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ExpenseCategorySerializer
    search_fields = ["code", "name"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(ExpenseCategory.objects.filter(is_active=True))


class ExpenseApprovalPolicyViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ExpenseApprovalPolicySerializer
    search_fields = ["name", "required_permission"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(
            ExpenseApprovalPolicy.objects.filter(is_active=True)
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(
            company=company, tenant=company.tenant, created_by=self.request.user
        )


class ExpenseViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ExpenseSerializer
    search_fields = ["number", "description"]
    filterset_fields = ["status", "category", "branch"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(
            Expense.objects.filter(is_active=True).select_related(
                "category", "approval_policy", "branch"
            )
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        number = f"GST-{uuid.uuid4().hex[:10].upper()}"
        amount = serializer.validated_data.get("amount")
        rate = serializer.validated_data.get("exchange_rate")
        amount_func = (
            amount if not rate else (Decimal(amount) * Decimal(rate)).quantize(Decimal("0.0001"))
        )
        serializer.save(
            company=company,
            tenant=company.tenant,
            number=number,
            amount_functional=amount_func,
            created_by=self.request.user,
            paid_by=self.request.user,
        )

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        expense = self.get_object()
        try:
            expense = ExpenseApprovalService.submit(expense, request.user)
        except ValidationError as e:
            raise e
        except Exception as e:
            raise ValidationError(str(e))
        return Response(ExpenseSerializer(expense).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        expense = self.get_object()
        notes = request.data.get("notes", "")
        try:
            expense = ExpenseApprovalService.approve(expense, request.user, notes=notes)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(ExpenseSerializer(expense).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        expense = self.get_object()
        reason = request.data.get("reason", "") or request.data.get("notes", "")
        try:
            expense = ExpenseApprovalService.reject(expense, request.user, reason=reason)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(ExpenseSerializer(expense).data)

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        expense = self.get_object()
        try:
            expense = ExpenseApprovalService.confirm(expense, request.user)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(ExpenseSerializer(expense).data)

    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        expense = self.get_object()
        reason = request.data.get("reason", "")
        try:
            expense = ExpenseApprovalService.void(expense, request.user, reason=reason)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(ExpenseSerializer(expense).data)

    @action(detail=True, methods=["get"])
    def logs(self, request, pk=None):
        expense = self.get_object()
        qs = ExpenseApprovalLog.objects.filter(expense=expense).select_related("actor")
        return Response(ExpenseApprovalLogSerializer(qs, many=True).data)

    @action(detail=False, methods=["get"])
    def pending(self, request):
        qs = self.get_queryset().filter(status=Expense.Status.PENDING_APPROVAL)
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(ExpenseSerializer(page, many=True).data)
        return Response(ExpenseSerializer(qs, many=True).data)


class RecurringExpenseViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = RecurringExpenseSerializer
    search_fields = ["code", "name", "description"]
    filterset_fields = ["is_enabled", "frequency", "branch"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(
            RecurringExpense.objects.filter(is_active=True).select_related("category", "branch")
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(
            company=company, tenant=company.tenant, created_by=self.request.user
        )

    @action(detail=True, methods=["post"])
    def generate_now(self, request, pk=None):
        """Fuerza generación inmediata (ignora next_run si force=1)."""
        tpl = self.get_object()
        force = str(request.data.get("force", "")).lower() in ("1", "true", "yes")
        as_of = timezone.localdate()
        if force and tpl.next_run > as_of:
            tpl.next_run = as_of
            tpl.save(update_fields=["next_run", "updated_at"])
        try:
            exp = RecurringExpenseService.generate_one(tpl, user=request.user, as_of=as_of)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(
            {"expense": ExpenseSerializer(exp).data, "template": RecurringExpenseSerializer(tpl).data},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["post"])
    def run_due(self, request):
        """Genera todos los recurrentes vencidos de la empresa."""
        company = getattr(request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        generated = RecurringExpenseService.generate_due(company=company, user=request.user)
        return Response(
            {
                "generated": len(generated),
                "expenses": ExpenseSerializer(generated, many=True).data,
            }
        )
