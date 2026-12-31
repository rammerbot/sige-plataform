from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Q

from apps.core.tenant_resolve import resolve_tenant_context
from apps.companies.models import Company, CompanySettings
from apps.companies.serializers import CompanySerializer, CompanySettingsSerializer
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember, IsPlatformAdmin


class CompanyViewSet(viewsets.ModelViewSet):
    """
    Empresas del tenant en contexto.
    Lectura para miembros; escritura solo para platform admin.
    """
    """
    Empresas del tenant en contexto.
    Filtra estrictamente por tenant del request (aislamiento RB-001).
    """

    serializer_class = CompanySerializer
    def get_permissions(self):
        # Perfil comercial/fiscal de la empresa: miembro del tenant
        if self.action in ("profile", "company_settings"):
            return [IsAuthenticatedAndActive(), IsTenantMember()]
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsAuthenticatedAndActive(), IsPlatformAdmin()]
        return [IsAuthenticatedAndActive(), IsTenantMember()]
    lookup_field = "id"

    def get_queryset(self):
        resolve_tenant_context(self.request)
        user = self.request.user
        qs = Company.objects.filter(is_active=True).select_related("tenant").prefetch_related(
            "settings", "branch_set"
        )
        if getattr(user, "is_platform_admin", False):
            tenant = getattr(self.request, "tenant", None)
            if tenant:
                return qs.filter(tenant=tenant)
            return qs

        memberships = user.memberships.filter(is_active=True)
        company_ids = list(
            memberships.exclude(company__isnull=True).values_list("company_id", flat=True)
        )
        tenant_ids = list(
            memberships.filter(company__isnull=True).values_list("tenant_id", flat=True)
        )
        return qs.filter(Q(id__in=company_ids) | Q(tenant_id__in=tenant_ids))


    def perform_create(self, serializer):
        from apps.subscriptions.plan_enforcement import PlanEnforcementService
        from rest_framework.exceptions import ValidationError as DRFValidationError
        from django.core.exceptions import ValidationError as DjangoValidationError
        tenant = serializer.validated_data.get("tenant") or getattr(self.request, "tenant", None)
        if not tenant:
            raise DRFValidationError({"tenant": "Se requiere tenant para crear la empresa."})
        try:
            PlanEnforcementService.assert_can_create_company(tenant)
        except DjangoValidationError as e:
            raise DRFValidationError(e.messages if hasattr(e, "messages") else str(e))
        serializer.save(created_by=self.request.user)


    @action(detail=True, methods=["get", "patch"], url_path="profile")
    def profile(self, request, id=None):
        """
        Datos de identidad de la empresa (cintillo + fiscal).
        Editable por miembros del tenant; no permite cambiar tenant ni código interno libremente.
        """
        company = self.get_object()
        if request.method == "GET":
            return Response(CompanySerializer(company).data)

        allowed = {
            "trade_name",
            "legal_name",
            "tax_id",
            "taxpayer_type",
            "economic_activity",
            "address",
            "state",
            "municipality",
            "city",
            "phone",
            "email",
            "functional_currency",
            "timezone",
        }
        payload = {k: v for k, v in request.data.items() if k in allowed}
        ser = CompanySerializer(company, data=payload, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save(updated_by=request.user)
        return Response(CompanySerializer(company).data)

    @action(detail=True, methods=["get", "patch"], url_path="settings")
    def company_settings(self, request, id=None):
        """
        Lectura/actualización de CompanySettings.
        El método NO se llama `settings` porque sombrearía APIView.settings (DRF).
        """
        company = self.get_object()
        company_settings, _ = CompanySettings.objects.get_or_create(
            company=company,
        )
        if request.method == "GET":
            return Response(CompanySettingsSerializer(company_settings).data)

        data = dict(request.data)
        # Plan Básico: no activar fiscal_enabled
        try:
            from apps.subscriptions.plan_enforcement import PlanEnforcementService
            tenant = company.tenant
            lim = PlanEnforcementService.get_limits(tenant)
            if not lim.allow_fiscal_invoicing and data.get("fiscal_enabled") in (True, "true", "1", 1):
                from rest_framework.exceptions import ValidationError
                raise ValidationError(
                    "Su plan no incluye facturación fiscal. "
                    "Actualice al plan Profesional para habilitarla."
                )
            if not lim.allow_fiscal_invoicing:
                data["fiscal_enabled"] = False
        except Exception as e:
            from rest_framework.exceptions import ValidationError
            if isinstance(e, ValidationError):
                raise
            pass

        ser = CompanySettingsSerializer(company_settings, data=data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(CompanySettingsSerializer(company_settings).data)
