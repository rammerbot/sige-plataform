from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction, IntegrityError
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from apps.core.permissions import IsPlatformAdmin
from apps.tenants.models import Tenant
from apps.companies.models import Company
from apps.subscriptions.models import Plan, Subscription
from apps.permissions.models import UserMembership

User = get_user_model()


class PlatformTenantViewSet(viewsets.ModelViewSet):
    """CRUD de tenants para superusuarios."""
    permission_classes = [IsAuthenticated, IsPlatformAdmin]
    queryset = Tenant.objects.all()

    def get_serializer_class(self):
        from apps.tenants.serializers import TenantSerializer
        return TenantSerializer



    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        tenant = self.get_object()
        tenant.status = Tenant.STATUS_SUSPENDED
        tenant.save(update_fields=["status"])
        return Response({"status": "suspended"})

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        tenant = self.get_object()
        tenant.status = Tenant.STATUS_ACTIVE
        tenant.save(update_fields=["status"])
        return Response({"status": "active"})

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        tenant = self.get_object()
        tenant.status = Tenant.STATUS_CANCELLED
        tenant.save(update_fields=["status"])
        return Response({"status": "cancelled"})


class PlatformCompanyViewSet(viewsets.ModelViewSet):
    """CRUD de empresas para superusuarios."""
    permission_classes = [IsAuthenticated, IsPlatformAdmin]
    queryset = Company.objects.all().select_related("tenant")

    def get_serializer_class(self):
        from apps.companies.serializers import CompanySerializer
        return CompanySerializer

    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        company = self.get_object()
        company.is_active = False
        company.save(update_fields=["is_active"])
        return Response({"status": "suspended"})

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        company = self.get_object()
        company.is_active = True
        company.save(update_fields=["is_active"])
        return Response({"status": "active"})


class PlatformPlanViewSet(viewsets.ModelViewSet):
    """CRUD de planes para superusuarios."""
    permission_classes = [IsAuthenticated, IsPlatformAdmin]
    queryset = Plan.objects.all()

    def get_serializer_class(self):
        from apps.tenants.serializers import PlanSerializer
        return PlanSerializer


class PlatformUserViewSet(viewsets.ModelViewSet):
    """Gestión de usuarios de plataforma."""
    permission_classes = [IsAuthenticated, IsPlatformAdmin]
    queryset = User.objects.all()

    def get_serializer_class(self):
        from apps.accounts.serializers import UserSerializer
        return UserSerializer


    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        user = self.get_object()
        user.is_active = False
        user.save(update_fields=["is_active"])
        return Response({"status": "suspended"})

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        user = self.get_object()
        user.is_active = True
        user.save(update_fields=["is_active"])
        return Response({"status": "active"})

    @action(detail=False, methods=["post"], url_path="create-tenant-admin")
    def create_tenant_admin(self, request):
        """Crea un tenant, su empresa principal y el usuario administrador."""
        data = request.data
        tenant_name = data.get("tenant_name")
        company_name = data.get("company_name")
        admin_email = data.get("admin_email")
        admin_password = data.get("admin_password")
        plan_id = data.get("plan_id")

        if not all([tenant_name, company_name, admin_email, admin_password]):
            return Response(
                {"detail": "tenant_name, company_name, admin_email y admin_password son obligatorios"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            import uuid as uuid_mod
            from django.utils import timezone

            slug_base = tenant_name.lower().replace(" ", "-")[:40]
            slug = f"{slug_base}-{uuid_mod.uuid4().hex[:6]}"
            tenant = Tenant.objects.create(
                name=tenant_name,
                slug=slug,
                status="active",
                email=admin_email,
            )
            code = (company_name[:6].upper().replace(" ", "") or "EMP") + "-" + uuid_mod.uuid4().hex[:4].upper()
            tax_id = data.get("tax_id") or f"J-{uuid_mod.uuid4().hex[:10].upper()}"
            company = Company.objects.create(
                tenant=tenant,
                legal_name=company_name,
                trade_name=data.get("trade_name") or company_name,
                code=code,
                tax_id=tax_id,
                taxpayer_type=data.get("taxpayer_type") or "ordinary",
                economic_activity=data.get("economic_activity") or "",
                address=data.get("address") or "",
                state=data.get("state") or "",
                city=data.get("city") or "",
                phone=data.get("phone") or "",
                email=data.get("company_email") or admin_email,
            )
            user = User.objects.create_user(
                email=admin_email,
                password=admin_password,
                first_name=data.get("admin_first_name", ""),
                last_name=data.get("admin_last_name", ""),
            )
            UserMembership.objects.create(
                user=user,
                tenant=tenant,
                company=company,
                is_owner=True,
            )
            if plan_id:
                plan = Plan.objects.filter(id=plan_id).first()
                if plan:
                    Subscription.objects.create(
                        tenant=tenant,
                        plan=plan,
                        status="active",
                        starts_at=timezone.now(),
                    )
            return Response(
                {
                    "tenant_id": str(tenant.id),
                    "company_id": str(company.id),
                    "user_id": str(user.id),
                    "admin_email": admin_email,
                },
                status=status.HTTP_201_CREATED,
            )
        except IntegrityError as e:
            return Response(
                {"detail": f"Error de integridad: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
