from apps.core.tenant_resolve import resolve_tenant_context
from rest_framework import viewsets, permissions
from apps.tenants.models import Tenant
from apps.tenants.serializers import TenantSerializer
from apps.core.permissions import IsPlatformAdmin, IsTenantMember, IsAuthenticatedAndActive


class TenantViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Listado de tenants accesibles por el usuario.
    Platform admin ve todos; usuarios normales solo los de sus membresías.
    """
    serializer_class = TenantSerializer
    permission_classes = [IsAuthenticatedAndActive]
    lookup_field = "id"

    def get_queryset(self):
        resolve_tenant_context(self.request)
        user = self.request.user
        qs = Tenant.objects.filter(is_active=True)
        if getattr(user, "is_platform_admin", False):
            return qs
        tenant_ids = user.memberships.filter(is_active=True).values_list("tenant_id", flat=True)
        return qs.filter(id__in=tenant_ids)
