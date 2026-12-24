"""Tests Bloque A – inventario físico, comisiones, auditoría, permisos API."""
from decimal import Decimal
from datetime import date
import pytest
from apps.accounts.models import User
from apps.tenants.models import Tenant
from apps.companies.models import Company
from apps.branches.models import Branch
from apps.warehouses.models import Warehouse
from apps.permissions.models import Role, UserMembership
from apps.catalog.models import Product, Category, Brand, UnitOfMeasure
from apps.inventory.services import InventoryService, PhysicalCountService, AlertService
from apps.inventory.models import StockCount, StockAlert
from apps.customers.models import Customer
from apps.sales.models import Sale, SaleLine, CommissionRule, CommissionEntry
from apps.sales.services import SalesService
from apps.commissions.services import CommissionService
from apps.audit.services import AuditService
from apps.audit.models import AuditLog


@pytest.fixture
def ba_setup(db):
    tenant = Tenant.objects.create(name="T BA", slug="tba")
    company = Company.objects.create(tenant=tenant, code="CBA", legal_name="Co BA", tax_id="J-BA")
    branch = Branch.objects.create(tenant=tenant, company=company, code="B1", name="Principal")
    warehouse = Warehouse.objects.create(tenant=tenant, company=company, branch=branch, code="W1", name="WH")
    user = User.objects.create_user(email="ba@test.com", password="Test1234!")
    role, _ = Role.objects.get_or_create(code="admin", tenant=tenant, defaults={"name": "Admin"})
    UserMembership.objects.create(user=user, tenant=tenant, company=company, role=role, is_active=True)
    unit = UnitOfMeasure.objects.create(tenant=tenant, company=company, code="UND", name="Unidad")
    cat = Category.objects.create(tenant=tenant, company=company, code="G", name="General")
    brand = Brand.objects.create(tenant=tenant, company=company, name="Marca")
    product = Product.objects.create(
        tenant=tenant, company=company, sku="BA1", name="Prod BA", category=cat, brand=brand,
        unit=unit, cost=Decimal("10"), sale_price=Decimal("25"), track_inventory=True,
        product_type=Product.TYPE_PHYSICAL, min_stock=Decimal("5"),
    )
    InventoryService.create_initial_stock(
        company=company, warehouse=warehouse, product=product,
        quantity=Decimal("20"), unit_cost=Decimal("10"),
    )
    return dict(tenant=tenant, company=company, branch=branch, warehouse=warehouse, user=user, product=product)


@pytest.mark.django_db
class TestBlockA:
    def test_physical_count_approve_adjusts(self, ba_setup):
        d = ba_setup
        session = PhysicalCountService.open_session(
            d["company"], d["warehouse"], date.today(), d["user"]
        )
        assert session.lines.count() >= 1
        line = session.lines.first()
        PhysicalCountService.record_count(line, Decimal("18"))  # -2
        PhysicalCountService.submit_for_review(session)
        session = PhysicalCountService.approve_and_adjust(session, d["user"])
        assert session.status == StockCount.STATUS_APPROVED

    def test_alerts_refresh(self, ba_setup):
        d = ba_setup
        # force low stock by counting concept - product min 5, stock 20 so not low
        # create zero balance product alert by refreshing after draining
        created = AlertService.refresh_for_company(d["company"])
        assert isinstance(created, list)

    def test_commission_on_sale(self, ba_setup):
        d = ba_setup
        CommissionRule.objects.create(
            tenant=d["tenant"], company=d["company"], name="5%", percent=Decimal("5"),
            seller=d["user"],
        )
        customer = Customer.objects.create(
            tenant=d["tenant"], company=d["company"], code="CBA1", full_name="Cli",
            person_type=Customer.PersonType.NATURAL, credit_limit=Decimal("10000"),
        )
        sale = Sale.objects.create(
            tenant=d["tenant"], company=d["company"], branch=d["branch"], warehouse=d["warehouse"],
            customer=customer, number="VT-BA-1", seller=d["user"], currency="USD",
        )
        SaleLine.objects.create(
            tenant=d["tenant"], company=d["company"], sale=sale, product=d["product"],
            quantity=Decimal("2"), unit_price=Decimal("25"), unit_cost=Decimal("10"),
        )
        SalesService.confirm_sale(sale, user=d["user"])
        entries = CommissionEntry.objects.filter(sale=sale)
        assert entries.exists()
        assert entries.first().amount == Decimal("2.50")  # 5% of 50

    def test_audit_log(self, ba_setup):
        d = ba_setup
        AuditService.log(d["company"], d["user"], "test_action", entity_type="sale", entity_id="1", message="ok")
        assert AuditLog.objects.filter(company=d["company"], action="test_action").exists()
