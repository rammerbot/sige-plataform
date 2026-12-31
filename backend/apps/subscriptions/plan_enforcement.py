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
    # Facturación (SaaS)
    allow_fiscal_invoicing: bool = False
    allow_non_fiscal_ticket: bool = True
    allow_credit_debit_notes: bool = False
    allow_digital_emission: bool = False
    max_fiscal_docs_month: int = 0  # 0 = ilimitado si allow_fiscal


# Defaults seguros cuando no hay plan o plan sin features
# Sin plan activo: ticket operativo, sin factura fiscal (plan básico implícito)
SAFE_DEFAULTS = PlanLimits(
    max_companies=1,
    max_branches=1,
    max_warehouses=1,
    max_users=3,
    max_cash_registers=2,
    allowed_modules={"core", "catalog", "inventory", "sales", "customers", "suppliers"},
    allow_multi_company=False,
    allow_api=False,
    allow_advanced_reports=False,
    allow_production=False,
    allow_pos=True,
    allow_fiscal_invoicing=False,
    allow_non_fiscal_ticket=True,
    allow_credit_debit_notes=False,
    allow_digital_emission=False,
    max_fiscal_docs_month=0,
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
        """Obtiene la suscripción operativa más reciente del tenant."""
        from apps.subscriptions.models import Subscription

        if tenant is None:
            return None
        tid = getattr(tenant, "pk", tenant)
        sub = (
            Subscription.objects.filter(
                tenant_id=tid,
                is_active=True,
                status__in=["active", "trial", "past_due"],
            )
            .select_related("plan")
            .prefetch_related("plan__features")
            .order_by("-starts_at", "-created_at")
            .first()
        )
        if sub:
            return sub
        # Legacy: activa sin is_active coherente
        return (
            Subscription.objects.filter(tenant_id=tid)
            .exclude(status__in=["cancelled", "suspended"])
            .select_related("plan")
            .prefetch_related("plan__features")
            .order_by("-starts_at", "-created_at")
            .first()
        )

    @classmethod
    def get_limits(cls, tenant) -> PlanLimits:
        """Resuelve los límites efectivos del tenant (PlanFeature key/value)."""
        sub = cls.get_active_subscription(tenant)
        if not sub or not sub.plan:
            return SAFE_DEFAULTS

        plan = sub.plan
        # Modelo real: PlanFeature.key / PlanFeature.value
        features = {}
        for f in plan.features.all():
            k = getattr(f, "key", None) or getattr(f, "code", None)
            if k:
                features[str(k)] = f.value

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

        allowed = SAFE_DEFAULTS.allowed_modules.copy()
        # Módulos habilitados vía feature_* = true
        module_keys = {
            "feature_pos": "pos",
            "feature_api": "api",
            "feature_production": "production",
            "feature_marketing": "marketing",
            "feature_integrations": "integrations",
            "feature_commissions": "commissions",
            "feature_reports": "reports",
            "feature_fiscal_invoicing": "invoicing_fiscal",
        }
        for feat_key, mod in module_keys.items():
            if _bool(feat_key, False):
                allowed.add(mod)
        # Núcleo siempre
        allowed |= {"core", "catalog", "inventory", "sales", "customers", "suppliers"}

        return PlanLimits(
            max_companies=_int("max_companies", 1),
            max_branches=_int("max_branches", 1),
            max_warehouses=_int("max_warehouses", 1),
            max_users=_int("max_users", 3),
            max_cash_registers=_int("max_cash_registers", 1),
            allowed_modules=allowed,
            allow_multi_company=_bool("allow_multi_company", False) or _bool("feature_multi_company", False),
            allow_api=_bool("feature_api", False) or _bool("allow_api", False),
            allow_advanced_reports=_bool("feature_reports", False) or _bool("allow_advanced_reports", False),
            allow_production=_bool("feature_production", False) or _bool("allow_production", False),
            allow_pos=_bool("feature_pos", True) if "feature_pos" in features else _bool("allow_pos", True),
            allow_fiscal_invoicing=_bool("feature_fiscal_invoicing", False),
            allow_non_fiscal_ticket=_bool("feature_non_fiscal_ticket", True),
            allow_credit_debit_notes=_bool("feature_credit_debit_notes", False),
            allow_digital_emission=_bool("feature_digital_emission", False),
            max_fiscal_docs_month=_int("max_fiscal_docs_month", 0),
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
                "fiscal_invoicing": limits.allow_fiscal_invoicing,
                "non_fiscal_ticket": limits.allow_non_fiscal_ticket,
                "credit_debit_notes": limits.allow_credit_debit_notes,
                "digital_emission": limits.allow_digital_emission,
            },
            "fiscal": {
                "max_docs_month": limits.max_fiscal_docs_month,
            },
        }

    @classmethod
    def assert_can_use_digital_emission(cls, tenant):
        """Plan Profesional+: envío a proveedor digital / electrónico."""
        limits = cls.get_limits(tenant)
        if not limits.allow_digital_emission:
            raise ValidationError(
                "Su plan no incluye emisión digital. "
                "Disponible desde el plan Profesional."
            )
        if not limits.allow_fiscal_invoicing:
            raise ValidationError(
                "La emisión digital requiere facturación fiscal activa en el plan."
            )

    @classmethod
    def assert_can_issue_fiscal(cls, tenant):
        """El plan debe permitir facturación fiscal (series is_fiscal / FACT)."""
        limits = cls.get_limits(tenant)
        if not limits.allow_fiscal_invoicing:
            raise ValidationError(
                "Su plan no incluye facturación fiscal. "
                "Puede emitir comprobantes (ticket) o actualizar al plan Profesional/Empresarial."
            )

    @classmethod
    def assert_can_issue_ticket(cls, tenant):
        """Comprobante no fiscal (TICKET)."""
        limits = cls.get_limits(tenant)
        if not limits.allow_non_fiscal_ticket and not limits.allow_fiscal_invoicing:
            raise ValidationError(
                "Su plan no permite emitir documentos de venta. Contacte a soporte."
            )

    @classmethod
    def assert_can_issue_credit_debit_note(cls, tenant):
        limits = cls.get_limits(tenant)
        if not limits.allow_credit_debit_notes:
            raise ValidationError(
                "Su plan no incluye notas de crédito/débito. Actualice su plan."
            )

    @classmethod
    def assert_fiscal_monthly_quota(cls, tenant, company=None):
        """Tope mensual de documentos fiscales (0 = sin tope)."""
        limits = cls.get_limits(tenant)
        if not limits.allow_fiscal_invoicing:
            return
        if not limits.max_fiscal_docs_month or limits.max_fiscal_docs_month <= 0:
            return
        from django.utils import timezone
        from apps.invoicing.models import FiscalDocument, DocumentSeries

        start = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        qs = FiscalDocument.objects.filter(
            tenant=tenant,
            status="issued",
            issued_at__gte=start,
            series__is_fiscal=True,
        )
        if company is not None:
            qs = qs.filter(company=company)
        used = qs.count()
        if used >= limits.max_fiscal_docs_month:
            raise ValidationError(
                f"Límite mensual de documentos fiscales alcanzado ({limits.max_fiscal_docs_month}). "
                "Actualice su plan o espere al próximo periodo."
            )

