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
