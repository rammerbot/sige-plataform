from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from .models import FinancialAccount, FinancialMovement, BankReconciliation
from .serializers import FinancialAccountSerializer, FinancialMovementSerializer, BankReconciliationSerializer
from .services import TreasuryService

class FinancialAccountViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = FinancialAccountSerializer
    search_fields = ["code", "name"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(FinancialAccount.objects.filter(is_active=True))

class FinancialMovementViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = FinancialMovementSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(FinancialMovement.objects.select_related("account"))

    def create(self, request, *args, **kwargs):
        resolve_tenant_context(request)
        account_id = request.data.get("account")
        mtype = request.data.get("movement_type")
        amount = request.data.get("amount")
        if not account_id or not mtype or amount is None:
            raise ValidationError("account, movement_type y amount son requeridos.")
        try:
            account = FinancialAccount.objects.get(pk=account_id, company=request.company)
        except FinancialAccount.DoesNotExist:
            raise ValidationError("Cuenta no encontrada.")
        try:
            mov = TreasuryService.post_movement(
                account=account,
                movement_type=mtype,
                amount=amount,
                movement_date=request.data.get("movement_date"),
                currency=request.data.get("currency"),
                exchange_rate=request.data.get("exchange_rate"),
                reference=request.data.get("reference", ""),
                notes=request.data.get("notes", ""),
                user=request.user,
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(FinancialMovementSerializer(mov).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"])
    def transfer(self, request):
        resolve_tenant_context(request)
        from_id = request.data.get("from_account")
        to_id = request.data.get("to_account")
        amount = request.data.get("amount")
        if not from_id or not to_id or amount is None:
            raise ValidationError("from_account, to_account y amount son requeridos.")
        try:
            fa = FinancialAccount.objects.get(pk=from_id, company=request.company)
            ta = FinancialAccount.objects.get(pk=to_id, company=request.company)
        except FinancialAccount.DoesNotExist:
            raise ValidationError("Cuenta no encontrada.")
        try:
            out_m, in_m = TreasuryService.transfer(
                from_account=fa, to_account=ta, amount=amount,
                movement_date=request.data.get("movement_date"),
                exchange_rate=request.data.get("exchange_rate"),
                notes=request.data.get("notes", ""),
                user=request.user,
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response({
            "out": FinancialMovementSerializer(out_m).data,
            "in": FinancialMovementSerializer(in_m).data,
        }, status=status.HTTP_201_CREATED)

class BankReconciliationViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = BankReconciliationSerializer

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(BankReconciliation.objects.select_related("account"))
