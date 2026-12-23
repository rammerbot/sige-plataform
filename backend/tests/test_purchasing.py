"""
Fase 4 – Compras y proveedores.
CA-04: recepción actualiza inventario.
"""
from decimal import Decimal
from datetime import date
import pytest

from apps.suppliers.models import Supplier
from apps.catalog.models import UnitOfMeasure, Product
from apps.purchasing.models import (
    PurchaseOrder, PurchaseOrderLine, GoodsReceipt, GoodsReceiptLine,
)
from apps.purchasing.services import PurchasingService
from apps.inventory.models import StockBalance, StockMovement


@pytest.fixture
def supplier_a(db, company_a):
    return Supplier.objects.create(
        tenant=company_a.tenant,
        company=company_a,
        code="PROV-01",
        legal_name="Distribuidora Alpha CA",
        tax_id="J-11111111-1",
        currency="USD",
        credit_days=30,
    )


@pytest.fixture
def unit_p(db, company_a):
    return UnitOfMeasure.objects.create(
        tenant=company_a.tenant, company=company_a, code="UND", name="Unidad", is_base=True
    )


@pytest.fixture
def product_buy(db, company_a, unit_p):
    return Product.objects.create(
        tenant=company_a.tenant,
        company=company_a,
        sku="BUY-001",
        name="Producto compra",
        unit=unit_p,
        cost=Decimal("8"),
        sale_price=Decimal("15"),
        track_inventory=True,
        product_type=Product.TYPE_PHYSICAL,
    )


@pytest.mark.django_db
class TestPurchasingFlow:
    def test_receipt_updates_inventory(
        self, company_a, warehouse_a, supplier_a, product_buy, user_a, branch_a
    ):
        order = PurchaseOrder.objects.create(
            tenant=company_a.tenant,
            company=company_a,
            number="OC-001",
            branch=branch_a,
            warehouse=warehouse_a,
            supplier=supplier_a,
            order_date=date.today(),
            status=PurchaseOrder.STATUS_APPROVED,
        )
        pol = PurchaseOrderLine.objects.create(
            tenant=company_a.tenant,
            company=company_a,
            purchase_order=order,
            product=product_buy,
            quantity=Decimal("25"),
            unit_cost=Decimal("8.50"),
        )
        receipt = GoodsReceipt.objects.create(
            tenant=company_a.tenant,
            company=company_a,
            number="GR-001",
            purchase_order=order,
            warehouse=warehouse_a,
            receipt_date=date.today(),
        )
        GoodsReceiptLine.objects.create(
            tenant=company_a.tenant,
            company=company_a,
            receipt=receipt,
            purchase_order_line=pol,
            product=product_buy,
            quantity_ordered=Decimal("25"),
            quantity_received=Decimal("25"),
            unit_cost=Decimal("8.50"),
        )
        PurchasingService.confirm_receipt(receipt, user=user_a)

        balance = StockBalance.objects.get(warehouse=warehouse_a, product=product_buy)
        assert balance.quantity_on_hand == Decimal("25")
        assert StockMovement.objects.filter(
            product=product_buy, direction="in"
        ).exists()
        pol.refresh_from_db()
        assert pol.quantity_received == Decimal("25")
        order.refresh_from_db()
        assert order.status == PurchaseOrder.STATUS_RECEIVED

    def test_partial_receipt(self, company_a, warehouse_a, supplier_a, product_buy, user_a, branch_a):
        order = PurchaseOrder.objects.create(
            tenant=company_a.tenant,
            company=company_a,
            number="OC-002",
            branch=branch_a,
            warehouse=warehouse_a,
            supplier=supplier_a,
            order_date=date.today(),
            status=PurchaseOrder.STATUS_APPROVED,
        )
        pol = PurchaseOrderLine.objects.create(
            tenant=company_a.tenant,
            company=company_a,
            purchase_order=order,
            product=product_buy,
            quantity=Decimal("100"),
            unit_cost=Decimal("5"),
        )
        receipt = GoodsReceipt.objects.create(
            tenant=company_a.tenant,
            company=company_a,
            number="GR-002",
            purchase_order=order,
            warehouse=warehouse_a,
            receipt_date=date.today(),
        )
        GoodsReceiptLine.objects.create(
            tenant=company_a.tenant,
            company=company_a,
            receipt=receipt,
            purchase_order_line=pol,
            product=product_buy,
            quantity_ordered=Decimal("100"),
            quantity_received=Decimal("40"),
            unit_cost=Decimal("5"),
        )
        PurchasingService.confirm_receipt(receipt, user=user_a)
        order.refresh_from_db()
        assert order.status == PurchaseOrder.STATUS_PARTIAL
        pol.refresh_from_db()
        assert pol.quantity_pending == Decimal("60")

    def test_supplier_isolation(self, api_client, user_a, tenant_a, company_a, supplier_a, company_b):
        Supplier.objects.create(
            tenant=company_b.tenant,
            company=company_b,
            code="OTHER",
            legal_name="Otro Prov",
            tax_id="J-99999999-9",
        )
        api_client.force_authenticate(user=user_a)
        api_client.credentials(
            HTTP_X_TENANT_ID=str(tenant_a.id),
            HTTP_X_COMPANY_ID=str(company_a.id),
        )
        response = api_client.get("/api/v1/suppliers/")
        assert response.status_code == 200
        results = response.data.get("results", response.data)
        codes = [s["code"] for s in results]
        assert "PROV-01" in codes
        assert "OTHER" not in codes
