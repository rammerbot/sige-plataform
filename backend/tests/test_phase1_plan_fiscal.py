"""
Fase 1 — Datos y reglas: planes, límites y facturación.
Ejecutar: pytest backend/tests/test_phase1_plan_fiscal.py -q
"""
import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.subscriptions.models import Plan, PlanFeature, Subscription
from apps.subscriptions.plan_enforcement import PlanEnforcementService, SAFE_DEFAULTS


def _set_features(plan, mapping):
    for key, value in mapping.items():
        PlanFeature.objects.update_or_create(
            plan=plan, key=key, defaults={"value": str(value), "description": key}
        )


@pytest.fixture
def tenant_basic(db, django_user_model):
    from apps.tenants.models import Tenant
    tenant = Tenant.objects.create(name="T Basic", slug="t-basic", is_active=True)
    plan, _ = Plan.objects.get_or_create(
        code="basic",
        defaults={"name": "Básico", "price_monthly": 29, "sort_order": 1},
    )
    _set_features(
        plan,
        {
            "max_companies": 1,
            "max_branches": 1,
            "max_warehouses": 1,
            "max_users": 5,
            "feature_fiscal_invoicing": "false",
            "feature_non_fiscal_ticket": "true",
            "feature_credit_debit_notes": "false",
            "feature_digital_emission": "false",
        },
    )
    Subscription.objects.create(
        tenant=tenant,
        plan=plan,
        status=Subscription.STATUS_ACTIVE,
        billing_cycle=getattr(Subscription, "BILLING_MONTHLY", "monthly"),
        starts_at=timezone.now(),
        is_active=True,
    )
    return tenant


@pytest.fixture
def tenant_pro(db):
    from apps.tenants.models import Tenant
    tenant = Tenant.objects.create(name="T Pro", slug="t-pro", is_active=True)
    plan, _ = Plan.objects.get_or_create(
        code="professional",
        defaults={"name": "Profesional", "price_monthly": 79, "sort_order": 2},
    )
    _set_features(
        plan,
        {
            "max_companies": 1,
            "max_branches": 10,
            "max_warehouses": 15,
            "max_users": 25,
            "feature_fiscal_invoicing": "true",
            "feature_non_fiscal_ticket": "true",
            "feature_credit_debit_notes": "true",
            "feature_digital_emission": "true",
            "max_fiscal_docs_month": 2000,
        },
    )
    Subscription.objects.create(
        tenant=tenant,
        plan=plan,
        status=Subscription.STATUS_ACTIVE,
        billing_cycle=getattr(Subscription, "BILLING_MONTHLY", "monthly"),
        starts_at=timezone.now(),
        is_active=True,
    )
    return tenant


@pytest.mark.django_db
def test_basic_limits_no_fiscal(tenant_basic):
    lim = PlanEnforcementService.get_limits(tenant_basic)
    assert lim.max_companies == 1
    assert lim.max_branches == 1
    assert lim.max_warehouses == 1
    assert lim.allow_fiscal_invoicing is False
    assert lim.allow_non_fiscal_ticket is True
    assert lim.allow_digital_emission is False
    with pytest.raises(ValidationError):
        PlanEnforcementService.assert_can_issue_fiscal(tenant_basic)
    with pytest.raises(ValidationError):
        PlanEnforcementService.assert_can_use_digital_emission(tenant_basic)
    PlanEnforcementService.assert_can_issue_ticket(tenant_basic)  # no raise


@pytest.mark.django_db
def test_pro_allows_fiscal_and_digital(tenant_pro):
    lim = PlanEnforcementService.get_limits(tenant_pro)
    assert lim.allow_fiscal_invoicing is True
    assert lim.allow_digital_emission is True
    assert lim.allow_credit_debit_notes is True
    PlanEnforcementService.assert_can_issue_fiscal(tenant_pro)
    PlanEnforcementService.assert_can_use_digital_emission(tenant_pro)


@pytest.mark.django_db
def test_company_limit_basic(tenant_basic):
    from apps.companies.models import Company
    Company.objects.create(
        tenant=tenant_basic, code="C1", legal_name="Empresa 1 CA", trade_name="Empresa 1", is_active=True
    )
    with pytest.raises(ValidationError):
        PlanEnforcementService.assert_can_create_company(tenant_basic)


@pytest.mark.django_db
def test_branch_limit_basic(tenant_basic):
    from apps.companies.models import Company
    from apps.branches.models import Branch
    company = Company.objects.create(
        tenant=tenant_basic, code="C1", legal_name="Empresa 1 CA", trade_name="Empresa 1", is_active=True
    )
    Branch.objects.create(
        tenant=tenant_basic, company=company, code="B1", name="Suc 1", is_active=True
    )
    with pytest.raises(ValidationError):
        PlanEnforcementService.assert_can_create_branch(company)
