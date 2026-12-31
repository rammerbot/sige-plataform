"""
Datos de prueba operativos para validar Block A (ventas, compras, caja, FX, stock).

Uso:
  python manage.py migrate
  python manage.py seed_demo          # núcleo (tenant, empresa, usuario)
  python manage.py seed_block_a       # datos operativos

Credenciales demo (seed_demo):
  admin@sige.local / Admin123!
"""
from decimal import Decimal
from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone


class Command(BaseCommand):
    help = "Carga datos operativos Block A para pruebas manuales y E2E"

    @transaction.atomic
    def handle(self, *args, **options):
        from apps.companies.models import Company
        from apps.accounts.models import User
        from apps.branches.models import Branch
        from apps.warehouses.models import Warehouse
        from apps.catalog.models import (
            UnitOfMeasure, Category, Product, SalesChannel,
        )
        from apps.customers.models import Customer
        from apps.suppliers.models import Supplier
        from apps.sales.models import PaymentMethod
        from apps.inventory.models import StockBalance
        from apps.inventory.services import InventoryService
        from apps.cash_registers.models import CashRegister
        from apps.cash_registers.services import CashRegisterService
        from apps.currencies.models import Currency, ExchangeRate
        from apps.currencies.services import CurrencyService
        from apps.invoicing.models import DocumentSeries

        company = Company.objects.filter(is_active=True).order_by("created_at").first()
        if not company:
            self.stderr.write(self.style.ERROR(
                "No hay empresa. Ejecuta primero: python manage.py seed_demo"
            ))
            raise SystemExit(1)

        tenant = company.tenant
        user = User.objects.filter(is_active=True).order_by("date_joined").first()
        branch = Branch.objects.filter(company=company, is_active=True).first()
        if not branch:
            branch = Branch.objects.create(
                tenant=tenant, company=company, code="SUC-01", name="Sucursal Principal",
            )
        warehouse = Warehouse.objects.filter(company=company, is_active=True).first()
        if not warehouse:
            warehouse = Warehouse.objects.create(
                tenant=tenant, company=company, branch=branch,
                code="ALM-01", name="Almacén Principal",
            )

        # Monedas
        for code, name, symbol in [
            ("VES", "Bolívar", "Bs."),
            ("USD", "Dólar estadounidense", "$"),
        ]:
            Currency.objects.get_or_create(
                code=code, defaults={"name": name, "symbol": symbol, "decimal_places": 2}
            )

        # Tasas históricas (no sobrescribe: si existe misma fecha, crea otra)
        for days_ago, rate in [(7, "36.20"), (3, "36.40"), (0, "36.55")]:
            ed = date.today() - timedelta(days=days_ago)
            exists = ExchangeRate.objects.filter(
                company=company, base_currency="USD", quote_currency="VES",
                effective_date=ed, rate=Decimal(rate),
            ).exists()
            if not exists:
                CurrencyService.register_rate(
                    company,
                    base="USD", quote="VES", rate=Decimal(rate),
                    effective_date=ed, source=ExchangeRate.Source.MANUAL,
                    notes=f"Seed Block A día -{days_ago}", user=user,
                )

        # Unidades / categoría
        unit, _ = UnitOfMeasure.objects.get_or_create(
            company=company, code="UND",
            defaults={"tenant": tenant, "name": "Unidad"},
        )
        cat, _ = Category.objects.get_or_create(
            company=company, code="GEN",
            defaults={"tenant": tenant, "name": "General"},
        )

        # Productos con stock controlado
        products_spec = [
            ("PROD-OK", "Producto con stock", "25.00", "10.00", Decimal("50")),
            ("PROD-LOW", "Producto stock bajo", "15.00", "6.00", Decimal("2")),
            ("PROD-ZERO", "Producto sin stock", "40.00", "20.00", Decimal("0")),
            ("SERV-01", "Servicio instalación", "30.00", "0", None),  # no inventariable
        ]
        products = {}
        for sku, name, price, cost, stock_qty in products_spec:
            inv = stock_qty is not None
            prod, created = Product.objects.get_or_create(
                company=company, sku=sku,
                defaults={
                    "tenant": tenant,
                    "name": name,
                    "category": cat,
                    "unit": unit,
                    "sale_price": Decimal(price),
                    "cost": Decimal(cost),
                    "tax_rate": Decimal("16"),
                    "barcode": sku,
                    "product_type": Product.TYPE_PHYSICAL if inv else Product.TYPE_SERVICE,
                    "track_inventory": inv,
                },
            )
            prod.sale_price = Decimal(price)
            prod.cost = Decimal(cost)
            prod.product_type = Product.TYPE_PHYSICAL if inv else Product.TYPE_SERVICE
            prod.track_inventory = bool(inv)
            prod.barcode = sku
            prod.save()
            products[sku] = prod
            if inv and stock_qty and stock_qty > 0:
                bal, _ = StockBalance.objects.get_or_create(
                    company=company, warehouse=warehouse, product=prod, variant=None,
                    defaults={
                        "tenant": tenant,
                        "quantity_on_hand": Decimal("0"),
                        "avg_cost": Decimal(cost),
                    },
                )
                if bal.quantity_on_hand < stock_qty:
                    # Ajuste entrada vía documento
                    from apps.inventory.models import StockDocument, StockDocumentLine
                    doc = StockDocument.objects.create(
                        tenant=tenant, company=company, branch=branch, warehouse=warehouse,
                        document_type=StockDocument.TYPE_ADJUSTMENT
                        if hasattr(StockDocument, "TYPE_ADJUSTMENT")
                        else getattr(StockDocument, "TYPE_OTHER", "other"),
                        number=f"SEED-{sku}",
                        status=StockDocument.STATUS_DRAFT,
                        document_date=date.today(),
                        reason=f"Seed stock {sku}",
                        created_by=user,
                    )
                    # Prefer purchase receipt type for positive stock
                    if hasattr(StockDocument, "TYPE_PURCHASE_RECEIPT"):
                        doc.document_type = StockDocument.TYPE_PURCHASE_RECEIPT
                        doc.save(update_fields=["document_type"])
                    need = stock_qty - Decimal(str(bal.quantity_on_hand or 0))
                    if need > 0:
                        StockDocumentLine.objects.create(
                            tenant=tenant, company=company, document=doc,
                            product=prod, quantity=need, unit_cost=Decimal(cost),
                        )
                        try:
                            InventoryService.apply_document(doc, user=user)
                        except Exception as e:
                            self.stdout.write(self.style.WARNING(f"Stock {sku}: {e}"))
                            bal.quantity_on_hand = stock_qty
                            bal.avg_cost = Decimal(cost)
                            bal.save()

        # Cliente contado (límite 0) y cliente crédito
        cust_cash, _ = Customer.objects.get_or_create(
            company=company, code="CF-001",
            defaults={
                "tenant": tenant,
                "full_name": "Consumidor Final",
                "legal_name": "Consumidor Final",
                "credit_limit": Decimal("0"),
                "credit_blocked": False,
            },
        )
        cust_cash.credit_limit = Decimal("0")
        cust_cash.credit_blocked = False
        cust_cash.save(update_fields=["credit_limit", "credit_blocked"])

        cust_credit, _ = Customer.objects.get_or_create(
            company=company, code="CLI-CRED",
            defaults={
                "tenant": tenant,
                "full_name": "Cliente Crédito SA",
                "legal_name": "Cliente Crédito SA",
                "credit_limit": Decimal("1000"),
                "credit_blocked": False,
            },
        )
        cust_credit.credit_limit = Decimal("1000")
        cust_credit.save(update_fields=["credit_limit"])

        # Proveedor
        Supplier.objects.get_or_create(
            company=company, code="PROV-01",
            defaults={
                "tenant": tenant,
                "legal_name": "Proveedor Demo CA",
                "tax_id": "J-SEED-0001",
            },
        )

        # Métodos de pago
        # Métodos de pago con moneda explícita (sin genéricos duplicados)
        for code, name, mtype, cur in [
            ("CASH-USD", "Efectivo USD", "cash", "USD"),
            ("CASH-VES", "Efectivo Bs", "cash", "VES"),
            ("TRANSFER-USD", "Transferencia USD", "transfer", "USD"),
            ("TRANSFER-VES", "Transferencia Bs", "transfer", "VES"),
            ("ZELLE", "Zelle", "transfer", "USD"),
        ]:
            PaymentMethod.objects.get_or_create(
                company=company,
                code=code,
                defaults={
                    "tenant": tenant,
                    "name": name,
                    "method_type": mtype,
                    "currency": cur,
                    "is_active": True,
                },
            )
        PaymentMethod.objects.filter(
            company=company, code__in=["CASH", "TRANSFER"]
        ).update(is_active=False)

        # Canal POS
        SalesChannel.objects.get_or_create(
            company=company, code="POS",
            defaults={"tenant": tenant, "name": "Punto de venta"},
        )

        # Caja + sesión abierta
        reg, _ = CashRegister.objects.get_or_create(
            company=company, code="CAJA-01",
            defaults={
                "tenant": tenant, "branch": branch, "name": "Caja Principal",
                "currency": "VES",
            },
        )
        from apps.cash_registers.models import CashSession
        open_sess = CashSession.objects.filter(
            cash_register=reg, status=CashSession.Status.OPEN, is_active=True
        ).first()
        if not open_sess and user:
            try:
                CashRegisterService.open_session(
                    reg, user, opening_amount=Decimal("100.00"), currency="VES",
                    notes="Seed Block A",
                )
            except Exception as e:
                self.stdout.write(self.style.WARNING(f"Caja: {e}"))

        # Series documentales
        for code, dtype, prefix, is_fiscal in [
            ("TICKET", DocumentSeries.DocumentType.NON_FISCAL, "T-", False),
            ("FACT", DocumentSeries.DocumentType.INVOICE, "F-", True),
            ("CONT", DocumentSeries.DocumentType.CONTINGENCY, "C-", False),
        ]:
            DocumentSeries.objects.get_or_create(
                company=company, code=code,
                defaults={
                    "tenant": tenant,
                    "name": code,
                    "document_type": dtype,
                    "prefix": prefix,
                    "next_number": 1,
                    "padding": 8,
                    "is_fiscal": is_fiscal,
                    "branch": branch,
                },
            )


        # Lotes FEFO de demostración sobre PROD-OK
        from apps.inventory.models import ProductLot
        prod_ok = products.get("PROD-OK")
        if prod_ok:
            prod_ok.track_lots = True
            prod_ok.save(update_fields=["track_lots"])
            # Reparte el stock en 2 lotes
            bal = StockBalance.objects.filter(
                company=company, warehouse=warehouse, product=prod_ok
            ).first()
            total = Decimal(str(bal.quantity_on_hand if bal else 50))
            q1 = (total // 2) if total else Decimal("0")
            q2 = total - q1
            ProductLot.objects.update_or_create(
                company=company, product=prod_ok, lot_number="LOTE-A",
                defaults={
                    "tenant": tenant,
                    "warehouse": warehouse,
                    "expires_at": date.today() + timedelta(days=30),
                    "quantity": q1,
                    "supplier_ref": "SEED",
                },
            )
            ProductLot.objects.update_or_create(
                company=company, product=prod_ok, lot_number="LOTE-B",
                defaults={
                    "tenant": tenant,
                    "warehouse": warehouse,
                    "expires_at": date.today() + timedelta(days=90),
                    "quantity": q2,
                    "supplier_ref": "SEED",
                },
            )

        self.stdout.write(self.style.SUCCESS(
            f"Seed Block A OK — empresa={company.code} "
            f"productos={list(products.keys())} "
            f"cliente_contado={cust_cash.code} (credit_limit=0) "
            f"cliente_credito={cust_credit.code} "
            f"warehouse={warehouse.code}"
        ))
        self.stdout.write(
            "Pruebas sugeridas:\n"
            "  1) POS: PROD-OK x1 + pago efectivo → debe confirmar\n"
            "  2) POS: PROD-ZERO x1 → debe bloquear por stock\n"
            "  3) POS: PROD-LOW x5 → debe bloquear (solo hay 2)\n"
            "  4) Venta a crédito CLI-CRED sin pago → OK si ≤1000\n"
            "  5) Contado CF-001 con pago total → no debe fallar crédito\n"
        )
