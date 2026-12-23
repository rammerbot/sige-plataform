from rest_framework import viewsets
from apps.core.tenant_resolve import resolve_tenant_context
from apps.branches.models import Branch
from apps.branches.serializers import BranchSerializer
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember


class BranchViewSet(viewsets.ReadOnlyModelViewSet):
    """Sucursales filtradas por empresa del contexto o del usuario."""

    serializer_class = BranchSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]
    lookup_field = "id"

    def get_queryset(self):
        resolve_tenant_context(self.request)
        user = self.request.user
        qs = Branch.objects.filter(is_active=True).select_related(
            "company", "tenant"
        ).prefetch_related("warehouses")

        company = getattr(self.request, "company", None)
        if company:
            return qs.filter(company=company)

        if getattr(user, "is_platform_admin", False):
            tenant = getattr(self.request, "tenant", None)
            if tenant:
                return qs.filter(tenant=tenant)
            return qs

        # Empresas accesibles por el usuario
        from django.db.models import Q
        memberships = user.memberships.filter(is_active=True)
        company_ids = list(
            memberships.exclude(company__isnull=True).values_list("company_id", flat=True)
        )
        tenant_ids = list(
            memberships.filter(company__isnull=True).values_list("tenant_id", flat=True)
        )
        return qs.filter(Q(company_id__in=company_ids) | Q(tenant_id__in=tenant_ids))
