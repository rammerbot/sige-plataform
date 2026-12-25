from decimal import Decimal
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from .models import CashRegister, CashSession
from .serializers import CashRegisterSerializer, CashSessionSerializer, CashMovementSerializer
from .services import CashRegisterService

class CashRegisterViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = CashRegisterSerializer
    search_fields = ["code", "name"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(CashRegister.objects.filter(is_active=True))

class CashSessionViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = CashSessionSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        qs = CashSession.objects.filter(is_active=True).prefetch_related("movements")
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        return self.get_company_queryset(qs)

    def create(self, request, *args, **kwargs):
        resolve_tenant_context(request)
        register_id = request.data.get("cash_register")
        opening = request.data.get("opening_amount", 0)
        if not register_id:
            raise ValidationError("cash_register es requerido.")
        try:
            reg = CashRegister.objects.get(pk=register_id, company=request.company)
        except CashRegister.DoesNotExist:
            raise ValidationError("Caja no encontrada.")
        try:
            session = CashRegisterService.open_session(
                reg, request.user, opening,
                currency=request.data.get("currency"),
                notes=request.data.get("notes", ""),
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(CashSessionSerializer(session).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def movement(self, request, pk=None):
        session = self.get_object()
        mtype = request.data.get("movement_type")
        amount = request.data.get("amount")
        if not mtype or amount is None:
            raise ValidationError("movement_type y amount son requeridos.")
        try:
            mov = CashRegisterService.add_movement(
                session, mtype, amount, user=request.user,
                reference=request.data.get("reference", ""),
                notes=request.data.get("notes", ""),
                affects_cash=request.data.get("affects_cash", True),
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(CashMovementSerializer(mov).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        session = self.get_object()
        counted = request.data.get("counted_cash")
        if counted is None:
            raise ValidationError("counted_cash es requerido.")
        try:
            session = CashRegisterService.close_session(
                session, request.user, counted,
                difference_reason=request.data.get("difference_reason", ""),
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(CashSessionSerializer(session).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        session = self.get_object()
        try:
            session = CashRegisterService.approve_session(session, request.user)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(CashSessionSerializer(session).data)
