"""Bloque V1 – políticas de venta, descuentos, devolución."""
from decimal import Decimal
import pytest
from django.core.exceptions import ValidationError
from apps.accounts.models import User
from apps.tenants.models import Tenant
from apps.companies.models import Company, CompanySettings
from apps.branches.models import Branch
from apps.warehouses.models import Warehouse
from apps.permissions.models import Role, UserMembership
from apps.catalog.models import Product, Category, Brand, UnitOfMeasure
from apps.customers.models import Customer
from apps.sales.models import Sale, SaleLine, PaymentMethod, SalesReturn, SalesReturnLine
from apps.sales.services import SalesService
from apps.inventory.services import InventoryService


@pytest.fixture
def v1_setup(db):
    tenant = Tenant.objects.create(name="T V1", slug="tv1")
    company = Company.objects.create(tenant=tenant, code="CV1", legal_name="Co V1", tax_id="J-V1")
    CompanySettings.objects.create(
        company=company,
        allow_negative_stock=False,
        max_line_discount_percent=Decimal("15"),
        require_cash_session_on_sale=False,
    )
    branch = Branch.objects.create(
        tenant=tenant, company=company, code="B1", name="B1", is_main=True
    )
    warehouse = Warehouse.objects.create(
        tenant=tenant, company=company, branch=branch, code="W1", name="W1"
    )
    user = User.objects.create_user(email="v1@test.com", password="x")
    role = Role.objects.create(tenant=tenant, company=company, code="ADM", name="Admin")
    UserMembership.objects.create(
        user=user, tenant=tenant, company=company, role=role, is_active=True
    )
    unit = UnitOfMeasure.objects.create(
        tenant=tenant, company=company, code="UND", name="Unidad"
    )
    cat = Category.objects.create(tenant=tenant, company=company, code="G", name="General")
    brand = Brand.objects.create(tenant=tenant, company=company, name="Marca")
    product = Product.objects.create(
        tenant=tenant,
        company=company,
        sku="P-V1",
        name="Prod V1",
        category=cat,
        brand=brand,
        unit=unit,
        cost=Decimal("40"),
        sale_price=Decimal("100"),
        track_inventory=True,
        product_type=getattr(Product, "TYPE_PHYSICAL", "physical"),
    )
    InventoryService.create_initial_stock(
        company=company,
        warehouse=warehouse,
        product=product,
        quantity=Decimal("10"),
        unit_cost=Decimal("40"),
    )
    customer = Customer.objects.create(
        tenant=tenant,
        company=company,
        code="C1",
        person_type=Customer.PersonType.NATURAL,
        full_name="Cliente V1",
        credit_limit=Decimal("1000"),
    )
    Customer.objects.create(
        tenant=tenant,
        company=company,
        code="WALK-IN",
        person_type=Customer.PersonType.NATURAL,
        full_name="Cliente ocasional",
        classification=Customer.Classification.OCCASIONAL,
        credit_limit=Decimal("0"),
    )
    pm = PaymentMethod.objects.create(
        tenant=tenant,
        company=company,
        code="CASH",
        name="Efectivo",
        method_type=PaymentMethod.MethodType.CASH,
    )
    return {
        "tenant": tenant,
        "company": company,
        "branch": branch,
        "warehouse": warehouse,
        "user": user,
        "product": product,
        "customer": customer,
        "pm": pm,
    }


def _make_sale(ctx, discount=0, qty=1, number_suffix="1"):
    sale = Sale.objects.create(
        tenant=ctx["tenant"],
        company=ctx["company"],
        branch=ctx["branch"],
        warehouse=ctx["warehouse"],
        customer=ctx["customer"],
        number=f"VT-V1-{number_suffix}",
        currency="USD",
        exchange_rate=Decimal("36.5"),
        created_by=ctx["user"],
        seller=ctx["user"],
    )
    SaleLine.objects.create(
        tenant=ctx["tenant"],
        company=ctx["company"],
        sale=sale,
        product=ctx["product"],
        quantity=Decimal(str(qty)),
        unit_price=Decimal("100"),
        discount_percent=Decimal(str(discount)),
        tax_rate=Decimal("0"),
    )
    return sale


@pytest.mark.django_db
def test_discount_over_max_blocked(v1_setup):
    sale = _make_sale(v1_setup, discount=25, number_suffix="d25")
    with pytest.raises(ValidationError, match="Descuento"):
        SalesService.confirm_sale(sale, user=v1_setup["user"])


@pytest.mark.django_db
def test_discount_within_max_ok(v1_setup):
    sale = _make_sale(v1_setup, discount=10, number_suffix="d10")
    SalesService.confirm_sale(sale, user=v1_setup["user"])
    sale.refresh_from_db()
    assert sale.status == Sale.Status.CONFIRMED
    assert sale.total == Decimal("90.0000")


@pytest.mark.django_db
def test_return_restocks(v1_setup):
    sale = _make_sale(v1_setup, discount=0, qty=2, number_suffix="ret")
    SalesService.confirm_sale(sale, user=v1_setup["user"])
    line = sale.lines.first()
    ret = SalesReturn.objects.create(
        tenant=v1_setup["tenant"],
        company=v1_setup["company"],
        sale=sale,
        warehouse=v1_setup["warehouse"],
        number="DEV-V1-1",
        resolution=SalesReturn.Resolution.CREDIT_NOTE,
        reason="Defecto",
        restock=True,
    )
    SalesReturnLine.objects.create(
        tenant=v1_setup["tenant"],
        company=v1_setup["company"],
        sales_return=ret,
        sale_line=line,
        product=v1_setup["product"],
        quantity=Decimal("1"),
        unit_price=Decimal("100"),
        condition="good",
    )
    SalesService.confirm_return(ret, user=v1_setup["user"])
    ret.refresh_from_db()
    sale.refresh_from_db()
    line.refresh_from_db()
    assert ret.status == SalesReturn.Status.CONFIRMED
    assert line.quantity_returned == Decimal("1")
    assert sale.status == Sale.Status.PARTIALLY_RETURNED


@pytest.mark.django_db
def test_require_cash_session_blocks(v1_setup):
    st = v1_setup["company"].settings
    st.require_cash_session_on_sale = True
    st.save(update_fields=["require_cash_session_on_sale"])
    sale = _make_sale(v1_setup, number_suffix="cash")
    with pytest.raises(ValidationError, match="caja"):
        SalesService.confirm_sale(sale, user=v1_setup["user"])
