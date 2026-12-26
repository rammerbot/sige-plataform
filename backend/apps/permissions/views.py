from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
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

    @action(detail=False, methods=["post"], url_path="create-user")
    def create_user(self, request):
        """Crea un usuario nuevo y su membresía en la empresa actual."""
        from apps.accounts.models import User
        from apps.permissions.models import UserMembership, Role

        company = getattr(request, "company", None)
        tenant = getattr(request, "tenant", None)
        if not company or not tenant:
            return Response({"detail": "Se requiere X-Company-ID y contexto de tenant."}, status=400)

        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""
        first_name = request.data.get("first_name") or ""
        last_name = request.data.get("last_name") or ""
        role_id = request.data.get("role")

        if not email or not password:
            return Response({"detail": "Email y contraseña son obligatorios."}, status=400)
        if User.objects.filter(email=email).exists():
            return Response({"detail": "Ya existe un usuario con ese email."}, status=400)

        user = User.objects.create_user(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
        )
        role = None
        if role_id:
            role = Role.objects.filter(id=role_id).first()

        membership = UserMembership.objects.create(
            user=user,
            tenant=tenant,
            company=company,
            role=role,
            is_active=True,
        )
        return Response(UserMembershipSerializer(membership).data, status=201)
