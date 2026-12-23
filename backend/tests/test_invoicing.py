"""Tests Fase 7 – Facturación y fiscalidad (Spec §13, RB-016)."""
from decimal import Decimal
import pytest
from django.utils import timezone
from apps.accounts.models import User
from apps.tenants.models import Tenant
from apps.companies.models import Company
from apps.branches.models import Branch
from apps.permissions.models import Role, UserMembership
from apps.customers.models import Customer
from apps.catalog.models import Product, Category, Brand, UnitOfMeasure
from apps.warehouses.models import Warehouse
from apps.sales.models import Sale, SaleLine
from apps.sales.services import SalesService
from apps.inventory.services import InventoryService
from apps.taxes.models import Tax, TaxRate
from apps.taxes.services import TaxEngine
from apps.invoicing.models import DocumentSeries, FiscalDocument
from apps.invoicing.services import InvoicingService


@pytest.fixture
def inv_setup(db):
    tenant = Tenant.objects.create(name="T Inv", slug="tinv")
    company = Company.objects.create(tenant=tenant, code="CI", legal_name="Co Inv", tax_id="J-12345678-9")
    branch = Branch.objects.create(tenant=tenant, company=company, code="B1", name="Branch")
    warehouse = Warehouse.objects.create(tenant=tenant, company=company, branch=branch, code="W1", name="WH")
    user = User.objects.create_user(email="inv@test.com", password="Test1234!")
    role, _ = Role.objects.get_or_create(code="admin", tenant=tenant, defaults={"name": "Admin"})
    UserMembership.objects.create(user=user, tenant=tenant, company=company, role=role, is_active=True)
    unit = UnitOfMeasure.objects.create(tenant=tenant, company=company, code="UND", name="Unidad")
    cat = Category.objects.create(tenant=tenant, company=company, code="G", name="G")
    brand = Brand.objects.create(tenant=tenant, company=company, name="M")
    product = Product.objects.create(
        tenant=tenant, company=company, sku="PI1", name="Prod Inv", category=cat, brand=brand,
        unit=unit, cost=Decimal("5"), sale_price=Decimal("100"), track_inventory=True,
        product_type=Product.TYPE_PHYSICAL,
    )
    InventoryService.create_initial_stock(
        company=company, warehouse=warehouse, product=product,
        quantity=Decimal("100"), unit_cost=Decimal("5"),
    )
    customer = Customer.objects.create(
        tenant=tenant, company=company, code="CI1", full_name="Cliente Fiscal",
        tax_id="V-11111111", person_type=Customer.PersonType.NATURAL,
        credit_limit=Decimal("10000"), credit_days=0,
    )
    tax = Tax.objects.create(tenant=tenant, company=company, code="IVA", name="IVA", tax_type=Tax.TaxType.VAT)
    rate = TaxRate.objects.create(
        tenant=tenant, company=company, tax=tax, code="IVA16", name="16%",
        rate_percent=Decimal("16"), valid_from=timezone.localdate(), is_default=True,
    )
    series = DocumentSeries.objects.create(
        tenant=tenant, company=company, code="FAC", name="Facturas",
        document_type=DocumentSeries.DocumentType.INVOICE, prefix="F-", next_number=1, padding=6,
        is_fiscal=True, control_number_next=100, branch=branch,
    )
    nc_series = DocumentSeries.objects.create(
        tenant=tenant, company=company, code="NC", name="NC",
        document_type=DocumentSeries.DocumentType.CREDIT_NOTE, prefix="NC-", next_number=1, padding=6,
        is_fiscal=True, branch=branch,
    )
    return dict(
        tenant=tenant, company=company, branch=branch, warehouse=warehouse, user=user,
        product=product, customer=customer, tax=tax, rate=rate, series=series, nc_series=nc_series,
    )


@pytest.mark.django_db
class TestInvoicing:
    def test_tax_engine_compute(self):
        result = TaxEngine.compute_line(Decimal("2"), Decimal("100"), Decimal("10"), Decimal("16"))
        # gross 200, discount 20, base 180, tax 28.8, total 208.8
        assert result["taxable_base"] == Decimal("180.0000")
        assert result["tax_amount"] == Decimal("28.8000")

    def test_issue_invoice_from_sale_immutable(self, inv_setup):
        d = inv_setup
        sale = Sale.objects.create(
            tenant=d["tenant"], company=d["company"], branch=d["branch"],
            warehouse=d["warehouse"], customer=d["customer"], number="VT-INV-1", seller=d["user"],
            currency="VES",
        )
        SaleLine.objects.create(
            tenant=d["tenant"], company=d["company"], sale=sale,
            product=d["product"], quantity=Decimal("1"), unit_price=Decimal("100"),
            unit_cost=Decimal("5"), tax_rate=Decimal("16"),
        )
        SalesService.confirm_sale(sale, user=d["user"])
        # pay fully so no AR noise
        from apps.sales.models import PaymentMethod
        from apps.sales.services import SalesService as SS
        pm = PaymentMethod.objects.create(
            tenant=d["tenant"], company=d["company"], code="CASH", name="Cash", method_type="cash"
        )
        SS.register_payment(sale, pm, sale.total, user=d["user"])

        doc = InvoicingService.create_from_sale(sale, d["series"], user=d["user"])
        assert doc.status == FiscalDocument.Status.DRAFT
        issued = InvoicingService.issue(doc, user=d["user"])
        assert issued.status == FiscalDocument.Status.ISSUED
        assert issued.number.startswith("F-")
        assert issued.control_number == "100"
        assert issued.issued_payload is not None
        assert issued.tax_total > 0

        # second issue gets next number
        sale2 = Sale.objects.create(
            tenant=d["tenant"], company=d["company"], branch=d["branch"],
            warehouse=d["warehouse"], customer=d["customer"], number="VT-INV-2", seller=d["user"],
        )
        SaleLine.objects.create(
            tenant=d["tenant"], company=d["company"], sale=sale2,
            product=d["product"], quantity=Decimal("1"), unit_price=Decimal("50"),
            unit_cost=Decimal("5"), tax_rate=Decimal("16"),
        )
        SalesService.confirm_sale(sale2, user=d["user"])
        SS.register_payment(sale2, pm, sale2.total, user=d["user"])
        doc2 = InvoicingService.create_from_sale(sale2, d["series"], user=d["user"])
        issued2 = InvoicingService.issue(doc2, user=d["user"])
        assert issued2.number != issued.number
        assert issued2.control_number == "101"

    def test_credit_note_references_original(self, inv_setup):
        d = inv_setup
        sale = Sale.objects.create(
            tenant=d["tenant"], company=d["company"], branch=d["branch"],
            warehouse=d["warehouse"], customer=d["customer"], number="VT-INV-3", seller=d["user"],
        )
        SaleLine.objects.create(
            tenant=d["tenant"], company=d["company"], sale=sale,
            product=d["product"], quantity=Decimal("1"), unit_price=Decimal("100"),
            unit_cost=Decimal("5"), tax_rate=Decimal("16"),
        )
        SalesService.confirm_sale(sale, user=d["user"])
        from apps.sales.models import PaymentMethod
        from apps.sales.services import SalesService as SS
        pm = PaymentMethod.objects.create(
            tenant=d["tenant"], company=d["company"], code="CASH2", name="Cash", method_type="cash"
        )
        SS.register_payment(sale, pm, sale.total, user=d["user"])
        doc = InvoicingService.create_from_sale(sale, d["series"], user=d["user"])
        issued = InvoicingService.issue(doc, user=d["user"])
        nc = InvoicingService.issue_credit_note(
            issued, d["nc_series"],
            [{"description": "Dev", "quantity": "1", "unit_price": "100", "tax_rate_percent": "16"}],
            reason="Devolución",
            user=d["user"],
        )
        assert nc.document_type == DocumentSeries.DocumentType.CREDIT_NOTE
        assert nc.related_document_id == issued.id
        assert nc.status == FiscalDocument.Status.ISSUED
