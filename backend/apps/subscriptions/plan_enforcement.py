"""
Plan Enforcement – Bloque A Punto 1
Enforcement estricto de límites de plan (usuarios, sucursales, almacenes, módulos).

Se invoca desde:
- Middleware / decoradores de vistas
- Señales de creación de Branch, Warehouse, UserMembership
- Permission checks de módulos

Nunca se permite exceder los límites del plan activo.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Set
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Q


@dataclass
class PlanLimits:
    max_companies: int
    max_branches: int
    max_warehouses: int
    max_users: int
    max_cash_registers: int
    allowed_modules: Set[str]
    allow_multi_company: bool
    allow_api: bool
    allow_advanced_reports: bool
    allow_production: bool
    allow_pos: bool


# Defaults seguros cuando no hay plan o plan sin features
SAFE_DEFAULTS = PlanLimits(
    max_companies=1,
    max_branches=1,
    max_warehouses=1,
    max_users=3,
    max_cash_registers=1,
    allowed_modules={"core", "catalog", "inventory", "sales", "customers", "suppliers"},
    allow_multi_company=False,
    allow_api=False,
    allow_advanced_reports=False,
    allow_production=False,
    allow_pos=True,
)


class PlanEnforcementService:
    """Servicio central de enforcement de límites de plan SaaS."""

    MODULE_MAP = {
        "pos": "allow_pos",
        "production": "allow_production",
        "reports": "allow_advanced_reports",
        "api": "allow_api",
        "analytics": "allow_advanced_reports",
        "marketing": "marketing",
        "integrations": "integrations",
        "commissions": "commissions",
    }

    @classmethod
    def get_active_subscription(cls, tenant):
        """Obtiene la suscripción activa o en trial del tenant."""
        from apps.subscriptions.models import Subscription

        return (
            Subscription.objects.filter(
                tenant=tenant,
                status__in=["active", "trial", "grace"],
            )
            .select_related("plan")
            .prefetch_related("plan__features")
            .order_by("-started_at")
            .first()
        )

    @classmethod
    def get_limits(cls, tenant) -> PlanLimits:
        """Resuelve los límites efectivos del tenant."""
        sub = cls.get_active_subscription(tenant)
        if not sub or not sub.plan:
            return SAFE_DEFAULTS

        plan = sub.plan
        features = {f.code: f.value for f in plan.features.all()}

        def _int(key, default):
            try:
                return int(features.get(key, default))
            except (TypeError, ValueError):
                return default

        def _bool(key, default=False):
            val = features.get(key, default)
            if isinstance(val, bool):
                return val
            return str(val).lower() in ("1", "true", "yes", "on")

        allowed = set()
        for f in plan.features.all():
            if f.feature_type == "module" and f.is_enabled:
                allowed.add(f.code)

        if not allowed:
            allowed = SAFE_DEFAULTS.allowed_modules.copy()

        return PlanLimits(
            max_companies=_int("max_companies", 1),
            max_branches=_int("max_branches", 1),
            max_warehouses=_int("max_warehouses", 1),
            max_users=_int("max_users", 3),
            max_cash_registers=_int("max_cash_registers", 1),
            allowed_modules=allowed,
            allow_multi_company=_bool("allow_multi_company", False),
            allow_api=_bool("allow_api", False),
            allow_advanced_reports=_bool("allow_advanced_reports", False),
            allow_production=_bool("allow_production", False),
            allow_pos=_bool("allow_pos", True),
        )

    @classmethod
    def assert_can_create_company(cls, tenant):
        limits = cls.get_limits(tenant)
        from apps.companies.models import Company

        current = Company.objects.filter(tenant=tenant, is_active=True).count()
        if current >= limits.max_companies:
            raise ValidationError(
                f"Límite de empresas del plan alcanzado ({limits.max_companies}). "
                "Actualice su plan para agregar más empresas."
            )

    @classmethod
    def assert_can_create_branch(cls, company):
        limits = cls.get_limits(company.tenant)
        from apps.branches.models import Branch

        current = Branch.objects.filter(company=company, is_active=True).count()
        if current >= limits.max_branches:
            raise ValidationError(
                f"Límite de sucursales del plan alcanzado ({limits.max_branches}). "
                "Actualice su plan para agregar más sucursales."
            )

    @classmethod
    def assert_can_create_warehouse(cls, company):
        limits = cls.get_limits(company.tenant)
        from apps.warehouses.models import Warehouse

        current = Warehouse.objects.filter(company=company, is_active=True).count()
        if current >= limits.max_warehouses:
            raise ValidationError(
                f"Límite de almacenes del plan alcanzado ({limits.max_warehouses}). "
                "Actualice su plan para agregar más almacenes."
            )

    @classmethod
    def assert_can_add_user(cls, tenant):
        limits = cls.get_limits(tenant)
        from apps.permissions.models import UserMembership

        current = (
            UserMembership.objects.filter(tenant=tenant, is_active=True)
            .values("user")
            .distinct()
            .count()
        )
        if current >= limits.max_users:
            raise ValidationError(
                f"Límite de usuarios del plan alcanzado ({limits.max_users}). "
                "Actualice su plan para agregar más usuarios."
            )

    @classmethod
    def assert_can_create_cash_register(cls, company):
        limits = cls.get_limits(company.tenant)
        from apps.cash_registers.models import CashRegister

        current = CashRegister.objects.filter(company=company, is_active=True).count()
        if current >= limits.max_cash_registers:
            raise ValidationError(
                f"Límite de cajas del plan alcanzado ({limits.max_cash_registers}). "
                "Actualice su plan para agregar más cajas."
            )

    @classmethod
    def assert_module_allowed(cls, tenant, module_code: str):
        """Bloquea el acceso a un módulo si el plan no lo incluye."""
        limits = cls.get_limits(tenant)

        # Módulos core siempre permitidos
        core = {"core", "accounts", "companies", "branches", "warehouses", "permissions"}
        if module_code in core:
            return

        if module_code == "pos" and not limits.allow_pos:
            raise PermissionDenied("El módulo POS no está incluido en su plan actual.")

        if module_code == "production" and not limits.allow_production:
            raise PermissionDenied("El módulo de Producción no está incluido en su plan actual.")

        if module_code in ("reports", "analytics") and not limits.allow_advanced_reports:
            raise PermissionDenied("Los reportes avanzados no están incluidos en su plan actual.")

        if module_code == "api" and not limits.allow_api:
            raise PermissionDenied("El acceso API no está incluido en su plan actual.")

        if limits.allowed_modules and module_code not in limits.allowed_modules:
            # Si el plan define lista explícita de módulos, respetarla
            if module_code not in limits.allowed_modules:
                raise PermissionDenied(
                    f"El módulo '{module_code}' no está incluido en su plan actual."
                )

    @classmethod
    def get_usage_summary(cls, tenant) -> dict:
        """Resumen de uso vs límites (útil para dashboard y UI de upgrade)."""
        limits = cls.get_limits(tenant)
        from apps.companies.models import Company
        from apps.branches.models import Branch
        from apps.warehouses.models import Warehouse
        from apps.permissions.models import UserMembership
        from apps.cash_registers.models import CashRegister

        companies = Company.objects.filter(tenant=tenant, is_active=True).count()
        branches = Branch.objects.filter(company__tenant=tenant, is_active=True).count()
        warehouses = Warehouse.objects.filter(company__tenant=tenant, is_active=True).count()
        users = (
            UserMembership.objects.filter(tenant=tenant, is_active=True)
            .values("user")
            .distinct()
            .count()
        )
        cash = CashRegister.objects.filter(company__tenant=tenant, is_active=True).count()

        return {
            "companies": {"used": companies, "max": limits.max_companies},
            "branches": {"used": branches, "max": limits.max_branches},
            "warehouses": {"used": warehouses, "max": limits.max_warehouses},
            "users": {"used": users, "max": limits.max_users},
            "cash_registers": {"used": cash, "max": limits.max_cash_registers},
            "modules": sorted(limits.allowed_modules),
            "flags": {
                "multi_company": limits.allow_multi_company,
                "api": limits.allow_api,
                "advanced_reports": limits.allow_advanced_reports,
                "production": limits.allow_production,
                "pos": limits.allow_pos,
            },
        }
