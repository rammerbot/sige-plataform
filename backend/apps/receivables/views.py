from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from .models import AccountReceivable
from .serializers import AccountReceivableSerializer, ReceivablePaymentSerializer
from .services import ReceivableService

class AccountReceivableViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = AccountReceivableSerializer
    search_fields = ["number"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        qs = AccountReceivable.objects.filter(is_active=True).select_related("customer", "sale").prefetch_related("payments")
        status_f = self.request.query_params.get("status")
        if status_f:
            qs = qs.filter(status=status_f)
        return self.get_company_queryset(qs)

    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        ar = self.get_object()
        amount = request.data.get("amount")
        if amount is None:
            raise ValidationError("amount es requerido.")
        try:
            payment = ReceivableService.apply_payment(
                ar, amount,
                payment_date=request.data.get("payment_date"),
                currency=request.data.get("currency"),
                exchange_rate=request.data.get("exchange_rate"),
                reference=request.data.get("reference", ""),
                notes=request.data.get("notes", ""),
                user=request.user,
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(ReceivablePaymentSerializer(payment).data, status=status.HTTP_201_CREATED)
