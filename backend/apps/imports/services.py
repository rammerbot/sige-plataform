"""Importación masiva con validación previa (Spec §26.1)."""
import csv
import io
from decimal import Decimal, InvalidOperation


class ImportService:
    PRODUCT_REQUIRED = ("sku", "name")

    @classmethod
    def parse_file(cls, content: bytes, filename: str):
        name = (filename or "").lower()
        if name.endswith(".xlsx"):
            from openpyxl import load_workbook
            wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            ws = wb.active
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                return [], []
            headers = [str(h).strip().lower() if h is not None else "" for h in rows[0]]
            data = []
            for row in rows[1:]:
                data.append({headers[i]: (row[i] if i < len(row) else None) for i in range(len(headers))})
            return headers, data
        # CSV
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        headers = [h.strip().lower() for h in (reader.fieldnames or [])]
        data = [{k.strip().lower(): v for k, v in row.items()} for row in reader]
        return headers, data

    @classmethod
    def validate_products(cls, company, rows):
        from apps.catalog.models import Product
        existing = set(Product.objects.filter(company=company).values_list("sku", flat=True))
        valid, invalid, duplicates = [], [], []
        for i, row in enumerate(rows, start=2):
            sku = str(row.get("sku") or "").strip()
            name = str(row.get("name") or "").strip()
            errs = []
            if not sku:
                errs.append("sku requerido")
            if not name:
                errs.append("name requerido")
            if sku and sku in existing:
                duplicates.append({"row": i, "sku": sku, "message": "SKU duplicado en sistema"})
                continue
            if errs:
                invalid.append({"row": i, "errors": errs, "data": row})
            else:
                valid.append({"row": i, "data": row})
                existing.add(sku)
        return valid, invalid, duplicates

    @classmethod
    def confirm_products(cls, company, valid_rows, user=None):
        from apps.catalog.models import Product, Category, UnitOfMeasure, Brand
        unit = UnitOfMeasure.objects.filter(company=company).first()
        if not unit:
            unit = UnitOfMeasure.objects.create(
                tenant=company.tenant, company=company, code="UND", name="Unidad"
            )
        cat = Category.objects.filter(company=company).first()
        if not cat:
            cat = Category.objects.create(
                tenant=company.tenant, company=company, code="GEN", name="General"
            )
        created = []
        for item in valid_rows:
            d = item["data"]
            cost = Decimal("0")
            price = Decimal("0")
            try:
                if d.get("cost") not in (None, ""):
                    cost = Decimal(str(d["cost"]))
            except InvalidOperation:
                pass
            try:
                if d.get("sale_price") not in (None, ""):
                    price = Decimal(str(d["sale_price"]))
            except InvalidOperation:
                pass
            p = Product.objects.create(
                tenant=company.tenant, company=company,
                sku=str(d["sku"]).strip(), name=str(d["name"]).strip(),
                category=cat, unit=unit, cost=cost, sale_price=price,
                track_inventory=True, product_type=Product.TYPE_PHYSICAL,
            )
            created.append(str(p.id))
        return created

    @classmethod
    def validate_customers(cls, company, rows):
        from apps.customers.models import Customer
        existing = set(Customer.objects.filter(company=company).values_list("code", flat=True))
        valid, invalid, duplicates = [], [], []
        for i, row in enumerate(rows, start=2):
            code = str(row.get("code") or "").strip()
            name = str(row.get("name") or row.get("legal_name") or row.get("trade_name") or "").strip()
            errs = []
            if not code:
                errs.append("code requerido")
            if not name:
                errs.append("name requerido")
            if code and code in existing:
                duplicates.append({"row": i, "code": code, "message": "Código duplicado"})
                continue
            if errs:
                invalid.append({"row": i, "errors": errs, "data": row})
            else:
                valid.append({"row": i, "data": row})
                existing.add(code)
        return valid, invalid, duplicates

    @classmethod
    def confirm_customers(cls, company, valid_rows, user=None):
        from apps.customers.models import Customer
        created = []
        for item in valid_rows:
            d = item["data"]
            c = Customer.objects.create(
                tenant=company.tenant,
                company=company,
                code=str(d.get("code") or "").strip(),
                legal_name=str(d.get("legal_name") or d.get("name") or "").strip(),
                trade_name=str(d.get("trade_name") or "").strip(),
                tax_id=str(d.get("tax_id") or d.get("rif") or "").strip(),
                email=str(d.get("email") or "").strip(),
                phone=str(d.get("phone") or "").strip(),
            )
            created.append(str(c.id))
        return created

    @classmethod
    def validate_suppliers(cls, company, rows):
        from apps.suppliers.models import Supplier
        existing = set(Supplier.objects.filter(company=company).values_list("code", flat=True))
        valid, invalid, duplicates = [], [], []
        for i, row in enumerate(rows, start=2):
            code = str(row.get("code") or "").strip()
            name = str(row.get("legal_name") or row.get("name") or "").strip()
            errs = []
            if not code:
                errs.append("code requerido")
            if not name:
                errs.append("legal_name requerido")
            if code and code in existing:
                duplicates.append({"row": i, "code": code, "message": "Código duplicado"})
                continue
            if errs:
                invalid.append({"row": i, "errors": errs, "data": row})
            else:
                valid.append({"row": i, "data": row})
                existing.add(code)
        return valid, invalid, duplicates

    @classmethod
    def confirm_suppliers(cls, company, valid_rows, user=None):
        from apps.suppliers.models import Supplier
        created = []
        for item in valid_rows:
            d = item["data"]
            s = Supplier.objects.create(
                tenant=company.tenant,
                company=company,
                code=str(d.get("code") or "").strip(),
                legal_name=str(d.get("legal_name") or d.get("name") or "").strip(),
                trade_name=str(d.get("trade_name") or "").strip(),
                tax_id=str(d.get("tax_id") or d.get("rif") or "").strip(),
                email=str(d.get("email") or "").strip(),
                phone=str(d.get("phone") or "").strip(),
            )
            created.append(str(s.id))
        return created

    @classmethod
    def validate_inventory_initial(cls, company, rows):
        from apps.catalog.models import Product
        from apps.warehouses.models import Warehouse
        products = {p.sku: p for p in Product.objects.filter(company=company)}
        warehouses = {w.code: w for w in Warehouse.objects.filter(company=company)}
        valid, invalid, duplicates = [], [], []
        for i, row in enumerate(rows, start=2):
            sku = str(row.get("sku") or "").strip()
            wh_code = str(row.get("warehouse") or row.get("warehouse_code") or "").strip()
            qty = row.get("quantity")
            errs = []
            if not sku or sku not in products:
                errs.append("sku no existe")
            if not wh_code or wh_code not in warehouses:
                errs.append("warehouse no existe")
            try:
                q = float(qty or 0)
                if q <= 0:
                    errs.append("quantity debe ser > 0")
            except (TypeError, ValueError):
                errs.append("quantity inválida")
            if errs:
                invalid.append({"row": i, "errors": errs, "data": row})
            else:
                valid.append({"row": i, "data": row, "product_id": str(products[sku].id), "warehouse_id": str(warehouses[wh_code].id)})
        return valid, invalid, duplicates

    @classmethod
    def confirm_inventory_initial(cls, company, valid_rows, user=None):
        from apps.inventory.services import InventoryService
        from apps.catalog.models import Product
        from apps.warehouses.models import Warehouse
        created = []
        for item in valid_rows:
            d = item["data"]
            product = Product.objects.get(id=item["product_id"])
            warehouse = Warehouse.objects.get(id=item["warehouse_id"])
            qty = d.get("quantity")
            cost = d.get("unit_cost") or d.get("cost") or "0"
            try:
                InventoryService.create_initial_stock(
                    company=company,
                    warehouse=warehouse,
                    product=product,
                    quantity=qty,
                    unit_cost=cost,
                    user=user,
                )
                created.append(f"{product.sku}@{warehouse.code}")
            except Exception as e:
                created.append(f"ERR:{product.sku}:{e}")
        return created
