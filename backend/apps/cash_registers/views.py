from rest_framework import viewsets, status
from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from django.db.models import Prefetch

from .models import CashRegister, CashSession, CashMovement
from .serializers import (
    CashRegisterSerializer,
    CashSessionSerializer,
    CashMovementSerializer,
)
from .services import CashRegisterService


class CashRegisterViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = CashRegisterSerializer
    filterset_fields = ("branch", "is_active", "currency")
    search_fields = ("code", "name")

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(
            CashRegister.objects.filter(is_active=True).select_related(
                "branch", "assigned_user"
            )
        )

    def perform_create(self, serializer):
        resolve_tenant_context(self.request)
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID válido."})
        serializer.save(
            company=company,
            tenant=company.tenant,
            created_by=self.request.user,
        )


class CashSessionViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = CashSessionSerializer
    filterset_fields = ("status", "cash_register", "branch", "currency")
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        qs = self.get_company_queryset(
            CashSession.objects.filter(is_active=True).select_related(
                "cash_register", "branch", "opened_by", "closed_by", "approved_by"
            ).prefetch_related(
                Prefetch("movements", queryset=CashMovement.objects.order_by("created_at"))
            )
        )
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        return qs.order_by("-opened_at")

    def create(self, request, *args, **kwargs):
        """Abre sesión: POST /cash/sessions/ { cash_register, opening_amount, currency?, notes? }"""
        reg_id = request.data.get("cash_register")
        opening = request.data.get("opening_amount", 0)
        if not reg_id:
            raise ValidationError({"cash_register": "Requerido."})
        try:
            reg = CashRegister.objects.get(pk=reg_id, is_active=True)
        except CashRegister.DoesNotExist:
            raise ValidationError("Caja no encontrada.")
        try:
            session = CashRegisterService.open_session(
                reg,
                request.user,
                opening,
                currency=request.data.get("currency"),
                notes=request.data.get("notes", ""),
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(
            CashSessionSerializer(session).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        session = self.get_object()
        return Response(CashRegisterService.session_summary(session))

    @action(detail=True, methods=["post"])
    def movement(self, request, pk=None):
        session = self.get_object()
        mtype = request.data.get("movement_type")
        amount = request.data.get("amount")
        if not mtype or amount is None:
            raise ValidationError("movement_type y amount son requeridos.")
        try:
            mov = CashRegisterService.add_movement(
                session,
                mtype,
                amount,
                user=request.user,
                reference=request.data.get("reference", ""),
                notes=request.data.get("notes", ""),
                affects_cash=request.data.get("affects_cash", True),
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(
            CashMovementSerializer(mov).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        session = self.get_object()
        counted = request.data.get("counted_cash")
        if counted is None:
            raise ValidationError("counted_cash es requerido.")
        try:
            session = CashRegisterService.close_session(
                session,
                request.user,
                counted,
                difference_reason=request.data.get("difference_reason", ""),
                require_reason_on_diff=True,
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(CashSessionSerializer(session).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        session = self.get_object()
        try:
            session = CashRegisterService.approve_session(
                session,
                request.user,
                notes=request.data.get("notes", ""),
                prevent_self_approve=request.data.get("prevent_self_approve", False),
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(CashSessionSerializer(session).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        """Rechaza el cierre y reabre la sesión."""
        session = self.get_object()
        reason = request.data.get("reason", "")
        try:
            session = CashRegisterService.reject_close(
                session, request.user, reason=reason
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(CashSessionSerializer(session).data)
