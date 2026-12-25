"""
Suite E2E Block A + concurrencia real.
Requiere DB; usa fixtures de conftest + datos mínimos creados en el test.
"""
import threading
from decimal import Decimal
from datetime import date

import pytest
from django.db import connection
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient


def _close_db_connections():
    connection.close()


@pytest.fixture
def ops_context(db, company_a, tenant_a, user_a, branch_a):
    """Contexto operativo mínimo para flujos E2E."""
    from apps.warehouses.models import Warehouse
    from apps.catalog.models import UnitOfMeasure, Category, Product
    from apps.customers.models import Customer
    from apps.sales.models import PaymentMethod
    from apps.inventory.models import StockBalance
    from apps.cash_registers.models import CashRegister, CashSession
    from apps.currencies.models import ExchangeRate

    wh = Warehouse.objects.filter(company=company_a).first()
    if not wh:
        wh = Warehouse.objects.create(
            tenant=tenant_a, company=company_a, branch=branch_a,
            code="W-E2E", name="Almacén E2E",
        )
    unit, _ = UnitOfMeasure.objects.get_or_create(
        company=company_a, code="UND",
        defaults={"tenant": tenant_a, "name": "Unidad"},
    )
    cat, _ = Category.objects.get_or_create(
        company=company_a, code="GEN",
        defaults={"tenant": tenant_a, "name": "General"},
    )
    product = Product.objects.create(
        tenant=tenant_a, company=company_a, sku="E2E-OK", name="Producto E2E",
        unit=unit, category=cat, sale_price=Decimal("10.00"), cost=Decimal("4.00"),
        tax_rate=Decimal("16"), track_inventory=True,
        product_type=Product.TYPE_PHYSICAL, barcode="E2E-OK",
    )
    product_zero = Product.objects.create(
        tenant=tenant_a, company=company_a, sku="E2E-ZERO", name="Sin stock",
        unit=unit, category=cat, sale_price=Decimal("10.00"), cost=Decimal("4.00"),
        tax_rate=Decimal("16"), track_inventory=True,
        product_type=Product.TYPE_PHYSICAL, barcode="E2E-ZERO",
    )
    StockBalance.objects.create(
        tenant=tenant_a, company=company_a, warehouse=wh, product=product,
        quantity_on_hand=Decimal("20"), avg_cost=Decimal("4.00"),
    )
    StockBalance.objects.create(
        tenant=tenant_a, company=company_a, warehouse=wh, product=product_zero,
        quantity_on_hand=Decimal("0"), avg_cost=Decimal("4.00"),
    )
    customer_cash = Customer.objects.create(
        tenant=tenant_a, company=company_a, code="E2E-CF",
        full_name="Consumidor E2E", credit_limit=Decimal("0"),
    )
    customer_credit = Customer.objects.create(
        tenant=tenant_a, company=company_a, code="E2E-CR",
        full_name="Crédito E2E", credit_limit=Decimal("500"),
    )
    pm_cash = PaymentMethod.objects.create(
        tenant=tenant_a, company=company_a, code="CASH", name="Efectivo",
    )
    ExchangeRate.objects.create(
        tenant=tenant_a, company=company_a,
        base_currency="USD", quote_currency="VES", rate=Decimal("36.50"),
        effective_date=date.today(), source="manual",
    )
    reg = CashRegister.objects.create(
        tenant=tenant_a, company=company_a, branch=branch_a,
        code="E2E-CAJA", name="Caja E2E", currency="VES",
    )
    session = CashSession.objects.create(
        tenant=tenant_a, company=company_a, cash_register=reg, branch=branch_a,
        opened_by=user_a, status=CashSession.Status.OPEN, currency="VES",
        opening_amount=Decimal("50"), expected_cash=Decimal("50"),
        opened_at=timezone.now(),
    )
    return {
        "company": company_a,
        "tenant": tenant_a,
        "user": user_a,
        "branch": branch_a,
        "warehouse": wh,
        "product": product,
        "product_zero": product_zero,
        "customer_cash": customer_cash,
        "customer_credit": customer_credit,
        "pm_cash": pm_cash,
        "session": session,
    }


def _auth(client, user, tenant, company):
    client.force_authenticate(user=user)
    client.credentials(
        HTTP_X_TENANT_ID=str(tenant.id),
        HTTP_X_COMPANY_ID=str(company.id),
    )


@pytest.mark.django_db
class TestSaleCashE2E:
    def test_cash_sale_with_payment_in_confirm_does_not_hit_credit(
        self, api_client, ops_context
    ):
        ctx = ops_context
        _auth(api_client, ctx["user"], ctx["tenant"], ctx["company"])
        # Create draft sale
        payload = {
            "branch": str(ctx["branch"].id),
            "warehouse": str(ctx["warehouse"].id),
            "customer": str(ctx["customer_cash"].id),
            "currency": "USD",
            "cash_session": str(ctx["session"].id),
            "lines": [
                {
                    "product": str(ctx["product"].id),
                    "quantity": "2",
                    "unit_price": "10.00",
                    "discount_percent": "0",
                    "tax_rate": "16",
                }
            ],
        }
        r = api_client.post("/api/v1/sales/sales/", payload, format="json")
        assert r.status_code in (200, 201), r.data
        sale_id = r.data["id"]
        # Confirm WITH payments (contado) — no debe fallar crédito
        r2 = api_client.post(
            f"/api/v1/sales/sales/{sale_id}/confirm/",
            {
                "payments": [
                    {
                        "payment_method": str(ctx["pm_cash"].id),
                        "amount": "23.20",  # 2*10*1.16
                        "currency": "USD",
                    }
                ]
            },
            format="json",
        )
        assert r2.status_code == 200, r2.data
        assert r2.data["status"] == "confirmed"
        assert r2.data["payment_status"] in ("paid", "PAID")
        # stock reduced
        from apps.inventory.models import StockBalance
        bal = StockBalance.objects.get(
            company=ctx["company"], warehouse=ctx["warehouse"], product=ctx["product"]
        )
        assert bal.quantity_on_hand == Decimal("18")

    def test_sale_blocks_when_stock_insufficient(self, api_client, ops_context):
        ctx = ops_context
        _auth(api_client, ctx["user"], ctx["tenant"], ctx["company"])
        payload = {
            "branch": str(ctx["branch"].id),
            "warehouse": str(ctx["warehouse"].id),
            "customer": str(ctx["customer_cash"].id),
            "currency": "USD",
            "lines": [
                {
                    "product": str(ctx["product_zero"].id),
                    "quantity": "1",
                    "unit_price": "10.00",
                    "tax_rate": "16",
                }
            ],
        }
        r = api_client.post("/api/v1/sales/sales/", payload, format="json")
        assert r.status_code in (200, 201), r.data
        sale_id = r.data["id"]
        r2 = api_client.post(
            f"/api/v1/sales/sales/{sale_id}/confirm/",
            {
                "payments": [
                    {
                        "payment_method": str(ctx["pm_cash"].id),
                        "amount": "11.60",
                        "currency": "USD",
                    }
                ]
            },
            format="json",
        )
        assert r2.status_code == 400
        body = str(r2.data).lower()
        assert "stock" in body or "insuficiente" in body


@pytest.mark.django_db(transaction=True)
class TestConcurrencyStock:
    def test_parallel_confirm_does_not_oversell(self, ops_context):
        """Dos confirmaciones concurrentes no deben dejar stock negativo."""
        from apps.sales.models import Sale, SaleLine
        from apps.sales.services import SalesService
        from apps.inventory.models import StockBalance
        from django.core.exceptions import ValidationError

        ctx = ops_context
        # Solo 3 unidades
        bal = StockBalance.objects.get(
            company=ctx["company"], warehouse=ctx["warehouse"], product=ctx["product"]
        )
        bal.quantity_on_hand = Decimal("3")
        bal.save(update_fields=["quantity_on_hand"])

        def make_sale(qty):
            sale = Sale.objects.create(
                tenant=ctx["tenant"], company=ctx["company"],
                branch=ctx["branch"], warehouse=ctx["warehouse"],
                customer=ctx["customer_cash"], number=f"CONC-{qty}-{timezone.now().timestamp()}",
                currency="USD", status=Sale.Status.DRAFT,
            )
            SaleLine.objects.create(
                tenant=ctx["tenant"], company=ctx["company"], sale=sale,
                product=ctx["product"], quantity=Decimal(str(qty)),
                unit_price=Decimal("10"), tax_rate=Decimal("16"),
            )
            SalePayment = __import__("apps.sales.models", fromlist=["SalePayment"]).SalePayment
            SalePayment.objects.create(
                tenant=ctx["tenant"], company=ctx["company"], sale=sale,
                payment_method=ctx["pm_cash"], amount=Decimal("100"),
            )
            return sale

        sale1 = make_sale(2)
        sale2 = make_sale(2)
        results = {"ok": 0, "fail": 0, "errors": []}

        def run(sale):
            try:
                SalesService.confirm_sale(sale, user=ctx["user"])
                results["ok"] += 1
            except Exception as e:
                results["fail"] += 1
                results["errors"].append(str(e))
            finally:
                _close_db_connections()

        t1 = threading.Thread(target=run, args=(sale1,))
        t2 = threading.Thread(target=run, args=(sale2,))
        t1.start(); t2.start()
        t1.join(); t2.join()

        bal.refresh_from_db()
        # Solo una debe pasar (2+2 > 3) o ambas fallar de forma controlada; stock >= 0
        assert bal.quantity_on_hand >= 0
        assert results["ok"] <= 1 or bal.quantity_on_hand == Decimal("0")
        # Al menos una debe fallar si ambas intentan 2 con stock 3? 2+2=4>3 so max one succeeds with 2, or one with 2 leaves 1
        assert results["ok"] + results["fail"] == 2
        assert bal.quantity_on_hand in (Decimal("1"), Decimal("3"), Decimal("0"))


@pytest.mark.django_db
class TestFxSnapshotE2E:
    def test_confirm_snapshots_exchange_rate(self, api_client, ops_context):
        ctx = ops_context
        _auth(api_client, ctx["user"], ctx["tenant"], ctx["company"])
        payload = {
            "branch": str(ctx["branch"].id),
            "warehouse": str(ctx["warehouse"].id),
            "customer": str(ctx["customer_cash"].id),
            "currency": "USD",
            "lines": [
                {
                    "product": str(ctx["product"].id),
                    "quantity": "1",
                    "unit_price": "10.00",
                    "tax_rate": "16",
                }
            ],
        }
        r = api_client.post("/api/v1/sales/sales/", payload, format="json")
        assert r.status_code in (200, 201), r.data
        r2 = api_client.post(
            f"/api/v1/sales/sales/{r.data['id']}/confirm/",
            {
                "payments": [
                    {
                        "payment_method": str(ctx["pm_cash"].id),
                        "amount": "11.60",
                        "currency": "USD",
                    }
                ]
            },
            format="json",
        )
        assert r2.status_code == 200, r2.data
        assert Decimal(str(r2.data.get("exchange_rate") or 0)) > 0
