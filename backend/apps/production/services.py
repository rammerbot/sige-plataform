"""Servicios de producción y restaurante."""
from decimal import Decimal
from django.db import transaction
from django.utils import timezone


class ProductionService:
    @staticmethod
    def _order_number(company):
        from apps.production.models import ProductionOrder
        n = ProductionOrder.objects.filter(company=company).count() + 1
        return f"PO-{n:06d}"

    @classmethod
    @transaction.atomic
    def release(cls, order):
        if order.status != order.Status.DRAFT:
            raise ValueError("Solo se liberan órdenes en borrador.")
        order.status = order.Status.RELEASED
        order.save(update_fields=["status", "updated_at"])
        return order

    @classmethod
    @transaction.atomic
    def complete(cls, order, user=None):
        """
        Consume componentes (salida) y genera entrada del producto terminado.
        Spec: descuenta ingredientes según receta.
        """
        from apps.production.models import ProductionOrder
        from apps.inventory.models import StockDocument, StockDocumentLine
        from apps.inventory.services import InventoryService

        if order.status not in (order.Status.RELEASED, order.Status.IN_PROGRESS):
            raise ValueError("La orden debe estar liberada o en proceso.")

        bom = order.bom
        company = order.company
        branch = order.warehouse.branch
        factor = order.quantity / bom.output_quantity

        # Documento de consumo de componentes
        cons = StockDocument.objects.create(
            tenant=company.tenant, company=company,
            document_type=StockDocument.TYPE_CONSUMPTION,
            number=f"CON-{order.number}", status=StockDocument.STATUS_DRAFT,
            branch=branch, warehouse=order.warehouse, document_date=timezone.localdate(),
            notes=f"Consumo producción {order.number}", created_by=user,
        )
        for line in bom.lines.select_related("component"):
            qty = (line.quantity * factor * (1 + line.waste_percent / Decimal("100"))).quantize(Decimal("0.000001"))
            StockDocumentLine.objects.create(
                tenant=company.tenant, company=company, document=cons,
                product=line.component, quantity=qty, unit_cost=Decimal("0"),
                notes=f"BOM {bom.code}",
            )
        InventoryService.apply_document(cons, user=user)

        # Entrada de producto terminado
        prod_doc = StockDocument.objects.create(
            tenant=company.tenant, company=company,
            document_type=StockDocument.TYPE_PRODUCTION,
            number=f"PRD-{order.number}", status=StockDocument.STATUS_DRAFT,
            branch=branch, warehouse=order.warehouse, document_date=timezone.localdate(),
            notes=f"Producción {order.number}", created_by=user,
        )
        StockDocumentLine.objects.create(
            tenant=company.tenant, company=company, document=prod_doc,
            product=bom.product, quantity=order.quantity, unit_cost=Decimal("0"),
        )
        InventoryService.apply_document(prod_doc, user=user)

        order.status = order.Status.COMPLETED
        order.completed_at = timezone.now()
        order.save(update_fields=["status", "completed_at", "updated_at"])
        return order


class RestaurantService:
    @staticmethod
    def _order_number(company):
        from apps.production.models import TableOrder
        n = TableOrder.objects.filter(company=company).count() + 1
        return f"TORD-{n:06d}"

    @classmethod
    @transaction.atomic
    def open_table(cls, table, waiter=None, covers=1, customer=None):
        from apps.production.models import TableOrder, DiningTable
        if table.status == DiningTable.Status.OCCUPIED:
            raise ValueError("La mesa ya está ocupada.")
        order = TableOrder.objects.create(
            tenant=table.tenant, company=table.company,
            table=table, number=cls._order_number(table.company),
            waiter=waiter, covers=covers, customer=customer,
        )
        table.status = DiningTable.Status.OCCUPIED
        table.save(update_fields=["status", "updated_at"])
        return order

    @classmethod
    def add_line(cls, order, product, quantity, unit_price=None, modifiers=None, notes=""):
        from apps.production.models import TableOrderLine
        qty = Decimal(str(quantity))
        price = Decimal(str(unit_price if unit_price is not None else (product.sale_price or 0)))
        line = TableOrderLine.objects.create(
            tenant=order.tenant, company=order.company, order=order,
            product=product, quantity=qty, unit_price=price,
            line_total=(qty * price).quantize(Decimal("0.0001")),
            modifiers=modifiers or [], notes=notes or "",
        )
        if order.status == order.Status.OPEN:
            order.status = order.Status.SENT
            order.save(update_fields=["status", "updated_at"])
        return line

    @classmethod
    @transaction.atomic
    def bill_order(cls, order, user=None):
        """Cierra comanda generando Sale (sin auto-confirmar stock de combos/recetas vía sale)."""
        from apps.sales.models import Sale, SaleLine
        from apps.sales.services import SalesService
        from apps.production.models import DiningTable

        if order.status == order.Status.BILLED:
            return order
        if not order.lines.exists():
            raise ValueError("La comanda no tiene líneas.")

        table = order.table
        branch = table.area.branch
        # warehouse: first of branch
        warehouse = branch.warehouses.filter(is_active=True).first()
        company = order.company
        sale = Sale.objects.create(
            tenant=company.tenant, company=company, branch=branch, warehouse=warehouse,
            customer=order.customer, number=f"VT-{order.number}",
            seller=order.waiter or user, currency="VES",
            notes=f"Mesa {table.code}",
        )
        for line in order.lines.exclude(prep_status="cancelled"):
            SaleLine.objects.create(
                tenant=company.tenant, company=company, sale=sale,
                product=line.product, quantity=line.quantity,
                unit_price=line.unit_price, unit_cost=getattr(line.product, "cost", 0) or 0,
            )
        SalesService.confirm_sale(sale, user=user or order.waiter)
        order.sale = sale
        order.status = order.Status.BILLED
        order.save(update_fields=["sale", "status", "updated_at"])
        table.status = DiningTable.Status.FREE
        table.save(update_fields=["status", "updated_at"])
        return order
