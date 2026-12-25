"""
Servicios de reportes – Spec §23 / CA-13.
Los indicadores se calculan desde operaciones confirmadas (no estimaciones sueltas).
Se indica si el valor es devengado, cobrado, pagado o estimado.
"""
from datetime import timedelta
from decimal import Decimal
from collections import defaultdict

from django.db.models import Sum, Count, F, Q, Avg, Min, Max
from django.db.models.functions import TruncDate, TruncWeek, TruncMonth, TruncYear
from django.utils import timezone


def _d(val):
    if val is None:
        return Decimal("0")
    return Decimal(val)


def _parse_dates(date_from=None, date_to=None):
    today = timezone.localdate()
    if not date_to:
        date_to = today
    if not date_from:
        date_from = date_to - timedelta(days=30)
    return date_from, date_to


class SalesReportService:
    """Spec 23.1 – Reportes de ventas."""

    @staticmethod
    def base_qs(company, date_from, date_to, branch_id=None):
        from apps.sales.models import Sale
        qs = Sale.objects.filter(
            company=company,
            is_active=True,
            status__in=["confirmed", "partial_return"],
            confirmed_at__date__gte=date_from,
            confirmed_at__date__lte=date_to,
        )
        if branch_id:
            qs = qs.filter(branch_id=branch_id)
        return qs

    @classmethod
    def summary(cls, company, date_from=None, date_to=None, branch_id=None):
        date_from, date_to = _parse_dates(date_from, date_to)
        qs = cls.base_qs(company, date_from, date_to, branch_id)
        agg = qs.aggregate(
            total_sales=Sum("total"),
            total_paid=Sum("amount_paid"),
            total_due=Sum("amount_due"),
            operations=Count("id"),
            avg_ticket=Avg("total"),
            discount_total=Sum("discount_total"),
        )
        from apps.sales.models import SalesReturn
        returns = SalesReturn.objects.filter(
            company=company, is_active=True, status="confirmed",
            confirmed_at__date__gte=date_from, confirmed_at__date__lte=date_to,
        )
        if branch_id:
            returns = returns.filter(sale__branch_id=branch_id)
        ret_agg = returns.aggregate(total=Sum("total"), count=Count("id"))
        return {
            "period": {"from": str(date_from), "to": str(date_to)},
            "basis": "devengado",  # ventas confirmadas
            "total_sales": str(_d(agg["total_sales"])),
            "total_collected": str(_d(agg["total_paid"])),
            "total_due": str(_d(agg["total_due"])),
            "operations": agg["operations"] or 0,
            "avg_ticket": str(_d(agg["avg_ticket"]).quantize(Decimal("0.01")) if agg["avg_ticket"] else "0"),
            "discounts": str(_d(agg["discount_total"])),
            "returns_total": str(_d(ret_agg["total"])),
            "returns_count": ret_agg["count"] or 0,
        }

    @classmethod
    def by_period(cls, company, granularity="day", date_from=None, date_to=None, branch_id=None):
        date_from, date_to = _parse_dates(date_from, date_to)
        qs = cls.base_qs(company, date_from, date_to, branch_id)
        trunc = {"day": TruncDate, "week": TruncWeek, "month": TruncMonth, "year": TruncYear}.get(
            granularity, TruncDate
        )
        rows = (
            qs.annotate(period=trunc("confirmed_at"))
            .values("period")
            .annotate(total=Sum("total"), operations=Count("id"))
            .order_by("period")
        )
        return {
            "granularity": granularity,
            "basis": "devengado",
            "rows": [
                {
                    "period": str(r["period"].date() if hasattr(r["period"], "date") else r["period"]),
                    "total": str(_d(r["total"])),
                    "operations": r["operations"],
                    "avg_ticket": str((_d(r["total"]) / r["operations"]).quantize(Decimal("0.01")) if r["operations"] else "0"),
                }
                for r in rows
            ],
        }

    @classmethod
    def by_dimension(cls, company, dimension="branch", date_from=None, date_to=None, branch_id=None):
        """dimension: branch | seller | product | category | customer | channel | payment_method"""
        date_from, date_to = _parse_dates(date_from, date_to)
        qs = cls.base_qs(company, date_from, date_to, branch_id)

        if dimension == "branch":
            rows = qs.values("branch_id", "branch__name", "branch__code").annotate(
                total=Sum("total"), operations=Count("id")
            ).order_by("-total")
            return {"dimension": dimension, "basis": "devengado", "rows": [
                {"id": str(r["branch_id"]), "code": r["branch__code"], "name": r["branch__name"],
                 "total": str(_d(r["total"])), "operations": r["operations"]} for r in rows
            ]}

        if dimension == "seller":
            rows = qs.values("seller_id", "seller__email").annotate(
                total=Sum("total"), operations=Count("id")
            ).order_by("-total")
            return {"dimension": dimension, "basis": "devengado", "rows": [
                {"id": str(r["seller_id"]) if r["seller_id"] else None, "name": r["seller__email"] or "Sin vendedor",
                 "total": str(_d(r["total"])), "operations": r["operations"]} for r in rows
            ]}

        if dimension == "customer":
            rows = qs.values("customer_id", "customer__code", "customer__full_name", "customer__legal_name").annotate(
                total=Sum("total"), operations=Count("id")
            ).order_by("-total")
            return {"dimension": dimension, "basis": "devengado", "rows": [
                {
                    "id": str(r["customer_id"]),
                    "code": r["customer__code"],
                    "name": r["customer__legal_name"] or r["customer__full_name"] or r["customer__code"],
                    "total": str(_d(r["total"])),
                    "operations": r["operations"],
                } for r in rows
            ]}

        if dimension == "channel":
            rows = qs.values("channel_id", "channel__code", "channel__name").annotate(
                total=Sum("total"), operations=Count("id")
            ).order_by("-total")
            return {"dimension": dimension, "basis": "devengado", "rows": [
                {"id": str(r["channel_id"]) if r["channel_id"] else None,
                 "code": r["channel__code"] or "-", "name": r["channel__name"] or "Sin canal",
                 "total": str(_d(r["total"])), "operations": r["operations"]} for r in rows
            ]}

        if dimension == "product":
            from apps.sales.models import SaleLine
            lines = SaleLine.objects.filter(
                sale__in=qs, company=company
            ).values("product_id", "product__sku", "product__name").annotate(
                quantity=Sum("quantity"), total=Sum("line_total"), operations=Count("sale_id", distinct=True)
            ).order_by("-total")[:100]
            return {"dimension": dimension, "basis": "devengado", "rows": [
                {"id": str(r["product_id"]), "sku": r["product__sku"], "name": r["product__name"],
                 "quantity": str(_d(r["quantity"])), "total": str(_d(r["total"])),
                 "operations": r["operations"]} for r in lines
            ]}

        if dimension == "category":
            from apps.sales.models import SaleLine
            lines = SaleLine.objects.filter(
                sale__in=qs, company=company
            ).values("product__category_id", "product__category__code", "product__category__name").annotate(
                quantity=Sum("quantity"), total=Sum("line_total")
            ).order_by("-total")
            return {"dimension": dimension, "basis": "devengado", "rows": [
                {"id": str(r["product__category_id"]) if r["product__category_id"] else None,
                 "code": r["product__category__code"] or "-", "name": r["product__category__name"] or "Sin categoría",
                 "quantity": str(_d(r["quantity"])), "total": str(_d(r["total"]))} for r in lines
            ]}

        if dimension == "payment_method":
            from apps.sales.models import SalePayment
            pays = SalePayment.objects.filter(
                sale__in=qs, company=company
            ).values("payment_method_id", "payment_method__code", "payment_method__name").annotate(
                total=Sum("amount"), operations=Count("id")
            ).order_by("-total")
            return {"dimension": dimension, "basis": "cobrado", "rows": [
                {"id": str(r["payment_method_id"]), "code": r["payment_method__code"],
                 "name": r["payment_method__name"], "total": str(_d(r["total"])),
                 "operations": r["operations"]} for r in pays
            ]}

        return {"dimension": dimension, "rows": [], "error": "Dimensión no soportada"}

    @classmethod
    def margin(cls, company, date_from=None, date_to=None, branch_id=None):
        """Margen comercial = ventas − costo de líneas (devengado)."""
        date_from, date_to = _parse_dates(date_from, date_to)
        from apps.sales.models import SaleLine
        qs = cls.base_qs(company, date_from, date_to, branch_id)
        lines = SaleLine.objects.filter(sale__in=qs, company=company)
        agg = lines.aggregate(
            revenue=Sum("line_total"),
            cost=Sum(F("unit_cost") * F("quantity")),
        )
        revenue = _d(agg["revenue"])
        cost = _d(agg["cost"])
        margin = revenue - cost
        margin_pct = (margin / revenue * 100).quantize(Decimal("0.01")) if revenue else Decimal("0")
        return {
            "period": {"from": str(date_from), "to": str(date_to)},
            "basis": "devengado",
            "revenue": str(revenue),
            "cost_of_sales": str(cost),
            "gross_margin": str(margin),
            "gross_margin_percent": str(margin_pct),
        }


class InventoryReportService:
    """Spec 23.2 – Reportes de inventario."""

    @classmethod
    def stock_valuation(cls, company, warehouse_id=None, branch_id=None):
        from apps.inventory.models import StockBalance
        qs = StockBalance.objects.filter(company=company)
        if warehouse_id:
            qs = qs.filter(warehouse_id=warehouse_id)
        if branch_id:
            qs = qs.filter(warehouse__branch_id=branch_id)
        rows = []
        total_qty = Decimal("0")
        total_value = Decimal("0")
        for bal in qs.select_related("product", "warehouse")[:500]:
            qty = _d(getattr(bal, "quantity_on_hand", None) or getattr(bal, "quantity", 0))
            cost = _d(getattr(bal, "avg_cost", None) or getattr(bal, "unit_cost", 0) or 0)
            if hasattr(bal, "product") and bal.product_id:
                cost = cost or _d(getattr(bal.product, "cost", 0) or 0)
            value = qty * cost
            total_qty += qty
            total_value += value
            rows.append({
                "product_id": str(bal.product_id),
                "sku": getattr(bal.product, "sku", ""),
                "name": getattr(bal.product, "name", ""),
                "warehouse": getattr(bal.warehouse, "code", ""),
                "quantity": str(qty),
                "unit_cost": str(cost),
                "value": str(value.quantize(Decimal("0.01"))),
            })
        return {
            "basis": "existencias actuales",
            "total_quantity": str(total_qty),
            "total_value": str(total_value.quantize(Decimal("0.01"))),
            "rows": rows,
        }

    @classmethod
    def low_stock(cls, company, warehouse_id=None):
        from apps.inventory.models import StockBalance
        from apps.catalog.models import Product
        qs = StockBalance.objects.filter(company=company).select_related("product", "warehouse")
        if warehouse_id:
            qs = qs.filter(warehouse_id=warehouse_id)
        rows = []
        for bal in qs:
            product = bal.product
            if not product:
                continue
            min_stock = _d(getattr(product, "min_stock", 0) or 0)
            qty = _d(getattr(bal, "quantity_on_hand", 0) or 0)
            if min_stock > 0 and qty <= min_stock:
                rows.append({
                    "product_id": str(product.id),
                    "sku": product.sku,
                    "name": product.name,
                    "warehouse": bal.warehouse.code if bal.warehouse_id else "",
                    "quantity": str(qty),
                    "min_stock": str(min_stock),
                    "suggested_reorder": str(max(min_stock * 2 - qty, Decimal("0"))),
                })
        # also zero stock inventoriable products without balance
        return {"basis": "existencias actuales", "rows": rows}

    @classmethod
    def movements(cls, company, date_from=None, date_to=None, warehouse_id=None):
        date_from, date_to = _parse_dates(date_from, date_to)
        from apps.inventory.models import StockMovement
        qs = StockMovement.objects.filter(
            company=company,
            movement_date__gte=date_from,
            movement_date__lte=date_to,
        )
        # movement_date might be datetime
        if hasattr(StockMovement, "created_at"):
            pass
        try:
            qs = StockMovement.objects.filter(company=company)
            # filter by date flexibly
            qs = qs.filter(
                Q(movement_date__gte=date_from, movement_date__lte=date_to)
                | Q(created_at__date__gte=date_from, created_at__date__lte=date_to)
            )
        except Exception:
            qs = StockMovement.objects.filter(
                company=company,
                created_at__date__gte=date_from,
                created_at__date__lte=date_to,
            )
        if warehouse_id:
            qs = qs.filter(warehouse_id=warehouse_id)
        rows = []
        for m in qs.select_related("product", "warehouse").order_by("-created_at")[:200]:
            rows.append({
                "id": str(m.id),
                "product": getattr(m.product, "sku", ""),
                "warehouse": getattr(m.warehouse, "code", "") if m.warehouse_id else "",
                "quantity": str(_d(m.quantity)),
                "unit_cost": str(_d(getattr(m, "unit_cost", 0) or 0)),
                "date": str(getattr(m, "movement_date", None) or m.created_at.date()),
            })
        return {"period": {"from": str(date_from), "to": str(date_to)}, "rows": rows}


class FinancialReportService:
    """Spec 23.3 – Reportes financieros."""

    @classmethod
    def overview(cls, company, date_from=None, date_to=None, branch_id=None):
        date_from, date_to = _parse_dates(date_from, date_to)
        sales = SalesReportService.summary(company, date_from, date_to, branch_id)
        margin = SalesReportService.margin(company, date_from, date_to, branch_id)

        from apps.expenses.models import Expense
        exp_qs = Expense.objects.filter(
            company=company, is_active=True, status="confirmed",
            expense_date__gte=date_from, expense_date__lte=date_to,
        )
        if branch_id:
            exp_qs = exp_qs.filter(branch_id=branch_id)
        expenses = _d(exp_qs.aggregate(t=Sum("amount"))["t"])

        from apps.receivables.models import AccountReceivable
        from apps.payables.models import AccountPayable
        ar = AccountReceivable.objects.filter(company=company, is_active=True).exclude(status="paid")
        ap = AccountPayable.objects.filter(company=company, is_active=True).exclude(status__in=["paid", "cancelled"])
        if branch_id:
            ar = ar.filter(branch_id=branch_id)
            ap = ap.filter(branch_id=branch_id)
        ar_balance = _d(ar.aggregate(t=Sum("balance"))["t"])
        ap_balance = _d(ap.aggregate(t=Sum("balance"))["t"])

        from apps.treasury.models import FinancialAccount
        accounts = FinancialAccount.objects.filter(company=company, is_active=True)
        bank_balances = [
            {"code": a.code, "name": a.name, "currency": a.currency, "balance": str(_d(a.balance))}
            for a in accounts
        ]
        total_cash = sum((_d(a.balance) for a in accounts), Decimal("0"))

        revenue = _d(margin["revenue"])
        cogs = _d(margin["cost_of_sales"])
        gross = revenue - cogs
        operating = gross - expenses

        return {
            "period": {"from": str(date_from), "to": str(date_to)},
            "income": {
                "sales_accrued": sales["total_sales"],
                "sales_collected": sales["total_collected"],
                "basis_note": "devengado = ventas confirmadas; cobrado = amount_paid",
            },
            "costs": {
                "cost_of_sales": str(cogs),
                "expenses": str(expenses),
                "expenses_basis": "pagado/confirmado",
            },
            "profit": {
                "gross_margin": str(gross),
                "operating_profit_estimated": str(operating),
                "basis": "estimado (devengado − gastos confirmados)",
            },
            "working_capital": {
                "accounts_receivable": str(ar_balance),
                "accounts_payable": str(ap_balance),
                "cash_and_banks": str(total_cash),
                "ar_basis": "saldo pendiente",
                "ap_basis": "saldo pendiente",
            },
            "bank_balances": bank_balances,
        }

    @classmethod
    def cash_flow(cls, company, date_from=None, date_to=None):
        date_from, date_to = _parse_dates(date_from, date_to)
        from apps.treasury.models import FinancialMovement
        qs = FinancialMovement.objects.filter(
            company=company,
            movement_date__gte=date_from,
            movement_date__lte=date_to,
        )
        by_type = qs.values("movement_type").annotate(total=Sum("amount"), count=Count("id"))
        return {
            "period": {"from": str(date_from), "to": str(date_to)},
            "basis": "movimientos registrados",
            "by_type": [
                {"type": r["movement_type"], "total": str(_d(r["total"])), "count": r["count"]}
                for r in by_type
            ],
        }


class CustomerReportService:
    """Spec 23.4 – Reportes de clientes."""

    @classmethod
    def overview(cls, company, date_from=None, date_to=None, inactive_days=90):
        date_from, date_to = _parse_dates(date_from, date_to)
        from apps.customers.models import Customer
        from apps.sales.models import Sale
        from apps.receivables.models import AccountReceivable

        customers = Customer.objects.filter(company=company, is_active=True)
        total_customers = customers.count()

        sales_in_period = Sale.objects.filter(
            company=company, is_active=True, status__in=["confirmed", "partial_return"],
            confirmed_at__date__gte=date_from, confirmed_at__date__lte=date_to,
        )
        active_ids = set(sales_in_period.values_list("customer_id", flat=True))
        new_customers = customers.filter(registered_at__date__gte=date_from, registered_at__date__lte=date_to).count()

        cutoff = timezone.localdate() - timedelta(days=inactive_days)
        recent_buyers = set(
            Sale.objects.filter(
                company=company, is_active=True, status__in=["confirmed", "partial_return"],
                confirmed_at__date__gte=cutoff,
            ).values_list("customer_id", flat=True)
        )
        inactive_count = customers.exclude(id__in=recent_buyers).count()

        debtors = AccountReceivable.objects.filter(
            company=company, is_active=True
        ).exclude(status="paid").values("customer_id").distinct().count()

        top = (
            sales_in_period.values("customer_id", "customer__code", "customer__full_name", "customer__legal_name")
            .annotate(sales_total=Sum("total"), operations=Count("id"))
            .order_by("-sales_total")[:20]
        )

        top_rows = []
        for r in top:
            ops = r["operations"] or 0
            total = _d(r["sales_total"])
            avg = (total / ops).quantize(Decimal("0.01")) if ops else Decimal("0")
            top_rows.append({
                "id": str(r["customer_id"]),
                "code": r["customer__code"],
                "name": r["customer__legal_name"] or r["customer__full_name"],
                "total": str(total),
                "operations": ops,
                "avg_ticket": str(avg),
            })

        return {
            "period": {"from": str(date_from), "to": str(date_to)},
            "total_customers": total_customers,
            "active_in_period": len(active_ids),
            "new_in_period": new_customers,
            "inactive": inactive_count,
            "inactive_days": inactive_days,
            "with_debt": debtors,
            "top_customers": top_rows,
        }


class DashboardService:
    """Dashboard ejecutivo – KPIs consolidados (CA-13)."""

    @classmethod
    def snapshot(cls, company, branch_id=None):
        today = timezone.localdate()
        month_start = today.replace(day=1)
        sales_today = SalesReportService.summary(company, today, today, branch_id)
        sales_month = SalesReportService.summary(company, month_start, today, branch_id)
        margin_month = SalesReportService.margin(company, month_start, today, branch_id)
        financial = FinancialReportService.overview(company, month_start, today, branch_id)
        stock = InventoryReportService.low_stock(company)
        customers = CustomerReportService.overview(company, month_start, today)

        return {
            "as_of": str(today),
            "company_id": str(company.id),
            "branch_id": str(branch_id) if branch_id else None,
            "kpis": {
                "sales_today": sales_today["total_sales"],
                "sales_month": sales_month["total_sales"],
                "operations_today": sales_today["operations"],
                "operations_month": sales_month["operations"],
                "avg_ticket_month": sales_month["avg_ticket"],
                "gross_margin_month": margin_month["gross_margin"],
                "gross_margin_percent": margin_month["gross_margin_percent"],
                "accounts_receivable": financial["working_capital"]["accounts_receivable"],
                "accounts_payable": financial["working_capital"]["accounts_payable"],
                "cash_and_banks": financial["working_capital"]["cash_and_banks"],
                "low_stock_items": len(stock["rows"]),
                "customers_active_month": customers["active_in_period"],
                "customers_with_debt": customers["with_debt"],
            },
            "basis": {
                "sales": "devengado (ventas confirmadas)",
                "margin": "devengado (líneas de venta)",
                "ar_ap": "saldos pendientes",
                "cash": "saldos de cuentas financieras",
            },
        }



class FxReportService:
    """Reportes multimoneda y diferencial cambiario – Spec §19 / §23."""

    @classmethod
    def sales_by_currency(cls, company, date_from=None, date_to=None, branch_id=None):
        from apps.currencies.services import CurrencyService
        return CurrencyService.sales_by_currency_report(
            company, date_from=date_from, date_to=date_to, branch_id=branch_id
        )

    @classmethod
    def open_fx_differential(cls, company, as_of=None):
        from apps.currencies.services import CurrencyService
        return CurrencyService.open_balances_fx_report(company, as_of=as_of)

    @classmethod
    def rate_history(cls, company, base="USD", quote="VES", limit=90):
        from apps.currencies.services import CurrencyService
        return {
            "base": base,
            "quote": quote,
            "rates": CurrencyService.rate_history(company, base, quote, limit),
        }
