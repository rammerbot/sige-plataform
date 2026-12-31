"""
Contrato de plan: assign → /auth/me refleja plan.code
pytest tests/test_plan_contract.py -q
"""
import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.tenants.models import Tenant
from apps.companies.models import Company
from apps.subscriptions.models import Plan, PlanFeature, Subscription
from apps.permissions.models import Role, UserMembership


def _features(plan, mapping):
    for k, v in mapping.items():
        PlanFeature.objects.update_or_create(
            plan=plan, key=k, defaults={"value": str(v), "description": k}
        )


@pytest.fixture
def plans(db):
    basic, _ = Plan.objects.get_or_create(
        code="basic", defaults={"name": "Básico", "price_monthly": 29, "sort_order": 1}
    )
    pro, _ = Plan.objects.get_or_create(
        code="professional",
        defaults={"name": "Profesional", "price_monthly": 79, "sort_order": 2},
    )
    _features(
        basic,
        {
            "max_companies": 1,
            "max_branches": 1,
            "feature_fiscal_invoicing": "false",
            "feature_digital_emission": "false",
            "feature_non_fiscal_ticket": "true",
        },
    )
    _features(
        pro,
        {
            "max_companies": 1,
            "max_branches": 10,
            "feature_fiscal_invoicing": "true",
            "feature_digital_emission": "true",
            "feature_non_fiscal_ticket": "true",
        },
    )
    return basic, pro


@pytest.fixture
def tenant_company_user(db, plans):
    basic, pro = plans
    tenant = Tenant.objects.create(name="T Contract", slug="t-contract", is_active=True, status=Tenant.STATUS_ACTIVE)
    company = Company.objects.create(
        tenant=tenant, code="C1", legal_name="Contract CA", trade_name="Contract", is_active=True
    )
    Subscription.objects.create(
        tenant=tenant,
        plan=basic,
        status=Subscription.STATUS_ACTIVE,
        billing_cycle=Subscription.BILLING_MONTHLY,
        starts_at=timezone.now(),
        is_active=True,
    )
    user = User.objects.create_user(email="contract@test.local", password="Test1234!")
    role, _ = Role.objects.get_or_create(
        tenant=tenant, company=company, code="owner", defaults={"name": "Owner"}
    )
    UserMembership.objects.create(
        user=user, tenant=tenant, company=company, role=role, is_owner=True, is_active=True
    )
    admin = User.objects.create_user(
        email="padmin@test.local", password="Test1234!", is_platform_admin=True, is_staff=True
    )
    return {
        "tenant": tenant,
        "company": company,
        "user": user,
        "admin": admin,
        "basic": basic,
        "pro": pro,
    }


@pytest.mark.django_db
def test_assign_plan_reflected_in_me(tenant_company_user):
    ctx = tenant_company_user
    client = APIClient()
    client.force_authenticate(user=ctx["admin"])
    r = client.post(
        "/api/v1/platform/subscriptions/assign/",
        {"tenant": str(ctx["tenant"].id), "plan": str(ctx["pro"].id)},
        format="json",
    )
    assert r.status_code in (200, 201), r.content
    assert (r.data.get("plan_code") or r.data.get("plan_name")), r.data

    client.force_authenticate(user=ctx["user"])
    client.credentials(
        HTTP_X_COMPANY_ID=str(ctx["company"].id),
        HTTP_X_TENANT_ID=str(ctx["tenant"].id),
    )
    me = client.get("/api/v1/auth/me/")
    assert me.status_code == 200, me.content
    plan = me.data.get("plan") or {}
    assert plan.get("code") == "professional", plan
    assert plan.get("name")
    assert plan.get("flags", {}).get("fiscal_invoicing") is True


@pytest.mark.django_db
def test_assign_basic_disables_fiscal_flag(tenant_company_user):
    ctx = tenant_company_user
    client = APIClient()
    client.force_authenticate(user=ctx["admin"])
    # first pro
    client.post(
        "/api/v1/platform/subscriptions/assign/",
        {"tenant": str(ctx["tenant"].id), "plan": str(ctx["pro"].id)},
        format="json",
    )
    # then basic
    client.post(
        "/api/v1/platform/subscriptions/assign/",
        {"tenant": str(ctx["tenant"].id), "plan": str(ctx["basic"].id)},
        format="json",
    )
    client.force_authenticate(user=ctx["user"])
    client.credentials(
        HTTP_X_COMPANY_ID=str(ctx["company"].id),
        HTTP_X_TENANT_ID=str(ctx["tenant"].id),
    )
    me = client.get("/api/v1/auth/me/")
    plan = me.data.get("plan") or {}
    assert plan.get("code") == "basic", plan
    assert plan.get("flags", {}).get("fiscal_invoicing") is False


@pytest.mark.django_db
def test_only_one_active_subscription_after_assign(tenant_company_user):
    ctx = tenant_company_user
    client = APIClient()
    client.force_authenticate(user=ctx["admin"])
    client.post(
        "/api/v1/platform/subscriptions/assign/",
        {"tenant": str(ctx["tenant"].id), "plan": str(ctx["pro"].id)},
        format="json",
    )
    client.post(
        "/api/v1/platform/subscriptions/assign/",
        {"tenant": str(ctx["tenant"].id), "plan": str(ctx["basic"].id)},
        format="json",
    )
    active = Subscription.objects.filter(
        tenant=ctx["tenant"], is_active=True, status=Subscription.STATUS_ACTIVE
    )
    assert active.count() == 1
    assert active.first().plan.code == "basic"
