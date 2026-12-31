from apps.security.hardening import LoginRateThrottle
"""Vistas de autenticación y perfil."""
from django.contrib.auth import authenticate
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework_simplejwt.tokens import RefreshToken
from apps.accounts.serializers import (
    EmailTokenObtainPairSerializer,
    UserSerializer,
    MembershipSerializer,
)


class LoginView(TokenObtainPairView):
    serializer_class = EmailTokenObtainPairSerializer
    throttle_classes = [LoginRateThrottle]
    permission_classes = [permissions.AllowAny]


class RefreshView(TokenRefreshView):
    permission_classes = [permissions.AllowAny]


class LoginExplicitView(APIView):
    throttle_classes = [LoginRateThrottle]
    """
    Login explícito email+password (alternativa robusta).
    POST { "email": "...", "password": "..." }
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = (request.data.get("email") or request.data.get("username") or "").strip()
        password = request.data.get("password") or ""
        if not email or not password:
            return Response(
                {"detail": "Email y contraseña son requeridos."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = authenticate(request, email=email, password=password)
        if user is None:
            # Fallback: buscar por email y check_password
            from apps.accounts.models import User
            try:
                user_obj = User.objects.get(email__iexact=email)
            except User.DoesNotExist:
                return Response(
                    {"detail": "Credenciales inválidas."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            if not user_obj.check_password(password):
                return Response(
                    {"detail": "Credenciales inválidas."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            if not user_obj.is_active:
                return Response(
                    {"detail": "Usuario inactivo."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            user = user_obj
        if not user.is_active:
            return Response({"detail": "Usuario inactivo."}, status=status.HTTP_401_UNAUTHORIZED)

        refresh = RefreshToken.for_user(user)
        memberships = user.get_memberships()
        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": UserSerializer(user).data,
            "memberships": MembershipSerializer(memberships, many=True).data,
        })


class MeView(APIView):
    """Perfil del usuario autenticado + membresías y permisos efectivos (V7)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        memberships = user.get_memberships()
        mem_data = MembershipSerializer(memberships, many=True).data
        all_codes = sorted({c for md in mem_data for c in (md.get("permission_codes") or [])})
        # Si hay empresa en contexto, permisos de esa membresía
        company = getattr(request, "company", None)
        company_codes = all_codes
        if company:
            for md in mem_data:
                if str(md.get("company") or "") == str(company.id):
                    company_codes = md.get("permission_codes") or []
                    break
        company = getattr(request, "company", None)
        branch = getattr(request, "branch", None)
        tenant = getattr(request, "tenant", None) or (company.tenant if company else None)

        company_display = None
        if company:
            trade = (getattr(company, "trade_name", None) or "").strip()
            legal = (getattr(company, "legal_name", None) or "").strip()
            company_display = {
                "id": str(company.id),
                "code": company.code,
                "display_name": trade or legal or company.code,
                "trade_name": trade,
                "legal_name": legal,
                "tax_id": getattr(company, "tax_id", "") or "",
                "phone": getattr(company, "phone", "") or "",
                "email": getattr(company, "email", "") or "",
            }

        branch_display = None
        if branch:
            branch_display = {
                "id": str(branch.id),
                "code": branch.code,
                "name": branch.name,
                "is_main": getattr(branch, "is_main", False),
            }

        plan_info = {
            "code": None,
            "name": None,
            "plan_id": None,
            "subscription_id": None,
            "status": None,
            "flags": {},
            "limits": {},
        }
        # Resolver tenant: request → company → primera membresía
        if not tenant and company is not None:
            tenant = getattr(company, "tenant", None)
        if not tenant:
            try:
                first_m = (
                    user.memberships.filter(is_active=True)
                    .select_related("tenant")
                    .first()
                )
                if first_m:
                    tenant = first_m.tenant
            except Exception:
                pass

        if tenant:
            try:
                from apps.subscriptions.models import Subscription
                from apps.subscriptions.plan_enforcement import (
                    PlanEnforcementService,
                    SAFE_DEFAULTS,
                )

                # 1) Suscripción operativa (is_active + no cancelada)
                sub = (
                    Subscription.objects.filter(
                        tenant_id=tenant.pk,
                        is_active=True,
                        status__in=["active", "trial", "past_due"],
                    )
                    .select_related("plan")
                    .order_by("-starts_at", "-created_at")
                    .first()
                )
                # 2) Fallback: cualquier no cancelada (datos legacy)
                if not sub:
                    sub = (
                        Subscription.objects.filter(tenant_id=tenant.pk)
                        .exclude(status="cancelled")
                        .select_related("plan")
                        .order_by("-starts_at", "-created_at")
                        .first()
                    )
                # 3) Último recurso: la más reciente aunque esté cancelada
                #    (solo para diagnóstico; no reactivar)
                if not sub:
                    sub = (
                        Subscription.objects.filter(tenant_id=tenant.pk)
                        .select_related("plan")
                        .order_by("-starts_at", "-created_at")
                        .first()
                    )
                    if sub and sub.status == "cancelled":
                        sub = None  # no usar cancelada como plan activo

                lim = PlanEnforcementService.get_limits(tenant) if sub else SAFE_DEFAULTS
                # Si hay sub pero get_limits falló en features, aún devolver nombre del plan
                plan_info = {
                    "code": sub.plan.code if sub and sub.plan else None,
                    "name": sub.plan.name if sub and sub.plan else None,
                    "plan_id": str(sub.plan_id) if sub and getattr(sub, "plan_id", None) else None,
                    "subscription_id": str(sub.id) if sub else None,
                    "status": sub.status if sub else None,
                    "tenant_id": str(tenant.pk),
                    "flags": {
                        "fiscal_invoicing": lim.allow_fiscal_invoicing,
                        "non_fiscal_ticket": lim.allow_non_fiscal_ticket,
                        "credit_debit_notes": lim.allow_credit_debit_notes,
                        "digital_emission": lim.allow_digital_emission,
                        "pos": lim.allow_pos,
                        "api": lim.allow_api,
                        "multi_company": lim.allow_multi_company,
                        "production": lim.allow_production,
                        "advanced_reports": lim.allow_advanced_reports,
                    },
                    "limits": {
                        "max_companies": lim.max_companies,
                        "max_branches": lim.max_branches,
                        "max_warehouses": lim.max_warehouses,
                        "max_users": lim.max_users,
                        "max_cash_registers": lim.max_cash_registers,
                        "max_fiscal_docs_month": lim.max_fiscal_docs_month,
                    },
                }
            except Exception as exc:
                import logging
                logging.getLogger(__name__).exception(
                    "MeView plan resolve failed for tenant=%s: %s", getattr(tenant, "pk", None), exc
                )
                plan_info["error"] = str(exc)[:200]

        data = {
            "user": UserSerializer(user).data,
            "memberships": mem_data,
            "permission_codes": company_codes,
            "all_permission_codes": all_codes,
            "context": {
                "tenant_id": str(tenant.id) if tenant else None,
                "company_id": str(company.id) if company else None,
                "branch_id": str(branch.id) if branch else None,
            },
            "company_display": company_display,
            "branch_display": branch_display,
            "plan": plan_info,
        }
        return Response(data)
