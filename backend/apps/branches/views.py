from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from apps.core.tenant_resolve import resolve_tenant_context
from apps.branches.models import Branch
from apps.branches.serializers import BranchSerializer
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember


class BranchViewSet(viewsets.ModelViewSet):
    """Sucursales filtradas por empresa del contexto o del usuario."""

    serializer_class = BranchSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]
    lookup_field = "id"
    search_fields = ["code", "name", "city"]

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

        from django.db.models import Q
        memberships = user.memberships.filter(is_active=True)
        company_ids = list(
            memberships.exclude(company__isnull=True).values_list("company_id", flat=True)
        )
        tenant_ids = list(
            memberships.filter(company__isnull=True).values_list("tenant_id", flat=True)
        )
        return qs.filter(Q(company_id__in=company_ids) | Q(tenant_id__in=tenant_ids))

    def perform_create(self, serializer):
        resolve_tenant_context(self.request)
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        from apps.subscriptions.plan_enforcement import PlanEnforcementService
        PlanEnforcementService.assert_can_create_branch(company)
        # 1 almacén por defecto: validar cupo de almacenes del plan
        PlanEnforcementService.assert_can_create_warehouse(company)
        branch = serializer.save(
            company=company,
            tenant=company.tenant,
            created_by=self.request.user,
        )
        # Almacén por defecto de la sucursal
        from apps.warehouses.models import Warehouse
        Warehouse.objects.get_or_create(
            company=company,
            branch=branch,
            code=f"{branch.code}-MAIN",
            defaults={
                "tenant": company.tenant,
                "name": f"Almacén {branch.name}",
                "is_default": True,
                "allows_sales": True,
                "created_by": self.request.user,
            },
        )

    def perform_update(self, serializer):
        resolve_tenant_context(self.request)
        serializer.save()

    def perform_destroy(self, instance):
        # Soft delete
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])
