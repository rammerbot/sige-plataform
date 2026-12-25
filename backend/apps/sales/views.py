import uuid
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from apps.core.permissions import IsTenantMember
from .models import (
    PaymentMethod, SalesOrder, Sale, SalesReturn,
    CommissionRule, CommissionEntry,
)
from .serializers import (
    SalesChannelSerializer, PaymentMethodSerializer, SalesOrderSerializer,
    SaleSerializer, SalePaymentSerializer, SalesReturnSerializer,
    CommissionRuleSerializer, CommissionEntrySerializer,
)
from .services import SalesService


class SalesChannelViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SalesChannelSerializer
    search_fields = ["code", "name"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(SalesChannel.objects.filter(is_active=True))


class PaymentMethodViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = PaymentMethodSerializer
    search_fields = ["code", "name"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(PaymentMethod.objects.filter(is_active=True))


class SalesOrderViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SalesOrderSerializer
    search_fields = ["number"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(
            SalesOrder.objects.filter(is_active=True).prefetch_related("lines")
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        number = serializer.validated_data.get("number") or f"PV-{uuid.uuid4().hex[:10].upper()}"
        serializer.save(
            company=company,
            tenant=company.tenant,
            number=number,
            created_by=self.request.user,
            seller=serializer.validated_data.get("seller") or self.request.user,
        )


class SaleViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SaleSerializer
    search_fields = ["number"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(
            Sale.objects.filter(is_active=True).prefetch_related("lines", "payments")
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        number = serializer.validated_data.get("number") or f"VT-{uuid.uuid4().hex[:10].upper()}"
        serializer.save(
            company=company,
            tenant=company.tenant,
            number=number,
            created_by=self.request.user,
            seller=serializer.validated_data.get("seller") or self.request.user,
        )

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        sale = self.get_object()
        payments = request.data.get("payments") if isinstance(request.data, dict) else None
        create_fiscal = bool(request.data.get("create_fiscal_draft")) if isinstance(request.data, dict) else False
        try:
            sale = SalesService.confirm_sale(
                sale,
                user=request.user,
                create_fiscal_draft=create_fiscal,
                payments=payments,
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(SaleSerializer(sale).data)

    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        sale = self.get_object()
        method_id = request.data.get("payment_method")
        amount = request.data.get("amount")
        if not method_id or amount is None:
            raise ValidationError("payment_method y amount son requeridos.")
        try:
            method = PaymentMethod.objects.get(pk=method_id, company=sale.company)
        except PaymentMethod.DoesNotExist:
            raise ValidationError("Método de pago no encontrado.")
        try:
            payment = SalesService.register_payment(
                sale,
                method,
                amount,
                currency=request.data.get("currency"),
                reference=request.data.get("reference", ""),
                change_amount=request.data.get("change_amount", 0),
                user=request.user,
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(SalePaymentSerializer(payment).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        sale = self.get_object()
        reason = request.data.get("reason", "")
        if not reason:
            raise ValidationError("Se requiere motivo de anulación.")
        try:
            sale = SalesService.void_sale(sale, reason, user=request.user)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(SaleSerializer(sale).data)


class SalesReturnViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SalesReturnSerializer

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(
            SalesReturn.objects.filter(is_active=True).prefetch_related("lines")
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        number = serializer.validated_data.get("number") or f"DV-{uuid.uuid4().hex[:10].upper()}"
        serializer.save(
            company=company,
            tenant=company.tenant,
            number=number,
            created_by=self.request.user,
        )

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        ret = self.get_object()
        try:
            ret = SalesService.confirm_return(ret, user=request.user)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(SalesReturnSerializer(ret).data)


class CommissionRuleViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = CommissionRuleSerializer

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(CommissionRule.objects.filter(is_active=True))


class CommissionEntryViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = CommissionEntrySerializer

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(
            CommissionEntry.objects.select_related("sale", "seller")
        )
