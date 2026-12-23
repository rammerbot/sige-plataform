from rest_framework import viewsets
from apps.core.tenant_resolve import resolve_tenant_context
from apps.companies.models import Company
from apps.companies.serializers import CompanySerializer
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember


class CompanyViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Empresas del tenant en contexto.
    Filtra estrictamente por tenant del request (aislamiento RB-001).
    """
    serializer_class = CompanySerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]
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

        # Solo empresas de membresías activas del usuario
        memberships = user.memberships.filter(is_active=True)
        company_ids = list(
            memberships.exclude(company__isnull=True).values_list("company_id", flat=True)
        )
        # Membresías a nivel tenant dan acceso a todas las empresas del tenant
        tenant_ids = list(
            memberships.filter(company__isnull=True).values_list("tenant_id", flat=True)
        )
        from django.db.models import Q
        return qs.filter(Q(id__in=company_ids) | Q(tenant_id__in=tenant_ids))
