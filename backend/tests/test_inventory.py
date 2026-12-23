"""
Pruebas Fase 3: catálogo e inventario según especificación.
CA-03, RB-001, RB-008, RB-012, regla 8 (movimiento con documento).
"""
from decimal import Decimal
import pytest
from django.utils import timezone
from datetime import date

from apps.catalog.models import Category, Brand, UnitOfMeasure, Product
from apps.inventory.models import StockBalance, StockDocument, StockMovement, StockTransfer, StockTransferLine
from apps.inventory.services import InventoryService, InsufficientStockError
from apps.companies.models import CompanySettings


@pytest.fixture
def unit(db, company_a):
    return UnitOfMeasure.objects.create(
        tenant=company_a.tenant,
        company=company_a,
        code="UND",
        name="Unidad",
        is_base=True,
    )


@pytest.fixture
def product_a(db, company_a, unit):
    return Product.objects.create(
        tenant=company_a.tenant,
        company=company_a,
        sku="ACE-20W50",
        name="Aceite 20W50",
        product_type=Product.TYPE_PHYSICAL,
        unit=unit,
        cost=Decimal("10.000000"),
        sale_price=Decimal("18.000000"),
        min_stock=Decimal("5"),
        track_inventory=True,
    )


@pytest.fixture
def product_service(db, company_a, unit):
    return Product.objects.create(
        tenant=company_a.tenant,
        company=company_a,
        sku="SRV-INST",
        name="Instalación",
        product_type=Product.TYPE_SERVICE,
        unit=unit,
        cost=Decimal("0"),
        sale_price=Decimal("50"),
        track_inventory=False,
    )


@pytest.mark.django_db
class TestCatalogIsolation:
    def test_products_filtered_by_company(
        self, api_client, user_a, company_a, company_b, product_a, tenant_a, unit
    ):
        # Producto en company B
        Product.objects.create(
            tenant=company_b.tenant,
            company=company_b,
            sku="OTHER",
            name="Otro",
            unit=UnitOfMeasure.objects.create(
                tenant=company_b.tenant, company=company_b, code="U", name="U"
            ),
            cost=Decimal("1"),
            sale_price=Decimal("2"),
        )
        api_client.force_authenticate(user=user_a)
        api_client.credentials(
            HTTP_X_TENANT_ID=str(tenant_a.id),
            HTTP_X_COMPANY_ID=str(company_a.id),
        )
        response = api_client.get("/api/v1/catalog/products/")
        assert response.status_code == 200
        results = response.data.get("results", response.data)
        skus = [p["sku"] for p in results]
        assert "ACE-20W50" in skus
        assert "OTHER" not in skus


@pytest.mark.django_db
class TestInventoryService:
    def test_initial_stock_creates_kardex(self, company_a, warehouse_a, product_a, user_a):
        doc = InventoryService.create_initial_stock(
            company=company_a,
            warehouse=warehouse_a,
            product=product_a,
            quantity=Decimal("100"),
            unit_cost=Decimal("10"),
            user=user_a,
        )
        assert doc.status == StockDocument.STATUS_CONFIRMED
        balance = StockBalance.objects.get(
            warehouse=warehouse_a, product=product_a, variant=None
        )
        assert balance.quantity_on_hand == Decimal("100")
        assert balance.avg_cost == Decimal("10.000000")
        movements = StockMovement.objects.filter(document=doc)
        assert movements.count() == 1
        m = movements.first()
        assert m.direction == StockMovement.DIRECTION_IN
        assert m.balance_before == Decimal("0")
        assert m.balance_after == Decimal("100")

    def test_insufficient_stock_raises(self, company_a, warehouse_a, product_a, user_a):
        InventoryService.create_initial_stock(
            company=company_a,
            warehouse=warehouse_a,
            product=product_a,
            quantity=Decimal("10"),
            unit_cost=Decimal("10"),
            user=user_a,
        )
        from apps.branches.models import Branch
        doc = StockDocument.objects.create(
            tenant=company_a.tenant,
            company=company_a,
            document_type=StockDocument.TYPE_SALE,
            number="V-001",
            branch=warehouse_a.branch,
            warehouse=warehouse_a,
            document_date=date.today(),
            reason="Venta test",
        )
        from apps.inventory.models import StockDocumentLine
        StockDocumentLine.objects.create(
            tenant=company_a.tenant,
            company=company_a,
            document=doc,
            product=product_a,
            quantity=Decimal("50"),
            unit_cost=Decimal("10"),
        )
        with pytest.raises(InsufficientStockError):
            InventoryService.apply_document(doc, user=user_a)

    def test_service_does_not_move_stock(self, company_a, warehouse_a, product_service, user_a):
        """Spec 8.5: un servicio no descuenta existencias físicas."""
        doc = InventoryService.create_initial_stock(
            company=company_a,
            warehouse=warehouse_a,
            product=product_service,
            quantity=Decimal("1"),
            unit_cost=Decimal("0"),
            user=user_a,
        )
        # apply_document skips non-inventoriable: no balance change meaningful
        assert not StockBalance.objects.filter(product=product_service).exists() or \
            StockBalance.objects.get(product=product_service).quantity_on_hand == Decimal("0")

    def test_weighted_average_cost(self, company_a, warehouse_a, product_a, user_a):
        InventoryService.create_initial_stock(
            company=company_a, warehouse=warehouse_a, product=product_a,
            quantity=Decimal("10"), unit_cost=Decimal("10"), user=user_a,
        )
        InventoryService.create_initial_stock(
            company=company_a, warehouse=warehouse_a, product=product_a,
            quantity=Decimal("10"), unit_cost=Decimal("20"), user=user_a,
        )
        balance = StockBalance.objects.get(warehouse=warehouse_a, product=product_a)
        assert balance.quantity_on_hand == Decimal("20")
        # (10*10 + 10*20) / 20 = 15
        assert balance.avg_cost == Decimal("15.000000")

    def test_transfer_does_not_change_global_qty(
        self, company_a, warehouse_a, product_a, user_a, branch_a
    ):
        """RB-012 / CA-11: transferencia no es compra ni venta."""
        from apps.warehouses.models import Warehouse
        wh2 = Warehouse.objects.create(
            tenant=company_a.tenant,
            company=company_a,
            branch=branch_a,
            code="ALM-02",
            name="Almacén 2",
        )
        InventoryService.create_initial_stock(
            company=company_a, warehouse=warehouse_a, product=product_a,
            quantity=Decimal("50"), unit_cost=Decimal("10"), user=user_a,
        )
        transfer = StockTransfer.objects.create(
            tenant=company_a.tenant,
            company=company_a,
            number="T-001",
            warehouse_from=warehouse_a,
            warehouse_to=wh2,
            transfer_date=date.today(),
        )
        StockTransferLine.objects.create(
            tenant=company_a.tenant,
            company=company_a,
            transfer=transfer,
            product=product_a,
            quantity=Decimal("20"),
            unit_cost=Decimal("10"),
        )
        InventoryService.confirm_transfer(transfer, user=user_a)
        b1 = StockBalance.objects.get(warehouse=warehouse_a, product=product_a)
        b2 = StockBalance.objects.get(warehouse=wh2, product=product_a)
        assert b1.quantity_on_hand == Decimal("30")
        assert b2.quantity_on_hand == Decimal("20")
        # Total empresa se conserva
        total = b1.quantity_on_hand + b2.quantity_on_hand
        assert total == Decimal("50")
