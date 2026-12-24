from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember
from apps.catalog.views import CompanyScopedMixin
from apps.permissions.models import Permission, Role, UserMembership
from apps.permissions.serializers import PermissionSerializer, RoleSerializer, UserMembershipSerializer


class PermissionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PermissionSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]
    queryset = Permission.objects.all().order_by("module", "code")
    filterset_fields = ["module"]


class RoleViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = RoleSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_queryset(self):
        company = getattr(self.request, "company", None)
        qs = Role.objects.prefetch_related("permissions")
        if company:
            return qs.filter(company=company) | qs.filter(tenant=company.tenant, company__isnull=True)
        return qs.none()

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant)


class UserMembershipViewSet(viewsets.ModelViewSet):
    serializer_class = UserMembershipSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]
    filterset_fields = ["company", "role", "user"]

    def get_queryset(self):
        tenant = getattr(self.request, "tenant", None)
        if not tenant:
            return UserMembership.objects.none()
        return UserMembership.objects.filter(tenant=tenant).select_related("user", "role", "company")
