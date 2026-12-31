from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from .models import FinancialAccount, FinancialMovement, BankReconciliation
from .serializers import FinancialAccountSerializer, FinancialMovementSerializer, BankReconciliationSerializer
from .services import ReconciliationService, TreasuryService  # noqa
from .services import TreasuryService

class FinancialAccountViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = FinancialAccountSerializer
    search_fields = ["code", "name"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(FinancialAccount.objects.filter(is_active=True))

    def perform_create(self, serializer):
        resolve_tenant_context(self.request)
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID válido."})
        serializer.save(
            company=company,
            tenant=company.tenant,
            created_by=getattr(self.request, "user", None),
        )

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
    """
    Conciliación bancaria.
    POST /   body: account, period_start, period_end, statement_balance, notes?
    GET  /{id}/movements/?unreconciled=1
    POST /{id}/mark/   {movement_ids:[], reconciled?: true}
    POST /{id}/mark-all/
    POST /{id}/refresh/  {statement_balance?}
    POST /{id}/complete/ {force?: false, notes?}
    POST /{id}/cancel/   {reason?}
    GET  /{id}/summary/
    """
    serializer_class = BankReconciliationSerializer
    filterset_fields = ["account", "status"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(
            BankReconciliation.objects.select_related("account")
        )

    def create(self, request, *args, **kwargs):
        resolve_tenant_context(request)
        company = getattr(request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        account_id = request.data.get("account")
        if not account_id:
            raise ValidationError({"account": "Requerido"})
        try:
            account = FinancialAccount.objects.get(pk=account_id, company=company)
        except FinancialAccount.DoesNotExist:
            raise ValidationError({"account": "No encontrada"})
        try:
            rec = ReconciliationService.start(
                company=company,
                account=account,
                period_start=request.data.get("period_start"),
                period_end=request.data.get("period_end"),
                statement_balance=request.data.get("statement_balance") or 0,
                notes=request.data.get("notes", ""),
                user=request.user,
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(
            BankReconciliationSerializer(rec).data, status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        rec = self.get_object()
        return Response(ReconciliationService.summary(rec))

    @action(detail=True, methods=["get"])
    def movements(self, request, pk=None):
        rec = self.get_object()
        only = str(request.query_params.get("unreconciled", "")).lower() in (
            "1", "true", "yes",
        )
        qs = ReconciliationService.movements_for_period(rec, only_unreconciled=only)
        return Response(FinancialMovementSerializer(qs, many=True).data)

    @action(detail=True, methods=["post"])
    def mark(self, request, pk=None):
        rec = self.get_object()
        ids = request.data.get("movement_ids") or []
        reconciled = str(request.data.get("reconciled", "true")).lower() not in (
            "0", "false", "no",
        )
        try:
            n = ReconciliationService.mark_reconciled(rec, ids, reconciled=reconciled)
        except Exception as e:
            raise ValidationError(str(e))
        return Response({"updated": n, "summary": ReconciliationService.summary(rec)})

    @action(detail=True, methods=["post"], url_path="mark-all")
    def mark_all(self, request, pk=None):
        rec = self.get_object()
        try:
            n = ReconciliationService.mark_all_reconciled(rec)
        except Exception as e:
            raise ValidationError(str(e))
        return Response({"updated": n, "summary": ReconciliationService.summary(rec)})

    @action(detail=True, methods=["post"])
    def refresh(self, request, pk=None):
        rec = self.get_object()
        try:
            rec = ReconciliationService.refresh(
                rec, statement_balance=request.data.get("statement_balance")
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(BankReconciliationSerializer(rec).data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        # Audit will be added after status change
        rec = self.get_object()
        force = str(request.data.get("force", "")).lower() in ("1", "true", "yes")
        try:
            rec = ReconciliationService.complete(
                rec, force=force, notes=request.data.get("notes", "")
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(BankReconciliationSerializer(rec).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        rec = self.get_object()
        try:
            rec = ReconciliationService.cancel(rec, reason=request.data.get("reason", ""))
        except Exception as e:
            raise ValidationError(str(e))
        return Response(BankReconciliationSerializer(rec).data)

