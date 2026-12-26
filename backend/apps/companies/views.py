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

    @action(detail=True, methods=["get", "patch"], url_path="settings")
    def company_settings(self, request, id=None):
        """
        Lectura/actualización de CompanySettings.
        El método NO se llama `settings` porque sombrearía APIView.settings (DRF).
        """
        company = self.get_object()
        company_settings, _ = CompanySettings.objects.get_or_create(
            company=company,
            defaults={"tenant": company.tenant},
        )
        if request.method == "GET":
            return Response(CompanySettingsSerializer(company_settings).data)
        ser = CompanySettingsSerializer(company_settings, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(CompanySettingsSerializer(company_settings).data)
