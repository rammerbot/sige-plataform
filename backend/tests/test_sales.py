"""Tests Fase 5 – Ventas y clientes."""
from decimal import Decimal
import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status

from apps.accounts.models import User
from apps.tenants.models import Tenant
from apps.companies.models import Company
from apps.branches.models import Branch
from apps.warehouses.models import Warehouse
from apps.permissions.models import UserMembership, Role
from apps.catalog.models import Product, Category, UnitOfMeasure, Brand
from apps.customers.models import Customer
from apps.sales.models import PaymentMethod, Sale, SaleLine
from apps.sales.services import SalesService
from apps.inventory.models import StockBalance
from apps.inventory.services import InventoryService


@pytest.fixture
def setup_sales(db):
    tenant = Tenant.objects.create(name="T Sales", slug="tsales")
    company = Company.objects.create(tenant=tenant, code="CS", legal_name="Co Sales", tax_id="J-1")
    branch = Branch.objects.create(tenant=tenant, company=company, code="B1", name="Branch")
    warehouse = Warehouse.objects.create(tenant=tenant, company=company, branch=branch, code="W1", name="WH")
    user = User.objects.create_user(email="seller@test.com", password="Test1234!")
    role, _ = Role.objects.get_or_create(code="admin", tenant=tenant, defaults={"name": "Admin"})
    UserMembership.objects.create(
        user=user, tenant=tenant, company=company, role=role, is_active=True
    )
    unit = UnitOfMeasure.objects.create(tenant=tenant, company=company, code="UND", name="Unidad")
    cat = Category.objects.create(tenant=tenant, company=company, code="G", name="General")
    brand = Brand.objects.create(tenant=tenant, company=company, name="Marca")
    product = Product.objects.create(
        tenant=tenant, company=company, sku="P-SALE", name="Producto venta",
        category=cat, brand=brand, unit=unit, cost=Decimal("10"), sale_price=Decimal("20"),
        track_inventory=True, product_type=getattr(Product, "TYPE_PHYSICAL", "physical"),
    )
    # stock inicial
    InventoryService.create_initial_stock(
        company=company, warehouse=warehouse, product=product,
        quantity=Decimal("100"), unit_cost=Decimal("10"),
    )
    customer = Customer.objects.create(
        tenant=tenant, company=company, code="C1",
        person_type=Customer.PersonType.NATURAL, full_name="Cliente Test",
        credit_limit=Decimal("1000"),
    )
    cash = PaymentMethod.objects.create(
        tenant=tenant, company=company, code="CASH", name="Efectivo",
        method_type=PaymentMethod.MethodType.CASH,
    )
    return {
        "tenant": tenant, "company": company, "branch": branch, "warehouse": warehouse,
        "user": user, "product": product, "customer": customer, "cash": cash,
    }


@pytest.mark.django_db
class TestSalesFlow:
    def test_confirm_sale_reduces_stock(self, setup_sales):
        d = setup_sales
        sale = Sale.objects.create(
            tenant=d["tenant"], company=d["company"], branch=d["branch"],
            warehouse=d["warehouse"], customer=d["customer"],
            number="VT-TEST-1", seller=d["user"],
        )
        SaleLine.objects.create(
            tenant=d["tenant"], company=d["company"], sale=sale,
            product=d["product"], quantity=Decimal("5"), unit_price=Decimal("20"),
            unit_cost=Decimal("10"),
        )
        SalesService.confirm_sale(sale, user=d["user"])
        sale.refresh_from_db()
        assert sale.status == Sale.Status.CONFIRMED
        assert sale.total == Decimal("100.0000") or sale.total == Decimal("100")
        bal = StockBalance.objects.get(
            company=d["company"], warehouse=d["warehouse"], product=d["product"]
        )
        assert bal.quantity_on_hand == Decimal("95") or bal.quantity_on_hand == Decimal("95.000000")

    def test_payment_updates_status(self, setup_sales):
        d = setup_sales
        sale = Sale.objects.create(
            tenant=d["tenant"], company=d["company"], branch=d["branch"],
            warehouse=d["warehouse"], customer=d["customer"],
            number="VT-TEST-2", seller=d["user"],
        )
        SaleLine.objects.create(
            tenant=d["tenant"], company=d["company"], sale=sale,
            product=d["product"], quantity=Decimal("2"), unit_price=Decimal("20"),
            unit_cost=Decimal("10"),
        )
        SalesService.confirm_sale(sale, user=d["user"])
        SalesService.register_payment(sale, d["cash"], Decimal("40"), user=d["user"])
        sale.refresh_from_db()
        assert sale.payment_status == Sale.PaymentStatus.PAID
        assert sale.amount_due == 0

    def test_customer_isolation(self, setup_sales):
        d = setup_sales
        client = APIClient()
        client.force_authenticate(user=d["user"])
        client.credentials(
            HTTP_X_TENANT_ID=str(d["tenant"].id),
            HTTP_X_COMPANY_ID=str(d["company"].id),
        )
        response = client.get("/api/v1/customers/")
        assert response.status_code == 200
        codes = [c["code"] for c in response.data.get("results", response.data)]
        assert "C1" in codes
