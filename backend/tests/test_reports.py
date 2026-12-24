"""Tests Fase 8 – Reportes y dashboard (Spec §23 / CA-13)."""
from decimal import Decimal
import pytest
from apps.accounts.models import User
from apps.tenants.models import Tenant
from apps.companies.models import Company
from apps.branches.models import Branch
from apps.permissions.models import Role, UserMembership
from apps.customers.models import Customer
from apps.catalog.models import Product, Category, Brand, UnitOfMeasure
from apps.warehouses.models import Warehouse
from apps.sales.models import Sale, SaleLine, PaymentMethod
from apps.sales.services import SalesService
from apps.inventory.services import InventoryService
from apps.reports.services import (
    SalesReportService, DashboardService, FinancialReportService, CustomerReportService,
)


@pytest.fixture
def report_setup(db):
    tenant = Tenant.objects.create(name="T Rep", slug="trep")
    company = Company.objects.create(tenant=tenant, code="CR", legal_name="Co Rep", tax_id="J-999")
    branch = Branch.objects.create(tenant=tenant, company=company, code="B1", name="Principal")
    warehouse = Warehouse.objects.create(tenant=tenant, company=company, branch=branch, code="W1", name="WH")
    user = User.objects.create_user(email="rep@test.com", password="Test1234!")
    role, _ = Role.objects.get_or_create(code="admin", tenant=tenant, defaults={"name": "Admin"})
    UserMembership.objects.create(user=user, tenant=tenant, company=company, role=role, is_active=True)
    unit = UnitOfMeasure.objects.create(tenant=tenant, company=company, code="UND", name="Unidad")
    cat = Category.objects.create(tenant=tenant, company=company, code="G", name="General")
    brand = Brand.objects.create(tenant=tenant, company=company, name="Marca")
    product = Product.objects.create(
        tenant=tenant, company=company, sku="PR1", name="Producto R", category=cat, brand=brand,
        unit=unit, cost=Decimal("10"), sale_price=Decimal("25"), track_inventory=True,
        product_type=Product.TYPE_PHYSICAL, min_stock=Decimal("5"),
    )
    InventoryService.create_initial_stock(
        company=company, warehouse=warehouse, product=product,
        quantity=Decimal("50"), unit_cost=Decimal("10"),
    )
    customer = Customer.objects.create(
        tenant=tenant, company=company, code="CR1", full_name="Cliente R",
        person_type=Customer.PersonType.NATURAL, credit_limit=Decimal("100000"),
    )
    sale = Sale.objects.create(
        tenant=tenant, company=company, branch=branch, warehouse=warehouse,
        customer=customer, number="VT-REP-1", seller=user, currency="USD",
    )
    SaleLine.objects.create(
        tenant=tenant, company=company, sale=sale, product=product,
        quantity=Decimal("4"), unit_price=Decimal("25"), unit_cost=Decimal("10"),
    )
    SalesService.confirm_sale(sale, user=user)
    pm = PaymentMethod.objects.create(
        tenant=tenant, company=company, code="CASH", name="Efectivo", method_type="cash"
    )
    SalesService.register_payment(sale, pm, sale.total, user=user)
    return dict(company=company, branch=branch, user=user, sale=sale, product=product)


@pytest.mark.django_db
class TestReports:
    def test_sales_summary_matches_confirmed_sale(self, report_setup):
        d = report_setup
        summary = SalesReportService.summary(d["company"])
        assert Decimal(summary["total_sales"]) == d["sale"].total
        assert summary["operations"] >= 1
        assert summary["basis"] == "devengado"

    def test_margin_from_lines(self, report_setup):
        d = report_setup
        margin = SalesReportService.margin(d["company"])
        # revenue 100, cost 40, margin 60
        assert Decimal(margin["revenue"]) == Decimal("100") or Decimal(margin["revenue"]) == d["sale"].total
        assert Decimal(margin["cost_of_sales"]) == Decimal("40")
        assert Decimal(margin["gross_margin"]) == Decimal(margin["revenue"]) - Decimal(margin["cost_of_sales"])

    def test_dashboard_kpis(self, report_setup):
        d = report_setup
        snap = DashboardService.snapshot(d["company"])
        assert "kpis" in snap
        assert Decimal(snap["kpis"]["sales_month"]) >= d["sale"].total
        assert snap["kpis"]["operations_month"] >= 1

    def test_sales_by_branch(self, report_setup):
        d = report_setup
        data = SalesReportService.by_dimension(d["company"], "branch")
        assert data["dimension"] == "branch"
        assert len(data["rows"]) >= 1
        assert data["rows"][0]["operations"] >= 1

    def test_financial_overview_has_basis(self, report_setup):
        d = report_setup
        data = FinancialReportService.overview(d["company"])
        assert "profit" in data
        assert "working_capital" in data
        assert data["income"]["basis_note"]
