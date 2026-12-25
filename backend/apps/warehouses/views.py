from rest_framework import viewsets
from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from apps.warehouses.models import Warehouse
from apps.warehouses.serializers import WarehouseSerializer


class WarehouseViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = WarehouseSerializer
    search_fields = ["code", "name"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        qs = self.get_company_queryset(Warehouse.objects.filter(is_active=True))
        branch = self.request.query_params.get("branch")
        if branch:
            qs = qs.filter(branch_id=branch)
        return qs
