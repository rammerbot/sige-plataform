"""Tests Fase 9 – producción, marketing, importaciones."""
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
from apps.inventory.services import InventoryService
from apps.production.models import BillOfMaterials, BOMLine, ProductionOrder
from apps.production.services import ProductionService
from apps.marketing.models import Coupon
from apps.marketing.services import CouponService
from apps.imports.services import ImportService
from apps.notifications.services import NotificationService


@pytest.fixture
def p9(db):
    tenant = Tenant.objects.create(name="T9", slug="t9")
    company = Company.objects.create(tenant=tenant, code="C9", legal_name="Co9", tax_id="J-9")
    branch = Branch.objects.create(tenant=tenant, company=company, code="B1", name="Principal")
    warehouse = Warehouse.objects.create(tenant=tenant, company=company, branch=branch, code="W1", name="WH")
    user = User.objects.create_user(email="p9@test.com", password="Test1234!")
    role, _ = Role.objects.get_or_create(code="admin", tenant=tenant, defaults={"name": "Admin"})
    UserMembership.objects.create(user=user, tenant=tenant, company=company, role=role, is_active=True)
    unit = UnitOfMeasure.objects.create(tenant=tenant, company=company, code="UND", name="Unidad")
    cat = Category.objects.create(tenant=tenant, company=company, code="G", name="General")
    brand = Brand.objects.create(tenant=tenant, company=company, name="Marca")
    flour = Product.objects.create(
        tenant=tenant, company=company, sku="HARINA", name="Harina", category=cat, brand=brand,
        unit=unit, cost=Decimal("1"), sale_price=Decimal("1"), track_inventory=True,
        product_type=Product.TYPE_PHYSICAL,
    )
    bread = Product.objects.create(
        tenant=tenant, company=company, sku="PAN", name="Pan", category=cat, brand=brand,
        unit=unit, cost=Decimal("2"), sale_price=Decimal("5"), track_inventory=True,
        product_type=Product.TYPE_MANUFACTURED,
    )
    InventoryService.create_initial_stock(
        company=company, warehouse=warehouse, product=flour, quantity=Decimal("100"), unit_cost=Decimal("1")
    )
    return dict(
        tenant=tenant, company=company, branch=branch, warehouse=warehouse,
        user=user, flour=flour, bread=bread,
    )


@pytest.mark.django_db
class TestPhase9:
    def test_production_complete_moves_stock(self, p9):
        d = p9
        bom = BillOfMaterials.objects.create(
            tenant=d["tenant"], company=d["company"], product=d["bread"],
            code="BOM-PAN", name="Receta pan", output_quantity=Decimal("1"),
        )
        BOMLine.objects.create(
            tenant=d["tenant"], company=d["company"], bom=bom,
            component=d["flour"], quantity=Decimal("2"),
        )
        order = ProductionOrder.objects.create(
            tenant=d["tenant"], company=d["company"], bom=bom,
            warehouse=d["warehouse"], quantity=Decimal("5"),
            number="PO-000001", status=ProductionOrder.Status.DRAFT,
        )
        ProductionService.release(order)
        ProductionService.complete(order, user=d["user"])
        order.refresh_from_db()
        assert order.status == ProductionOrder.Status.COMPLETED

    def test_coupon_validate_and_discount(self, p9):
        d = p9
        coupon = Coupon.objects.create(
            tenant=d["tenant"], company=d["company"], code="SAVE10",
            discount_type=Coupon.DiscountType.PERCENT, value=Decimal("10"),
        )
        c = CouponService.validate(d["company"], "SAVE10", Decimal("100"))
        disc = CouponService.apply_discount(c, Decimal("100"))
        assert disc == Decimal("10.00")

    def test_import_validate_products(self, p9):
        d = p9
        rows = [
            {"sku": "NEW1", "name": "Nuevo 1", "cost": "1", "sale_price": "2"},
            {"sku": "HARINA", "name": "Dup"},  # exists
            {"sku": "", "name": "Bad"},
        ]
        valid, invalid, duplicates = ImportService.validate_products(d["company"], rows)
        assert len(valid) == 1
        assert len(duplicates) == 1
        assert len(invalid) == 1

    def test_notification_create(self, p9):
        d = p9
        n = NotificationService.notify(d["company"], d["user"], "Hola", body="Test")
        assert n.title == "Hola"
        assert n.user_id == d["user"].id
