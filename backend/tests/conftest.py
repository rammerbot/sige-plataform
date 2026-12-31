"""Fixtures compartidos para pruebas de aislamiento multiempresa."""
import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.tenants.models import Tenant
from apps.subscriptions.models import Plan, Subscription
from apps.companies.models import Company, CompanySettings
from apps.branches.models import Branch
from apps.warehouses.models import Warehouse
from apps.permissions.models import Role, UserMembership


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def plan(db):
    return Plan.objects.create(
        code="basic",
        name="Plan Básico",
        price_monthly=29,
        price_yearly=290,
        currency="USD",
    )


@pytest.fixture
def tenant_a(db, plan):
    t = Tenant.objects.create(
        name="Empresa Alpha CA",
        slug="alpha",
        tax_id="J-12345678-0",
        status=Tenant.STATUS_ACTIVE,
    )
    Subscription.objects.create(
        tenant=t,
        plan=plan,
        status=Subscription.STATUS_ACTIVE,
        starts_at=timezone.now(),
    )
    return t


@pytest.fixture
def tenant_b(db, plan):
    t = Tenant.objects.create(
        name="Empresa Beta CA",
        slug="beta",
        tax_id="J-87654321-0",
        status=Tenant.STATUS_ACTIVE,
    )
    Subscription.objects.create(
        tenant=t,
        plan=plan,
        status=Subscription.STATUS_ACTIVE,
        starts_at=timezone.now(),
    )
    return t


@pytest.fixture
def company_a(db, tenant_a):
    c = Company.objects.create(
        tenant=tenant_a,
        code="ALPHA-HQ",
        legal_name="Alpha Comercial CA",
        trade_name="Alpha",
        tax_id="J-12345678-0",
    )
    CompanySettings.objects.create(company=c)
    return c


@pytest.fixture
def company_b(db, tenant_b):
    c = Company.objects.create(
        tenant=tenant_b,
        code="BETA-HQ",
        legal_name="Beta Distribuciones CA",
        trade_name="Beta",
        tax_id="J-87654321-0",
    )
    CompanySettings.objects.create(company=c)
    return c


@pytest.fixture
def branch_a(db, company_a):
    return Branch.objects.create(
        tenant=company_a.tenant,
        company=company_a,
        code="SUC-01",
        name="Sucursal Principal Alpha",
        is_main=True,
    )


@pytest.fixture
def branch_b(db, company_b):
    return Branch.objects.create(
        tenant=company_b.tenant,
        company=company_b,
        code="SUC-01",
        name="Sucursal Principal Beta",
        is_main=True,
    )


@pytest.fixture
def warehouse_a(db, branch_a):
    return Warehouse.objects.create(
        tenant=branch_a.tenant,
        company=branch_a.company,
        branch=branch_a,
        code="ALM-01",
        name="Almacén General",
        is_default=True,
    )


@pytest.fixture
def user_a(db, tenant_a, company_a):
    user = User.objects.create_user(
        email="admin@alpha.com",
        password="TestPass123!",
        first_name="Admin",
        last_name="Alpha",
    )
    role = Role.objects.create(
        tenant=tenant_a,
        company=company_a,
        code="owner",
        name="Propietario",
    )
    UserMembership.objects.create(
        user=user,
        tenant=tenant_a,
        company=company_a,
        role=role,
        is_owner=True,
    )
    return user


@pytest.fixture
def user_b(db, tenant_b, company_b):
    user = User.objects.create_user(
        email="admin@beta.com",
        password="TestPass123!",
        first_name="Admin",
        last_name="Beta",
    )
    role = Role.objects.create(
        tenant=tenant_b,
        company=company_b,
        code="owner",
        name="Propietario",
    )
    UserMembership.objects.create(
        user=user,
        tenant=tenant_b,
        company=company_b,
        role=role,
        is_owner=True,
    )
    return user


@pytest.fixture
def platform_admin(db):
    return User.objects.create_superuser(
        email="platform@example.local",
        password="PlatformPass123!",
    )
