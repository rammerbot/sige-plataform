from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction, IntegrityError
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.utils import timezone
from datetime import timedelta
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from apps.core.permissions import IsPlatformAdmin
from apps.tenants.models import Tenant
from apps.companies.models import Company
from apps.subscriptions.models import Plan, PlanFeature, Subscription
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

    def get_queryset(self):
        qs = Company.objects.all().select_related("tenant")
        tenant = self.request.query_params.get("tenant")
        if tenant:
            qs = qs.filter(tenant_id=tenant)
        return qs

    def perform_create(self, serializer):
        from apps.subscriptions.plan_enforcement import PlanEnforcementService
        from django.core.exceptions import ValidationError as DjangoValidationError
        from rest_framework.exceptions import ValidationError as DRFValidationError
        tenant = serializer.validated_data.get("tenant")
        if not tenant:
            raise DRFValidationError({"tenant": "Indique el tenant de la empresa."})
        try:
            PlanEnforcementService.assert_can_create_company(tenant)
        except DjangoValidationError as e:
            raise DRFValidationError(
                e.messages if hasattr(e, "messages") else str(e)
            )
        company = serializer.save(created_by=self.request.user)
        # Sucursal + almacén principal si el plan lo permite
        try:
            PlanEnforcementService.assert_can_create_branch(company)
            from apps.branches.models import Branch
            from apps.warehouses.models import Warehouse
            branch, _ = Branch.objects.get_or_create(
                company=company,
                code="MAIN",
                defaults={
                    "tenant": company.tenant,
                    "name": "Principal",
                    "is_main": True,
                    "is_active": True,
                    "created_by": self.request.user,
                },
            )
            try:
                PlanEnforcementService.assert_can_create_warehouse(company)
                Warehouse.objects.get_or_create(
                    company=company,
                    branch=branch,
                    code="MAIN",
                    defaults={
                        "tenant": company.tenant,
                        "name": "Almacén principal",
                        "is_default": True,
                        "allows_sales": True,
                        "created_by": self.request.user,
                    },
                )
            except DjangoValidationError:
                pass
        except DjangoValidationError:
            pass

    def partial_update(self, request, *args, **kwargs):
        response = super().partial_update(request, *args, **kwargs)
        company = self.get_object()
        settings, _ = company.settings.get_or_create(company=company) if hasattr(company, "settings") else (None, False)
        if settings is None:
            from apps.companies.models import CompanySettings
            settings, _ = CompanySettings.objects.get_or_create(company=company)
        settings_fields = [
            "imprenta_name",
            "imprenta_tax_id",
            "imprenta_authorization",
            "control_assignment_date",
            "fiscal_enabled",
            "default_tax_rate",
        ]
        updated = False
        for f in settings_fields:
            if f in request.data:
                val = request.data[f]
                if f == "fiscal_enabled":
                    val = str(val).lower() in ("1", "true", "yes", "on")
                setattr(settings, f, val if val is not None else getattr(settings, f))
                updated = True
        if updated:
            settings.save()
        return response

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

    @action(detail=True, methods=["get", "patch"], url_path="digital-imprint")
    def digital_imprint(self, request, pk=None):
        """
        Configuración de imprenta digital + rangos de control de series.
        GET  → settings + series fiscales de la empresa
        PATCH → actualiza settings y/o series (rangos de control)
        Body ejemplo:
        {
          "imprenta_name": "...",
          "imprenta_tax_id": "...",
          "imprenta_authorization": "...",
          "control_assignment_date": "2026-01-15",
          "fiscal_enabled": true,
          "default_tax_rate": "16",
          "series": [
            {
              "id": "uuid",
              "control_number_from": 1,
              "control_number_to": 10000,
              "control_number_next": 1,
              "control_identifier": "00",
              "next_number": 1,
              "prefix": "00-"
            }
          ]
        }
        """
        from apps.companies.models import CompanySettings
        from apps.invoicing.models import DocumentSeries

        company = self.get_object()
        settings, _ = CompanySettings.objects.get_or_create(company=company)

        def _series_payload(qs):
            return [
                {
                    "id": str(s.id),
                    "code": s.code,
                    "name": s.name,
                    "document_type": s.document_type,
                    "prefix": s.prefix,
                    "next_number": s.next_number,
                    "padding": s.padding,
                    "is_fiscal": s.is_fiscal,
                    "control_identifier": s.control_identifier,
                    "control_number_from": s.control_number_from,
                    "control_number_to": s.control_number_to,
                    "control_number_next": s.control_number_next,
                    "is_active": s.is_active,
                }
                for s in qs
            ]

        def _settings_payload(st):
            return {
                "fiscal_enabled": st.fiscal_enabled,
                "default_tax_rate": str(st.default_tax_rate),
                "imprenta_name": st.imprenta_name or "",
                "imprenta_tax_id": st.imprenta_tax_id or "",
                "imprenta_authorization": st.imprenta_authorization or "",
                "control_assignment_date": (
                    st.control_assignment_date.isoformat()
                    if st.control_assignment_date
                    else None
                ),
            }

        series_qs = (
            DocumentSeries.objects.filter(company=company)
            .order_by("code")
        )

        if request.method == "GET":
            return Response(
                {
                    "company_id": str(company.id),
                    "company_name": company.trade_name or company.legal_name,
                    "tax_id": company.tax_id or "",
                    "settings": _settings_payload(settings),
                    "series": _series_payload(series_qs),
                }
            )

        # PATCH
        data = request.data or {}
        updated_settings = False
        for f in (
            "imprenta_name",
            "imprenta_tax_id",
            "imprenta_authorization",
            "control_assignment_date",
            "fiscal_enabled",
            "default_tax_rate",
        ):
            if f not in data:
                continue
            val = data[f]
            if f == "fiscal_enabled":
                val = str(val).lower() in ("1", "true", "yes", "on")
            elif f == "control_assignment_date":
                if not val:
                    val = None
            elif f == "default_tax_rate" and val is not None and val != "":
                from decimal import Decimal
                val = Decimal(str(val))
            setattr(settings, f, val)
            updated_settings = True
        if updated_settings:
            settings.save()

        series_updates = data.get("series") or []
        series_errors = []
        for row in series_updates:
            sid = row.get("id")
            if not sid:
                continue
            try:
                ser = DocumentSeries.objects.get(pk=sid, company=company)
            except DocumentSeries.DoesNotExist:
                series_errors.append({"id": sid, "error": "Serie no encontrada"})
                continue
            for field in (
                "control_number_from",
                "control_number_to",
                "control_number_next",
                "control_identifier",
                "next_number",
                "prefix",
                "padding",
            ):
                if field in row and row[field] is not None:
                    setattr(ser, field, row[field])
            # Validación de rango
            if (
                ser.control_number_from is not None
                and ser.control_number_to is not None
                and ser.control_number_from > ser.control_number_to
            ):
                series_errors.append(
                    {
                        "id": sid,
                        "error": "control_number_from no puede ser mayor que control_number_to",
                    }
                )
                continue
            if (
                ser.control_number_next is not None
                and ser.control_number_from is not None
                and ser.control_number_next < ser.control_number_from
            ):
                series_errors.append(
                    {
                        "id": sid,
                        "error": "control_number_next está fuera del rango (menor que from)",
                    }
                )
                continue
            if (
                ser.control_number_next is not None
                and ser.control_number_to is not None
                and ser.control_number_next > ser.control_number_to
            ):
                series_errors.append(
                    {
                        "id": sid,
                        "error": "control_number_next está fuera del rango (mayor que to)",
                    }
                )
                continue
            ser.save()

        series_qs = DocumentSeries.objects.filter(company=company).order_by("code")
        status_code = status.HTTP_200_OK
        payload = {
            "company_id": str(company.id),
            "company_name": company.trade_name or company.legal_name,
            "tax_id": company.tax_id or "",
            "settings": _settings_payload(settings),
            "series": _series_payload(series_qs),
        }
        if series_errors:
            payload["series_errors"] = series_errors
            status_code = status.HTTP_400_BAD_REQUEST
        return Response(payload, status=status_code)


class PlatformPlanViewSet(viewsets.ModelViewSet):
    """CRUD de planes para superusuarios (panel plataforma)."""
    permission_classes = [IsAuthenticated, IsPlatformAdmin]
    queryset = Plan.objects.all().prefetch_related("features")
    filterset_fields = ["is_active", "is_public", "code"]
    search_fields = ["code", "name", "description"]
    ordering_fields = ["sort_order", "name", "price_monthly", "created_at"]
    ordering = ["sort_order", "name"]

    def get_serializer_class(self):
        from apps.tenants.serializers import PlanSerializer
        return PlanSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        # Por defecto mostrar todos (activos e inactivos) para administración
        include_inactive = self.request.query_params.get("include_inactive", "1")
        if include_inactive in ("0", "false", "False"):
            qs = qs.filter(is_active=True)
        return qs

    def perform_destroy(self, instance):
        """Soft-delete: no borra físicamente planes con historial de suscripciones."""
        from apps.subscriptions.models import Subscription
        has_subs = Subscription.objects.filter(plan=instance).exists()
        if has_subs:
            instance.soft_delete(user=self.request.user)
        else:
            instance.features.all().delete()
            instance.delete()

    @action(detail=True, methods=["post"], url_path="restore")
    def restore(self, request, pk=None):
        plan = self.get_object()
        plan.restore(user=request.user)
        from apps.tenants.serializers import PlanSerializer
        return Response(PlanSerializer(plan).data)

    @action(detail=True, methods=["get", "put", "patch"], url_path="features")
    def features(self, request, pk=None):
        """Lista o reemplaza características del plan (key/value)."""
        plan = self.get_object()
        from apps.tenants.serializers import PlanFeatureSerializer

        if request.method == "GET":
            return Response(PlanFeatureSerializer(plan.features.all(), many=True).data)

        # PUT/PATCH: body = [{key, value, description?}, ...] o {key: value}
        items = request.data
        if isinstance(items, dict) and "features" in items:
            items = items["features"]
        if isinstance(items, dict):
            items = [{"key": k, "value": str(v)} for k, v in items.items()]
        if not isinstance(items, list):
            return Response(
                {"detail": "Envíe una lista de {key, value} o un objeto key→value."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        for row in items:
            key = row.get("key")
            if not key:
                continue
            PlanFeature.objects.update_or_create(
                plan=plan,
                key=key,
                defaults={
                    "value": str(row.get("value", "")),
                    "description": row.get("description") or "",
                },
            )
        return Response(PlanFeatureSerializer(plan.features.all(), many=True).data)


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
            from apps.permissions.models import Permission, Role, RolePermission
            from apps.permissions.enforcement import PERMISSION_CATALOG

            # Asegurar catálogo de permisos y rol propietario con todos
            for code, name in PERMISSION_CATALOG:
                module = code.split(".")[0] if "." in code else "core"
                Permission.objects.get_or_create(
                    code=code, defaults={"name": name, "module": module}
                )
            owner_role, _ = Role.objects.get_or_create(
                tenant=tenant,
                company=company,
                code="owner",
                defaults={"name": "Propietario", "description": "Acceso total a la empresa"},
            )
            for perm in Permission.objects.all():
                RolePermission.objects.get_or_create(role=owner_role, permission=perm)

            UserMembership.objects.create(
                user=user,
                tenant=tenant,
                company=company,
                role=owner_role,
                is_owner=True,
            )
            if plan_id:
                plan = Plan.objects.filter(id=plan_id).first()
                if plan:
                    Subscription.objects.create(
                        tenant=tenant,
                        plan=plan,
                        status=Subscription.STATUS_ACTIVE,
                        billing_cycle=Subscription.BILLING_MONTHLY,
                        starts_at=timezone.now(),
                        is_active=True,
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



class PlatformSubscriptionViewSet(viewsets.ModelViewSet):
    """Suscripciones tenant↔plan (asignar / cambiar plan)."""
    permission_classes = [IsAuthenticated, IsPlatformAdmin]
    queryset = (
        Subscription.objects.all()
        .select_related("tenant", "plan")
        .order_by("-starts_at")
    )

    def get_serializer_class(self):
        from apps.tenants.serializers import SubscriptionSerializer
        return SubscriptionSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        tenant = self.request.query_params.get("tenant")
        if tenant:
            qs = qs.filter(tenant_id=tenant)
        return qs

    def perform_create(self, serializer):
        from django.utils import timezone
        # Desactivar otras activas del mismo tenant
        tenant = serializer.validated_data.get("tenant")
        plan = serializer.validated_data.get("plan")
        plan_id = serializer.validated_data.get("plan_id") or (plan.id if plan else None)
        if tenant:
            from django.utils import timezone as _tz
            Subscription.objects.filter(tenant=tenant).exclude(
                status=Subscription.STATUS_CANCELLED
            ).update(
                status=Subscription.STATUS_CANCELLED,
                is_active=False,
                cancelled_at=_tz.now(),
            )
        sub = serializer.save(
            starts_at=serializer.validated_data.get("starts_at") or timezone.now(),
            status=serializer.validated_data.get("status") or Subscription.STATUS_ACTIVE,
            is_active=True,
        )
        return sub

    @action(detail=False, methods=["post"], url_path="assign")
    def assign(self, request):
        """
        Asigna o cambia el plan de un tenant.
        Body: { "tenant": uuid, "plan": uuid }  o plan_id / plan code
        """
        from django.utils import timezone
        tenant_id = request.data.get("tenant")
        plan_id = request.data.get("plan") or request.data.get("plan_id")
        plan_code = request.data.get("plan_code")
        if not tenant_id:
            return Response({"tenant": "Requerido"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            tenant = Tenant.objects.get(pk=tenant_id)
        except Tenant.DoesNotExist:
            return Response({"tenant": "No encontrado"}, status=status.HTTP_404_NOT_FOUND)
        plan = None
        if plan_id:
            plan = Plan.objects.filter(pk=plan_id).first()
        elif plan_code:
            plan = Plan.objects.filter(code=plan_code).first()
        if not plan:
            return Response({"plan": "Plan no encontrado"}, status=status.HTTP_400_BAD_REQUEST)

        # Cerrar cualquier suscripción previa (evita varias "activas")
        Subscription.objects.filter(tenant=tenant).exclude(
            status=Subscription.STATUS_CANCELLED
        ).update(
            status=Subscription.STATUS_CANCELLED,
            is_active=False,
            cancelled_at=timezone.now(),
        )

        sub = Subscription.objects.create(
            tenant=tenant,
            plan=plan,
            status=Subscription.STATUS_ACTIVE,
            billing_cycle=Subscription.BILLING_MONTHLY,
            starts_at=timezone.now(),
            is_active=True,
        )
        from apps.tenants.serializers import SubscriptionSerializer
        return Response(
            {
                **SubscriptionSerializer(sub).data,
                "plan_code": plan.code,
                "plan_name": plan.name,
                "tenant_id": str(tenant.id),
                "message": f"Plan «{plan.name}» asignado al tenant «{tenant.name}».",
            },
            status=status.HTTP_201_CREATED,
        )



class PlatformStatsViewSet(viewsets.ViewSet):
    """Dashboard de plataforma: tenants, empresas, planes e insights."""
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    def list(self, request):
        from apps.tenants.models import Tenant
        from apps.companies.models import Company, CompanySettings
        from apps.subscriptions.models import Plan, Subscription
        from django.contrib.auth import get_user_model

        User = get_user_model()
        now = timezone.now()
        days = int(request.query_params.get("days") or 30)
        days = max(7, min(days, 365))
        since = now - timedelta(days=days)

        tenants_qs = Tenant.objects.all()
        companies_qs = Company.objects.all()
        subs_qs = Subscription.objects.filter(is_active=True).exclude(
            status=Subscription.STATUS_CANCELLED
        )

        totals = {
            "tenants": tenants_qs.count(),
            "tenants_active": tenants_qs.filter(
                status=getattr(Tenant, "STATUS_ACTIVE", "active"), is_active=True
            ).count()
            if hasattr(Tenant, "STATUS_ACTIVE")
            else tenants_qs.filter(is_active=True).count(),
            "companies": companies_qs.count(),
            "companies_active": companies_qs.filter(is_active=True).count(),
            "users": User.objects.filter(is_active=True).count(),
            "subscriptions_active": subs_qs.filter(
                status__in=["active", "trial", "grace"]
            ).count(),
            "plans": Plan.objects.filter(is_active=True).count(),
        }

        # Tenants por estado
        tenants_by_status = list(
            tenants_qs.values("status").annotate(count=Count("id")).order_by("status")
        )

        # Distribución por plan (suscripciones operativas)
        plan_dist = []
        for row in (
            subs_qs.filter(status__in=["active", "trial", "grace"])
            .values("plan_id", "plan__code", "plan__name")
            .annotate(tenants=Count("tenant", distinct=True))
            .order_by("-tenants")
        ):
            plan_dist.append(
                {
                    "plan_id": str(row["plan_id"]),
                    "code": row["plan__code"],
                    "name": row["plan__name"],
                    "tenants": row["tenants"],
                }
            )

        # Empresas por plan del tenant (via suscripción activa)
        companies_by_plan = []
        for p in Plan.objects.filter(is_active=True).order_by("sort_order", "code"):
            tenant_ids = list(
                Subscription.objects.filter(
                    plan=p,
                    is_active=True,
                    status__in=["active", "trial", "grace"],
                ).values_list("tenant_id", flat=True)
            )
            n_co = Company.objects.filter(tenant_id__in=tenant_ids).count() if tenant_ids else 0
            n_tn = len(set(tenant_ids))
            companies_by_plan.append(
                {
                    "code": p.code,
                    "name": p.name,
                    "tenants": n_tn,
                    "companies": n_co,
                }
            )

        # Fiscal insight
        fiscal_on = CompanySettings.objects.filter(fiscal_enabled=True).count()
        with_imprenta = CompanySettings.objects.exclude(imprenta_name="").count()

        # Serie temporal: altas de tenants y empresas
        tenant_growth = list(
            tenants_qs.filter(created_at__gte=since)
            .annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(count=Count("id"))
            .order_by("day")
        )
        company_growth = list(
            companies_qs.filter(created_at__gte=since)
            .annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(count=Count("id"))
            .order_by("day")
        )
        sub_growth = list(
            Subscription.objects.filter(created_at__gte=since)
            .annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(count=Count("id"))
            .order_by("day")
        )

        def _series(rows):
            return [
                {"date": r["day"].isoformat() if r["day"] else None, "count": r["count"]}
                for r in rows
            ]

        # Merge calendar series for chart
        from collections import defaultdict
        merged = defaultdict(lambda: {"tenants": 0, "companies": 0, "subscriptions": 0})
        for r in tenant_growth:
            if r["day"]:
                merged[r["day"].isoformat()]["tenants"] = r["count"]
        for r in company_growth:
            if r["day"]:
                merged[r["day"].isoformat()]["companies"] = r["count"]
        for r in sub_growth:
            if r["day"]:
                merged[r["day"].isoformat()]["subscriptions"] = r["count"]
        timeline = [
            {"date": d, **merged[d]} for d in sorted(merged.keys())
        ]

        # Insights textuales
        insights = []
        total_sub_tenants = sum(p["tenants"] for p in plan_dist) or 1
        if plan_dist:
            top = plan_dist[0]
            pct = round(100 * top["tenants"] / total_sub_tenants, 1)
            insights.append(
                f"El plan «{top['name']}» concentra {top['tenants']} tenant(s) ({pct}% de suscripciones activas)."
            )
        no_plan = totals["tenants"] - totals["subscriptions_active"]
        if no_plan > 0:
            insights.append(
                f"{no_plan} tenant(s) sin suscripción activa (límites seguros / sin plan)."
            )
        if totals["companies"] and fiscal_on:
            insights.append(
                f"{fiscal_on} de {totals['companies']} empresas con facturación fiscal activada; "
                f"{with_imprenta} con datos de imprenta digital."
            )
        elif totals["companies"]:
            insights.append("Ninguna empresa tiene facturación fiscal activada aún.")
        if timeline:
            last7 = [x for x in timeline if x["date"] and x["date"] >= (now - timedelta(days=7)).date().isoformat()]
            t7 = sum(x["tenants"] for x in last7)
            c7 = sum(x["companies"] for x in last7)
            insights.append(
                f"Últimos 7 días: +{t7} tenant(s), +{c7} empresa(s) nuevas."
            )

        return Response(
            {
                "generated_at": now.isoformat(),
                "days": days,
                "totals": totals,
                "tenants_by_status": tenants_by_status,
                "plan_distribution": plan_dist,
                "companies_by_plan": companies_by_plan,
                "fiscal": {
                    "companies_fiscal_enabled": fiscal_on,
                    "companies_with_imprenta": with_imprenta,
                },
                "growth": {
                    "tenants": _series(tenant_growth),
                    "companies": _series(company_growth),
                    "subscriptions": _series(sub_growth),
                    "timeline": timeline,
                },
                "insights": insights,
            }
        )
