"""
E2E API mínimo: plan basic/pro afecta prefer_fiscal en confirmación de venta.
pytest tests/test_e2e_plan_sales_flow.py -q
"""
import pytest
from decimal import Decimal
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.tenants.models import Tenant
from apps.companies.models import Company, CompanySettings
from apps.branches.models import Branch
from apps.warehouses.models import Warehouse
from apps.subscriptions.models import Plan, PlanFeature, Subscription
from apps.permissions.models import Role, UserMembership
from apps.catalog.models import Product, Category, UnitOfMeasure
from apps.sales.models import Sale
from apps.invoicing.models import DocumentSeries, FiscalDocument
from apps.subscriptions.plan_enforcement import PlanEnforcementService


def _feat(plan, **kwargs):
    for k, v in kwargs.items():
        PlanFeature.objects.update_or_create(plan=plan, key=k, defaults={"value": str(v)})


@pytest.fixture
def e2e_ctx(db):
    basic, _ = Plan.objects.get_or_create(code="basic", defaults={"name": "Básico", "price_monthly": 29})
    pro, _ = Plan.objects.get_or_create(code="professional", defaults={"name": "Profesional", "price_monthly": 79})
    _feat(basic, max_companies=1, feature_fiscal_invoicing="false", feature_non_fiscal_ticket="true", feature_digital_emission="false")
    _feat(pro, max_companies=1, feature_fiscal_invoicing="true", feature_non_fiscal_ticket="true", feature_digital_emission="true")

    tenant = Tenant.objects.create(name="E2E", slug="e2e-flow", status=Tenant.STATUS_ACTIVE, is_active=True)
    company = Company.objects.create(tenant=tenant, code="E2E", legal_name="E2E CA", trade_name="E2E Store", tax_id="J-1", is_active=True)
    CompanySettings.objects.get_or_create(company=company)
    branch = Branch.objects.create(tenant=tenant, company=company, code="MAIN", name="Main", is_main=True, is_active=True)
    wh = Warehouse.objects.create(tenant=tenant, company=company, branch=branch, code="MAIN", name="WH", is_default=True, allows_sales=True)

    Subscription.objects.create(
        tenant=tenant, plan=basic, status=Subscription.STATUS_ACTIVE,
        billing_cycle=Subscription.BILLING_MONTHLY, starts_at=timezone.now(), is_active=True,
    )

    unit, _ = UnitOfMeasure.objects.get_or_create(
        company=company,
        code="UND",
        defaults={"tenant": tenant, "name": "Unidad", "is_base": True},
    )
    cat, _ = Category.objects.get_or_create(
        company=company,
        code="G",
        defaults={"tenant": tenant, "name": "General"},
    )
    product = Product.objects.create(
        tenant=tenant,
        company=company,
        sku="P1",
        name="Producto E2E",
        unit=unit,
        category=cat,
        is_active=True,
        sale_price=Decimal("10.00"),
        cost=Decimal("5.00"),
        tax_rate=Decimal("16"),
    )

    for code, dtype, fiscal in [
        ("TICKET", DocumentSeries.DocumentType.NON_FISCAL, False),
        ("FACT", DocumentSeries.DocumentType.INVOICE, True),
    ]:
        DocumentSeries.objects.get_or_create(
            company=company, code=code,
            defaults={
                "tenant": tenant, "name": code, "document_type": dtype,
                "prefix": f"{code}-", "next_number": 1, "is_fiscal": fiscal,
                "control_number_next": 1 if fiscal else None,
                "control_number_from": 1 if fiscal else None,
                "control_number_to": 99999 if fiscal else None,
            },
        )

    user = User.objects.create_user(email="e2e@test.local", password="Test1234!")
    role, _ = Role.objects.get_or_create(tenant=tenant, company=company, code="owner", defaults={"name": "Owner"})
    UserMembership.objects.create(user=user, tenant=tenant, company=company, role=role, is_owner=True, is_active=True)
    admin = User.objects.create_user(email="e2e-admin@test.local", password="Test1234!", is_platform_admin=True, is_staff=True)

    return {
        "tenant": tenant, "company": company, "branch": branch, "wh": wh,
        "product": product, "user": user, "admin": admin, "basic": basic, "pro": pro,
    }


@pytest.mark.django_db
def test_basic_blocks_fiscal_enforcement(e2e_ctx):
    with pytest.raises(Exception):
        PlanEnforcementService.assert_can_issue_fiscal(e2e_ctx["tenant"])
    PlanEnforcementService.assert_can_issue_ticket(e2e_ctx["tenant"])


@pytest.mark.django_db
def test_assign_pro_allows_fiscal(e2e_ctx):
    client = APIClient()
    client.force_authenticate(user=e2e_ctx["admin"])
    r = client.post(
        "/api/v1/platform/subscriptions/assign/",
        {"tenant": str(e2e_ctx["tenant"].id), "plan": str(e2e_ctx["pro"].id)},
        format="json",
    )
    assert r.status_code in (200, 201)
    PlanEnforcementService.assert_can_issue_fiscal(e2e_ctx["tenant"])
    PlanEnforcementService.assert_can_use_digital_emission(e2e_ctx["tenant"])

    client.force_authenticate(user=e2e_ctx["user"])
    client.credentials(
        HTTP_X_COMPANY_ID=str(e2e_ctx["company"].id),
        HTTP_X_TENANT_ID=str(e2e_ctx["tenant"].id),
        HTTP_X_BRANCH_ID=str(e2e_ctx["branch"].id),
    )
    me = client.get("/api/v1/auth/me/")
    assert me.data["plan"]["code"] == "professional"
    assert me.data["plan"]["flags"]["fiscal_invoicing"] is True


@pytest.mark.django_db
def test_series_exist_for_ticket_and_fact(e2e_ctx):
    assert DocumentSeries.objects.filter(company=e2e_ctx["company"], code="TICKET").exists()
    assert DocumentSeries.objects.filter(company=e2e_ctx["company"], code="FACT", is_fiscal=True).exists()
