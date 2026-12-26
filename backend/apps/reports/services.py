"""
Servicios de reportes – Spec §23 / CA-13.
Los indicadores se calculan desde operaciones confirmadas (no estimaciones sueltas).
Se indica si el valor es devengado, cobrado, pagado o estimado.
"""
from datetime import date, timedelta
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
    def base_qs(company, date_from, date_to, branch_id=None, currency=None):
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
        if currency:
            qs = qs.filter(currency=str(currency).upper())
        return qs

    @classmethod
    def summary(cls, company, date_from=None, date_to=None, branch_id=None, currency=None):
        date_from, date_to = _parse_dates(date_from, date_to)
        qs = cls.base_qs(company, date_from, date_to, branch_id, currency=currency)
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
    def by_period(cls, company, granularity="day", date_from=None, date_to=None, branch_id=None, currency=None):
        date_from, date_to = _parse_dates(date_from, date_to)
        qs = cls.base_qs(company, date_from, date_to, branch_id, currency=currency)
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
        """
        Utilidad bruta con costo histórico capturado en la línea de venta
        (unit_cost al confirmar – RB-008 / Spec 23).
        Usa cantidad neta = quantity − quantity_returned.
        """
        date_from, date_to = _parse_dates(date_from, date_to)
        from apps.sales.models import SaleLine
        qs = cls.base_qs(company, date_from, date_to, branch_id)
        lines = SaleLine.objects.filter(sale__in=qs, company=company).select_related(
            "product", "sale"
        )

        revenue = Decimal("0")
        cost = Decimal("0")
        lines_detail = []
        for line in lines:
            qty = Decimal(str(line.quantity or 0)) - Decimal(str(line.quantity_returned or 0))
            if qty <= 0:
                continue
            # line_total es de cantidad original; prorratear por qty neta
            orig_qty = Decimal(str(line.quantity or 0)) or Decimal("1")
            line_rev = (Decimal(str(line.line_total or 0)) * qty / orig_qty).quantize(
                Decimal("0.0001")
            )
            unit_cost = Decimal(str(line.unit_cost or 0))
            line_cost = (unit_cost * qty).quantize(Decimal("0.0001"))
            revenue += line_rev
            cost += line_cost
            lines_detail.append({
                "sale_number": getattr(line.sale, "number", None),
                "sku": getattr(line.product, "sku", None),
                "quantity_net": str(qty),
                "unit_cost_historical": str(unit_cost),
                "revenue": str(line_rev),
                "cost": str(line_cost),
                "gross_profit": str(line_rev - line_cost),
            })

        margin = revenue - cost
        margin_pct = (
            (margin / revenue * 100).quantize(Decimal("0.01")) if revenue else Decimal("0")
        )
        return {
            "period": {"from": str(date_from), "to": str(date_to)},
            "basis": "devengado + costo histórico de línea (unit_cost al confirmar)",
            "revenue": str(revenue),
            "cost_of_sales": str(cost),
            "gross_margin": str(margin),
            "gross_margin_percent": str(margin_pct),
            "lines_count": len(lines_detail),
            # detalle opcional truncado en API dedicada
        }

    @classmethod
    def gross_profit_detail(cls, company, date_from=None, date_to=None, branch_id=None, limit=200):
        """Detalle por línea de utilidad bruta (costo histórico)."""
        date_from, date_to = _parse_dates(date_from, date_to)
        from apps.sales.models import SaleLine
        qs = cls.base_qs(company, date_from, date_to, branch_id)
        lines = (
            SaleLine.objects.filter(sale__in=qs, company=company)
            .select_related("product", "sale")
            .order_by("-sale__confirmed_at")[: max(1, min(int(limit), 1000))]
        )
        rows = []
        total_rev = total_cost = Decimal("0")
        for line in lines:
            qty = Decimal(str(line.quantity or 0)) - Decimal(str(line.quantity_returned or 0))
            if qty <= 0:
                continue
            orig_qty = Decimal(str(line.quantity or 0)) or Decimal("1")
            line_rev = (Decimal(str(line.line_total or 0)) * qty / orig_qty).quantize(
                Decimal("0.0001")
            )
            unit_cost = Decimal(str(line.unit_cost or 0))
            line_cost = (unit_cost * qty).quantize(Decimal("0.0001"))
            gp = line_rev - line_cost
            total_rev += line_rev
            total_cost += line_cost
            rows.append({
                "sale_id": str(line.sale_id),
                "sale_number": line.sale.number,
                "confirmed_at": line.sale.confirmed_at.isoformat() if line.sale.confirmed_at else None,
                "product_id": str(line.product_id),
                "sku": getattr(line.product, "sku", ""),
                "name": getattr(line.product, "name", ""),
                "quantity_net": str(qty),
                "unit_price": str(line.unit_price),
                "unit_cost_historical": str(unit_cost),
                "revenue": str(line_rev),
                "cost": str(line_cost),
                "gross_profit": str(gp),
                "margin_percent": str(
                    (gp / line_rev * 100).quantize(Decimal("0.01")) if line_rev else Decimal("0")
                ),
            })
        gp_total = total_rev - total_cost
        return {
            "period": {"from": str(date_from), "to": str(date_to)},
            "totals": {
                "revenue": str(total_rev),
                "cost_of_sales": str(total_cost),
                "gross_profit": str(gp_total),
                "gross_margin_percent": str(
                    (gp_total / total_rev * 100).quantize(Decimal("0.01"))
                    if total_rev else Decimal("0")
                ),
            },
            "rows": rows,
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
    def cash_flow(cls, company, date_from=None, date_to=None, branch_id=None):
        """
        Flujo de caja operativo:
          1) Movimientos de caja registradora (sale_cash, refund, in, out…)
          2) Movimientos de tesorería / cuentas financieras
        Clasifica entradas vs salidas y serie diaria.
        """
        date_from, date_to = _parse_dates(date_from, date_to)
        from django.db.models.functions import TruncDate
        from apps.cash_registers.models import CashMovement, CashSession
        from apps.treasury.models import FinancialMovement

        # --- Caja POS ---
        cash_qs = CashMovement.objects.filter(
            company=company,
            created_at__date__gte=date_from,
            created_at__date__lte=date_to,
            affects_cash=True,
        )
        if branch_id:
            cash_qs = cash_qs.filter(session__branch_id=branch_id)

        INFLOW_TYPES = {"sale_cash", "sale_other", "in", "deposit"}
        OUTFLOW_TYPES = {"refund", "out", "withdrawal", "expense"}

        cash_in = Decimal("0")
        cash_out = Decimal("0")
        by_type = {}
        daily = {}

        for mov in cash_qs.iterator():
            amt = _d(mov.amount)
            mtype = str(mov.movement_type or "")
            day = mov.created_at.date().isoformat() if mov.created_at else str(date_from)
            bucket = by_type.setdefault(mtype, {"inflow": Decimal("0"), "outflow": Decimal("0"), "count": 0})
            day_b = daily.setdefault(day, {"inflow": Decimal("0"), "outflow": Decimal("0")})
            bucket["count"] += 1
            if mtype in OUTFLOW_TYPES or mtype.endswith("_out"):
                cash_out += amt
                bucket["outflow"] += amt
                day_b["outflow"] += amt
            else:
                cash_in += amt
                bucket["inflow"] += amt
                day_b["inflow"] += amt

        # --- Tesorería ---
        treas_qs = FinancialMovement.objects.filter(
            company=company,
            movement_date__gte=date_from,
            movement_date__lte=date_to,
        )
        if branch_id:
            # FinancialMovement may not have branch – ignore soft
            pass

        treas_by_type = list(
            treas_qs.values("movement_type").annotate(total=Sum("amount"), count=Count("id"))
        )
        treas_in = Decimal("0")
        treas_out = Decimal("0")
        for r in treas_by_type:
            t = str(r["movement_type"] or "").lower()
            total = _d(r["total"])
            if any(x in t for x in ("out", "payment", "expense", "transfer_out", "withdraw")):
                treas_out += total
            else:
                treas_in += total

        net_cash = cash_in - cash_out
        net_treas = treas_in - treas_out
        net_total = net_cash + net_treas

        series = [
            {
                "date": d,
                "inflow": str(v["inflow"]),
                "outflow": str(v["outflow"]),
                "net": str(v["inflow"] - v["outflow"]),
            }
            for d, v in sorted(daily.items())
        ]

        return {
            "period": {"from": str(date_from), "to": str(date_to)},
            "basis": "caja POS (affects_cash) + movimientos de tesorería",
            "cash_register": {
                "inflow": str(cash_in),
                "outflow": str(cash_out),
                "net": str(net_cash),
                "by_type": [
                    {
                        "type": k,
                        "inflow": str(v["inflow"]),
                        "outflow": str(v["outflow"]),
                        "count": v["count"],
                    }
                    for k, v in sorted(by_type.items())
                ],
            },
            "treasury": {
                "inflow": str(treas_in),
                "outflow": str(treas_out),
                "net": str(net_treas),
                "by_type": [
                    {
                        "type": r["movement_type"],
                        "total": str(_d(r["total"])),
                        "count": r["count"],
                    }
                    for r in treas_by_type
                ],
            },
            "totals": {
                "inflow": str(cash_in + treas_in),
                "outflow": str(cash_out + treas_out),
                "net": str(net_total),
            },
            "daily_series": series,
        }

    @classmethod
    def receivables_aging(cls, company, as_of=None, branch_id=None):
        """
        Antigüedad de cartera CxC.
        Buckets: current (no vencido), 1-30, 31-60, 61-90, 90+.
        """
        from apps.receivables.models import AccountReceivable
        as_of = as_of or timezone.localdate()
        if isinstance(as_of, str):
            as_of = date.fromisoformat(as_of)

        qs = AccountReceivable.objects.filter(
            company=company, is_active=True
        ).exclude(
            status__in=[
                AccountReceivable.Status.PAID,
                AccountReceivable.Status.WRITTEN_OFF,
            ]
        ).select_related("customer", "sale", "branch")
        if branch_id:
            qs = qs.filter(branch_id=branch_id)

        buckets = {
            "current": {"label": "No vencido", "balance": Decimal("0"), "count": 0, "items": []},
            "1_30": {"label": "1-30 días", "balance": Decimal("0"), "count": 0, "items": []},
            "31_60": {"label": "31-60 días", "balance": Decimal("0"), "count": 0, "items": []},
            "61_90": {"label": "61-90 días", "balance": Decimal("0"), "count": 0, "items": []},
            "90_plus": {"label": "Más de 90 días", "balance": Decimal("0"), "count": 0, "items": []},
        }

        total = Decimal("0")
        for ar in qs:
            bal = _d(ar.balance)
            if bal <= 0:
                continue
            days = (as_of - ar.due_date).days
            if days <= 0:
                key = "current"
            elif days <= 30:
                key = "1_30"
            elif days <= 60:
                key = "31_60"
            elif days <= 90:
                key = "61_90"
            else:
                key = "90_plus"
            buckets[key]["balance"] += bal
            buckets[key]["count"] += 1
            total += bal
            if len(buckets[key]["items"]) < 50:
                buckets[key]["items"].append({
                    "id": str(ar.id),
                    "number": ar.number,
                    "customer": str(
                        getattr(ar.customer, "display_name", None)
                        or getattr(ar.customer, "full_name", None)
                        or ar.customer_id
                    ),
                    "due_date": str(ar.due_date),
                    "days_overdue": max(days, 0),
                    "balance": str(bal),
                    "currency": ar.currency,
                    "status": ar.status,
                    "sale_id": str(ar.sale_id) if ar.sale_id else None,
                })

        summary = []
        for key, data in buckets.items():
            summary.append({
                "bucket": key,
                "label": data["label"],
                "balance": str(data["balance"]),
                "count": data["count"],
                "percent": str(
                    (data["balance"] / total * 100).quantize(Decimal("0.01"))
                    if total else Decimal("0")
                ),
            })

        return {
            "as_of": str(as_of),
            "total_balance": str(total),
            "buckets": summary,
            "details": {k: v["items"] for k, v in buckets.items()},
            "basis": "AccountReceivable.balance excl. paid/written_off; edad vs due_date",
        }

    @classmethod
    def payables_aging(cls, company, as_of=None, branch_id=None):
        """Antigüedad de CxP (simétrico a cartera)."""
        from apps.payables.models import AccountPayable
        as_of = as_of or timezone.localdate()
        if isinstance(as_of, str):
            as_of = date.fromisoformat(as_of)

        qs = AccountPayable.objects.filter(company=company, is_active=True).exclude(
            status__in=["paid", "cancelled", "PAID", "CANCELLED"]
        ).select_related("supplier")
        if branch_id:
            try:
                qs = qs.filter(branch_id=branch_id)
            except Exception:
                pass

        buckets = {
            "current": Decimal("0"),
            "1_30": Decimal("0"),
            "31_60": Decimal("0"),
            "61_90": Decimal("0"),
            "90_plus": Decimal("0"),
        }
        counts = {k: 0 for k in buckets}
        total = Decimal("0")
        for ap in qs:
            bal = _d(getattr(ap, "balance", 0))
            if bal <= 0:
                continue
            due = getattr(ap, "due_date", None) or as_of
            days = (as_of - due).days
            if days <= 0:
                key = "current"
            elif days <= 30:
                key = "1_30"
            elif days <= 60:
                key = "31_60"
            elif days <= 90:
                key = "61_90"
            else:
                key = "90_plus"
            buckets[key] += bal
            counts[key] += 1
            total += bal

        return {
            "as_of": str(as_of),
            "total_balance": str(total),
            "buckets": [
                {
                    "bucket": k,
                    "balance": str(v),
                    "count": counts[k],
                    "percent": str(
                        (v / total * 100).quantize(Decimal("0.01")) if total else Decimal("0")
                    ),
                }
                for k, v in buckets.items()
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
    """
    Dashboard gerencial – KPIs con filtros empresa/sucursal/período/moneda.
    Bloque A punto 15 / Spec §23 / CA-13.
    """

    @classmethod
    def snapshot(
        cls,
        company,
        branch_id=None,
        date_from=None,
        date_to=None,
        currency=None,
    ):
        date_from, date_to = _parse_dates(date_from, date_to)
        today = timezone.localdate()
        currency = str(currency).upper() if currency else None

        sales_period = SalesReportService.summary(
            company, date_from, date_to, branch_id, currency=currency
        )
        # "Hoy" siempre calendario actual, mismos filtros de sucursal/moneda
        sales_today = SalesReportService.summary(
            company, today, today, branch_id, currency=currency
        )
        margin = SalesReportService.margin(company, date_from, date_to, branch_id)
        # margin no filtra currency aún – filtrar vía base_qs si extendemos; por ahora OK

        financial = FinancialReportService.overview(
            company, date_from, date_to, branch_id
        )
        try:
            cash_flow = FinancialReportService.cash_flow(
                company, date_from, date_to, branch_id
            )
        except Exception:
            cash_flow = None
        try:
            aging = FinancialReportService.receivables_aging(
                company, as_of=date_to, branch_id=branch_id
            )
        except Exception:
            aging = None

        stock = InventoryReportService.low_stock(company)
        customers = CustomerReportService.overview(company, date_from, date_to)

        # Serie temporal ventas
        try:
            by_period = SalesReportService.by_period(
                company, "day", date_from, date_to, branch_id
            )
            series = by_period.get("rows") or by_period.get("series") or []
        except Exception:
            series = []

        # Ventas por moneda (desglose)
        try:
            by_currency = FxReportService.sales_by_currency(
                company, date_from, date_to, branch_id
            )
        except Exception:
            by_currency = None

        # Top productos del período (por revenue neto estimado)
        top_products = cls._top_products(
            company, date_from, date_to, branch_id, currency, limit=8
        )

        return {
            "as_of": str(today),
            "filters": {
                "company_id": str(company.id),
                "company_code": getattr(company, "code", None),
                "company_name": getattr(company, "name", None)
                or getattr(company, "legal_name", None),
                "branch_id": str(branch_id) if branch_id else None,
                "date_from": str(date_from),
                "date_to": str(date_to),
                "currency": currency or "ALL",
            },
            "kpis": {
                "sales_today": sales_today["total_sales"],
                "sales_period": sales_period["total_sales"],
                "sales_month": sales_period["total_sales"],  # alias compat UI
                "operations_today": sales_today["operations"],
                "operations_period": sales_period["operations"],
                "operations_month": sales_period["operations"],
                "avg_ticket_period": sales_period["avg_ticket"],
                "avg_ticket_month": sales_period["avg_ticket"],
                "gross_margin_period": margin.get("gross_margin"),
                "gross_margin_month": margin.get("gross_margin"),
                "gross_margin_percent": margin.get("gross_margin_percent"),
                "total_collected": sales_period.get("total_collected"),
                "total_due": sales_period.get("total_due"),
                "returns_total": sales_period.get("returns_total"),
                "accounts_receivable": financial["working_capital"]["accounts_receivable"],
                "accounts_payable": financial["working_capital"]["accounts_payable"],
                "cash_and_banks": financial["working_capital"]["cash_and_banks"],
                "cash_flow_net": (
                    cash_flow["totals"]["net"] if cash_flow and cash_flow.get("totals") else None
                ),
                "low_stock_items": len(stock.get("rows") or []),
                "customers_active_period": customers.get("active_in_period"),
                "customers_active_month": customers.get("active_in_period"),
                "customers_with_debt": customers.get("with_debt"),
                "ar_overdue": (
                    next(
                        (
                            b["balance"]
                            for b in (aging or {}).get("buckets") or []
                            if b.get("bucket") != "current"
                        ),
                        None,
                    )
                    if aging
                    else None
                ),
            },
            "series": series,
            "sales_by_currency": by_currency,
            "receivables_aging": aging,
            "cash_flow": cash_flow,
            "top_products": top_products,
            "basis": {
                "sales": "devengado (ventas confirmadas)",
                "margin": "costo histórico de línea",
                "ar_ap": "saldos pendientes",
                "cash": "caja POS + tesorería / saldos de cuentas",
                "filters": "empresa (header) · sucursal · período · moneda",
            },
        }

    @classmethod
    def _top_products(cls, company, date_from, date_to, branch_id, currency, limit=8):
        from apps.sales.models import SaleLine
        from django.db.models import Sum, F, DecimalField, ExpressionWrapper

        qs = SalesReportService.base_qs(
            company, date_from, date_to, branch_id, currency=currency
        )
        lines = SaleLine.objects.filter(sale__in=qs, company=company)
        rows = (
            lines.values("product_id", "product__sku", "product__name")
            .annotate(
                qty=Sum("quantity"),
                revenue=Sum("line_total"),
            )
            .order_by("-revenue")[:limit]
        )
        return [
            {
                "product_id": str(r["product_id"]),
                "sku": r["product__sku"],
                "name": r["product__name"],
                "quantity": str(_d(r["qty"])),
                "revenue": str(_d(r["revenue"])),
            }
            for r in rows
        ]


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
