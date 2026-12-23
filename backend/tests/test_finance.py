"""Tests Fase 6 – Finanzas (cajas, CxC, tesorería, tasas)."""
from decimal import Decimal
import pytest
from django.utils import timezone
from apps.accounts.models import User
from apps.tenants.models import Tenant
from apps.companies.models import Company
from apps.branches.models import Branch
from apps.permissions.models import Role, UserMembership
from apps.customers.models import Customer
from apps.sales.models import Sale, SaleLine, PaymentMethod
from apps.catalog.models import Product, Category, Brand, UnitOfMeasure
from apps.warehouses.models import Warehouse
from apps.inventory.services import InventoryService
from apps.sales.services import SalesService
from apps.receivables.models import AccountReceivable
from apps.receivables.services import ReceivableService
from apps.cash_registers.models import CashRegister, CashSession
from apps.cash_registers.services import CashRegisterService
from apps.treasury.models import FinancialAccount
from apps.treasury.services import TreasuryService
from apps.currencies.models import ExchangeRate
from apps.currencies.models import ExchangeRateService


@pytest.fixture
def fin_setup(db):
    tenant = Tenant.objects.create(name="T Fin", slug="tfin")
    company = Company.objects.create(tenant=tenant, code="CF", legal_name="Co Fin", tax_id="J-9")
    branch = Branch.objects.create(tenant=tenant, company=company, code="B1", name="Branch")
    warehouse = Warehouse.objects.create(tenant=tenant, company=company, branch=branch, code="W1", name="WH")
    user = User.objects.create_user(email="fin@test.com", password="Test1234!")
    role, _ = Role.objects.get_or_create(code="admin", tenant=tenant, defaults={"name": "Admin"})
    UserMembership.objects.create(user=user, tenant=tenant, company=company, role=role, is_active=True)
    unit = UnitOfMeasure.objects.create(tenant=tenant, company=company, code="UND", name="Unidad")
    cat = Category.objects.create(tenant=tenant, company=company, code="G", name="G")
    brand = Brand.objects.create(tenant=tenant, company=company, name="M")
    product = Product.objects.create(
        tenant=tenant, company=company, sku="PF1", name="Prod", category=cat, brand=brand,
        unit=unit, cost=Decimal("5"), sale_price=Decimal("10"), track_inventory=True,
        product_type=Product.TYPE_PHYSICAL,
    )
    InventoryService.create_initial_stock(
        company=company, warehouse=warehouse, product=product,
        quantity=Decimal("50"), unit_cost=Decimal("5"),
    )
    customer = Customer.objects.create(
        tenant=tenant, company=company, code="CF1", full_name="Cliente Fin",
        person_type=Customer.PersonType.NATURAL, credit_limit=Decimal("5000"), credit_days=15,
    )
    return dict(tenant=tenant, company=company, branch=branch, warehouse=warehouse,
                user=user, product=product, customer=customer)


@pytest.mark.django_db
class TestFinance:
    def test_credit_sale_creates_receivable(self, fin_setup):
        d = fin_setup
        sale = Sale.objects.create(
            tenant=d["tenant"], company=d["company"], branch=d["branch"],
            warehouse=d["warehouse"], customer=d["customer"], number="VT-FIN-1", seller=d["user"],
        )
        SaleLine.objects.create(
            tenant=d["tenant"], company=d["company"], sale=sale,
            product=d["product"], quantity=Decimal("3"), unit_price=Decimal("10"), unit_cost=Decimal("5"),
        )
        SalesService.confirm_sale(sale, user=d["user"])
        ar = AccountReceivable.objects.filter(sale=sale).first()
        assert ar is not None
        assert ar.balance > 0
        assert ar.status == AccountReceivable.Status.OPEN

    def test_receivable_payment_clears_balance(self, fin_setup):
        d = fin_setup
        sale = Sale.objects.create(
            tenant=d["tenant"], company=d["company"], branch=d["branch"],
            warehouse=d["warehouse"], customer=d["customer"], number="VT-FIN-2", seller=d["user"],
        )
        SaleLine.objects.create(
            tenant=d["tenant"], company=d["company"], sale=sale,
            product=d["product"], quantity=Decimal("2"), unit_price=Decimal("10"), unit_cost=Decimal("5"),
        )
        SalesService.confirm_sale(sale, user=d["user"])
        ar = AccountReceivable.objects.get(sale=sale)
        ReceivableService.apply_payment(ar, ar.balance, user=d["user"])
        ar.refresh_from_db()
        assert ar.status == AccountReceivable.Status.PAID
        assert ar.balance == 0

    def test_cash_session_difference(self, fin_setup):
        d = fin_setup
        reg = CashRegister.objects.create(
            tenant=d["tenant"], company=d["company"], branch=d["branch"],
            code="C1", name="Caja 1", currency="VES",
        )
        session = CashRegisterService.open_session(reg, d["user"], Decimal("100"))
        CashRegisterService.add_movement(session, "sale_cash", Decimal("50"), user=d["user"])
        session.refresh_from_db()
        assert session.expected_cash == Decimal("150")
        CashRegisterService.close_session(session, d["user"], Decimal("145"), difference_reason="faltante")
        session.refresh_from_db()
        assert session.difference == Decimal("-5")
        assert session.status == CashSession.Status.CLOSED

    def test_exchange_rate_history(self, fin_setup):
        d = fin_setup
        ExchangeRate.objects.create(
            tenant=d["tenant"], company=d["company"],
            base_currency="USD", quote_currency="VES",
            rate=Decimal("36.00"), effective_date=timezone.localdate(),
        )
        rate = ExchangeRateService.get_rate(d["company"], "USD", "VES")
        assert rate == Decimal("36.00")

    def test_treasury_transfer(self, fin_setup):
        d = fin_setup
        a = FinancialAccount.objects.create(
            tenant=d["tenant"], company=d["company"], code="A1", name="A1",
            account_type="bank", currency="VES", balance=Decimal("1000"),
        )
        b = FinancialAccount.objects.create(
            tenant=d["tenant"], company=d["company"], code="A2", name="A2",
            account_type="bank", currency="VES", balance=Decimal("0"),
        )
        TreasuryService.transfer(from_account=a, to_account=b, amount=Decimal("200"), user=d["user"])
        a.refresh_from_db()
        b.refresh_from_db()
        assert a.balance == Decimal("800")
        assert b.balance == Decimal("200")
