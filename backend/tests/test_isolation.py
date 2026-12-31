"""
Pruebas de aislamiento multiempresa (RB-001 / CA-01).
Verifican que un usuario de un tenant no puede ver ni operar datos de otro.
"""
import pytest
from django.urls import reverse
from rest_framework import status


@pytest.mark.django_db
class TestAuthentication:
    def test_login_success(self, api_client, user_a):
        response = api_client.post(
            "/api/v1/auth/login/",
            {"email": "admin@alpha.com", "password": "TestPass123!"},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert "access" in response.data
        assert "refresh" in response.data
        assert response.data["user"]["email"] == "admin@alpha.com"
        assert len(response.data["memberships"]) >= 1

    def test_login_invalid(self, api_client, user_a):
        response = api_client.post(
            "/api/v1/auth/login/",
            {"email": "admin@alpha.com", "password": "wrong"},
            format="json",
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_me_requires_auth(self, api_client):
        response = api_client.get("/api/v1/auth/me/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_me_authenticated(self, api_client, user_a):
        api_client.force_authenticate(user=user_a)
        response = api_client.get("/api/v1/auth/me/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["user"]["email"] == "admin@alpha.com"
        assert len(response.data["memberships"]) >= 1


@pytest.mark.django_db
class TestTenantIsolation:
    def test_user_sees_only_own_tenants(self, api_client, user_a, tenant_a, tenant_b):
        api_client.force_authenticate(user=user_a)
        response = api_client.get("/api/v1/tenants/")
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        ids = [str(t["id"]) for t in results]
        assert str(tenant_a.id) in ids
        assert str(tenant_b.id) not in ids

    def test_user_b_cannot_see_tenant_a(self, api_client, user_b, tenant_a, tenant_b):
        api_client.force_authenticate(user=user_b)
        response = api_client.get("/api/v1/tenants/")
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        ids = [str(t["id"]) for t in results]
        assert str(tenant_b.id) in ids
        assert str(tenant_a.id) not in ids

    def test_platform_admin_sees_all(self, api_client, platform_admin, tenant_a, tenant_b):
        api_client.force_authenticate(user=platform_admin)
        response = api_client.get("/api/v1/tenants/")
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        ids = [str(t["id"]) for t in results]
        assert str(tenant_a.id) in ids
        assert str(tenant_b.id) in ids


@pytest.mark.django_db
class TestCompanyIsolation:
    def test_user_sees_only_own_companies(
        self, api_client, user_a, company_a, company_b, tenant_a
    ):
        api_client.force_authenticate(user=user_a)
        api_client.credentials(HTTP_X_TENANT_ID=str(tenant_a.id))
        response = api_client.get("/api/v1/companies/")
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        ids = [str(c["id"]) for c in results]
        assert str(company_a.id) in ids
        assert str(company_b.id) not in ids

    def test_user_b_cannot_access_company_a_detail(
        self, api_client, user_b, company_a, tenant_b
    ):
        api_client.force_authenticate(user=user_b)
        api_client.credentials(HTTP_X_TENANT_ID=str(tenant_b.id))
        response = api_client.get(f"/api/v1/companies/{company_a.id}/")
        # 404 porque el queryset filtra por membresía
        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestBranchIsolation:
    def test_user_sees_only_own_branches(
        self, api_client, user_a, branch_a, branch_b, company_a, tenant_a
    ):
        api_client.force_authenticate(user=user_a)
        api_client.credentials(
            HTTP_X_TENANT_ID=str(tenant_a.id),
            HTTP_X_COMPANY_ID=str(company_a.id),
        )
        response = api_client.get("/api/v1/branches/")
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        ids = [str(b["id"]) for b in results]
        assert str(branch_a.id) in ids
        assert str(branch_b.id) not in ids


@pytest.mark.django_db
class TestMembershipModel:
    def test_user_memberships(self, user_a, tenant_a, company_a):
        memberships = user_a.get_memberships()
        assert memberships.count() == 1
        m = memberships.first()
        assert m.tenant_id == tenant_a.id
        assert m.company_id == company_a.id
        assert m.is_owner is True

    def test_soft_delete_tenant(self, tenant_a):
        tenant_a.soft_delete()
        assert tenant_a.is_active is False
        assert tenant_a.deleted_at is not None
        tenant_a.restore()
        assert tenant_a.is_active is True
        assert tenant_a.deleted_at is None


# ---------------------------------------------------------------------------
# Aislamiento operacional (ventas, inventario, caja) – Bloque A punto 4
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestSalesIsolation:
    def test_user_a_cannot_list_sales_of_company_b(
        self, api_client, user_a, company_a, tenant_a, company_b
    ):
        from apps.sales.models import Sale
        from apps.customers.models import Customer
        from apps.warehouses.models import Warehouse
        from apps.branches.models import Branch

        branch_b = Branch.objects.filter(company=company_b).first()
        if not branch_b:
            branch_b = Branch.objects.create(
                company=company_b, tenant=company_b.tenant, code="B1", name="Suc B"
            )
        wh_b = Warehouse.objects.filter(company=company_b).first()
        if not wh_b:
            wh_b = Warehouse.objects.create(
                company=company_b, tenant=company_b.tenant, branch=branch_b,
                code="W-B", name="Almacen B",
            )
        cust_b = Customer.objects.create(
            company=company_b, tenant=company_b.tenant, code="C-B", legal_name="Cliente B"
        )
        Sale.objects.create(
            company=company_b, tenant=company_b.tenant, branch=branch_b,
            warehouse=wh_b, customer=cust_b, number="VT-B-1",
            currency="USD",
        )

        api_client.force_authenticate(user=user_a)
        api_client.credentials(
            HTTP_X_TENANT_ID=str(tenant_a.id),
            HTTP_X_COMPANY_ID=str(company_a.id),
        )
        response = api_client.get("/api/v1/sales/sales/")
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        numbers = [r.get("number") for r in results]
        assert "VT-B-1" not in numbers

    def test_user_a_cannot_confirm_sale_of_company_b(
        self, api_client, user_a, company_a, tenant_a, company_b
    ):
        from apps.sales.models import Sale
        from apps.customers.models import Customer
        from apps.warehouses.models import Warehouse
        from apps.branches.models import Branch

        branch_b = Branch.objects.filter(company=company_b).first() or Branch.objects.create(
            company=company_b, tenant=company_b.tenant, code="B2", name="Suc B2"
        )
        wh_b = Warehouse.objects.filter(company=company_b).first() or Warehouse.objects.create(
            company=company_b, tenant=company_b.tenant, branch=branch_b,
            code="W-B2", name="Almacen B2",
        )
        cust_b = Customer.objects.create(
            company=company_b, tenant=company_b.tenant, code="C-B2", legal_name="Cliente B2"
        )
        sale = Sale.objects.create(
            company=company_b, tenant=company_b.tenant, branch=branch_b,
            warehouse=wh_b, customer=cust_b, number="VT-B-SECRET",
            currency="USD",
        )
        api_client.force_authenticate(user=user_a)
        api_client.credentials(
            HTTP_X_TENANT_ID=str(tenant_a.id),
            HTTP_X_COMPANY_ID=str(company_a.id),
        )
        response = api_client.post(f"/api/v1/sales/sales/{sale.id}/confirm/")
        assert response.status_code in (
            status.HTTP_404_NOT_FOUND,
            status.HTTP_403_FORBIDDEN,
        )


@pytest.mark.django_db
class TestInventoryIsolation:
    def test_stock_balances_scoped_to_company(
        self, api_client, user_a, company_a, tenant_a, company_b
    ):
        from apps.inventory.models import StockBalance
        from apps.catalog.models import Product, UnitOfMeasure
        from apps.warehouses.models import Warehouse
        from apps.branches.models import Branch

        unit = UnitOfMeasure.objects.create(
            company=company_b, tenant=company_b.tenant, code="UND", name="Unidad"
        )
        product = Product.objects.create(
            company=company_b, tenant=company_b.tenant, sku="SKU-B", name="Prod B",
            unit=unit,
        )
        branch_b = Branch.objects.filter(company=company_b).first() or Branch.objects.create(
            company=company_b, tenant=company_b.tenant, code="B3", name="Suc B3"
        )
        wh = Warehouse.objects.filter(company=company_b).first() or Warehouse.objects.create(
            company=company_b, tenant=company_b.tenant, branch=branch_b,
            code="W-B3", name="Almacen B3",
        )
        StockBalance.objects.create(
            company=company_b, tenant=company_b.tenant, warehouse=wh,
            product=product, quantity_on_hand=100, avg_cost=1,
        )

        api_client.force_authenticate(user=user_a)
        api_client.credentials(
            HTTP_X_TENANT_ID=str(tenant_a.id),
            HTTP_X_COMPANY_ID=str(company_a.id),
        )
        response = api_client.get("/api/v1/inventory/balances/")
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        skus = []
        for r in results:
            prod = r.get("product") or {}
            if isinstance(prod, dict):
                skus.append(prod.get("sku"))
            else:
                skus.append(str(prod))
        assert "SKU-B" not in skus


@pytest.mark.django_db
class TestCashIsolation:
    def test_cash_sessions_scoped_to_company(
        self, api_client, user_a, company_a, tenant_a, company_b
    ):
        from apps.cash_registers.models import CashRegister, CashSession
        from apps.branches.models import Branch
        from django.utils import timezone

        branch_b = Branch.objects.filter(company=company_b).first() or Branch.objects.create(
            company=company_b, tenant=company_b.tenant, code="B4", name="Suc B4"
        )
        reg = CashRegister.objects.create(
            company=company_b, tenant=company_b.tenant, branch=branch_b,
            code="CAJA-B", name="Caja B", currency="VES",
        )
        CashSession.objects.create(
            company=company_b, tenant=company_b.tenant, cash_register=reg,
            branch=branch_b, opened_by=user_a, status=CashSession.Status.OPEN,
            currency="VES", opening_amount=0, expected_cash=0,
            opened_at=timezone.now(),
        )

        api_client.force_authenticate(user=user_a)
        api_client.credentials(
            HTTP_X_TENANT_ID=str(tenant_a.id),
            HTTP_X_COMPANY_ID=str(company_a.id),
        )
        response = api_client.get("/api/v1/cash/sessions/")
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        # Ninguna sesión de company_b debe aparecer
        for s in results:
            assert str(s.get("company")) != str(company_b.id)



@pytest.mark.django_db
class TestCatalogIsolation:
    def test_products_filtered_by_company(self, api_client, user_a, company_a, company_b, tenant_a):
        from apps.catalog.models import Product, Category, UnitOfMeasure
        unit = UnitOfMeasure.objects.filter(company=company_a).first() or UnitOfMeasure.objects.create(
            company=company_a, tenant=tenant_a, code="UND", name="Unidad"
        )
        cat = Category.objects.filter(company=company_a).first() or Category.objects.create(
            company=company_a, tenant=tenant_a, code="GEN", name="General"
        )
        Product.objects.create(
            company=company_a, tenant=tenant_a, sku="A-1", name="Prod A",
            category=cat, unit=unit, cost=1, sale_price=2, track_inventory=True,
        )
        Product.objects.create(
            company=company_b, tenant=company_b.tenant, sku="B-1", name="Prod B",
            category=cat, unit=unit, cost=1, sale_price=2, track_inventory=True,
        )
        api_client.force_authenticate(user=user_a)
        api_client.credentials(
            HTTP_X_TENANT_ID=str(tenant_a.id),
            HTTP_X_COMPANY_ID=str(company_a.id),
        )
        resp = api_client.get("/api/v1/catalog/products/")
        assert resp.status_code == 200
        results = resp.data.get("results", resp.data)
        skus = [r.get("sku") for r in results]
        assert "A-1" in skus
        assert "B-1" not in skus

    def test_customers_isolation(self, api_client, user_a, company_a, company_b, tenant_a):
        from apps.customers.models import Customer
        Customer.objects.create(
            company=company_a, tenant=tenant_a, code="CA", legal_name="Cliente A"
        )
        Customer.objects.create(
            company=company_b, tenant=company_b.tenant, code="CB", legal_name="Cliente B"
        )
        api_client.force_authenticate(user=user_a)
        api_client.credentials(
            HTTP_X_TENANT_ID=str(tenant_a.id),
            HTTP_X_COMPANY_ID=str(company_a.id),
        )
        resp = api_client.get("/api/v1/customers/")
        assert resp.status_code == 200
        results = resp.data.get("results", resp.data)
        codes = [r.get("code") for r in results]
        assert "CA" in codes
        assert "CB" not in codes


@pytest.mark.django_db
class TestCatalogIsolation:
    """Un usuario no debe ver productos de otra empresa."""

    def test_products_scoped_to_company(self, api_client, user_a, company_a, company_b):
        from apps.catalog.models import Product, Category
        cat_a = Category.objects.create(tenant=company_a.tenant, company=company_a, name="Cat A", code="CA")
        Product.objects.create(
            tenant=company_a.tenant, company=company_a, category=cat_a,
            sku="SKU-A", name="Producto A", sale_price=10, is_active=True,
        )
        Product.objects.create(
            tenant=company_b.tenant, company=company_b,
            sku="SKU-B", name="Producto B", sale_price=20, is_active=True,
        )
        api_client.force_authenticate(user=user_a)
        api_client.credentials(HTTP_X_COMPANY_ID=str(company_a.id), HTTP_X_TENANT_ID=str(company_a.tenant_id))
        response = api_client.get("/api/v1/catalog/products/")
        assert response.status_code == 200
        results = response.data.get("results", response.data)
        skus = [p["sku"] for p in results]
        assert "SKU-A" in skus
        assert "SKU-B" not in skus


@pytest.mark.django_db
class TestCustomerIsolation:
    """Un usuario no debe ver clientes de otra empresa."""

    def test_customers_scoped_to_company(self, api_client, user_a, company_a, company_b):
        from apps.customers.models import Customer
        Customer.objects.create(
            tenant=company_a.tenant, company=company_a,
            legal_name="Cliente A", tax_id="J-11111111", is_active=True,
        )
        Customer.objects.create(
            tenant=company_b.tenant, company=company_b,
            legal_name="Cliente B", tax_id="J-22222222", is_active=True,
        )
        api_client.force_authenticate(user=user_a)
        api_client.credentials(HTTP_X_COMPANY_ID=str(company_a.id), HTTP_X_TENANT_ID=str(company_a.tenant_id))
        response = api_client.get("/api/v1/customers/")
        assert response.status_code == 200
        results = response.data.get("results", response.data)
        names = [c.get("legal_name") or c.get("name") for c in results]
        assert "Cliente A" in names
        assert "Cliente B" not in names


@pytest.mark.django_db
class TestSalesIsolation:
    """Un usuario no debe ver ventas de otra empresa."""

    def test_sales_scoped_to_company(self, api_client, user_a, company_a, company_b):
        from apps.sales.models import Sale
        Sale.objects.create(
            tenant=company_a.tenant, company=company_a,
            number="VT-A-001", status="draft", total=100, is_active=True,
        )
        Sale.objects.create(
            tenant=company_b.tenant, company=company_b,
            number="VT-B-001", status="draft", total=200, is_active=True,
        )
        api_client.force_authenticate(user=user_a)
        api_client.credentials(HTTP_X_COMPANY_ID=str(company_a.id), HTTP_X_TENANT_ID=str(company_a.tenant_id))
        response = api_client.get("/api/v1/sales/sales/")
        assert response.status_code == 200
        results = response.data.get("results", response.data)
        numbers = [s["number"] for s in results]
        assert "VT-A-001" in numbers
        assert "VT-B-001" not in numbers
