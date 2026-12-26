"""
API de reportes y dashboard – Spec §23 / CA-13.
Filtrado por empresa (X-Company-ID) y opcionalmente sucursal.
"""
from datetime import datetime
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError, PermissionDenied
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember
from apps.core.tenant_resolve import resolve_tenant_context


from .services import CustomerReportService, DashboardService, FinancialReportService, FxReportService, InventoryReportService, SalesReportService

def _require_company(request):
    resolve_tenant_context(request)
    company = getattr(request, "company", None)
    if not company:
        raise ValidationError({"company": "Se requiere cabecera X-Company-ID."})
    return company


def _dates(request):
    df = request.query_params.get("date_from")
    dt = request.query_params.get("date_to")
    date_from = datetime.strptime(df, "%Y-%m-%d").date() if df else None
    date_to = datetime.strptime(dt, "%Y-%m-%d").date() if dt else None
    return date_from, date_to


def _branch(request):
    bid = request.query_params.get("branch_id")
    if bid:
        return bid
    branch = getattr(request, "branch", None)
    return str(branch.id) if branch else None


class DashboardView(APIView):
    """
    Dashboard gerencial.
    Query params: branch_id, date_from, date_to, currency
    Empresa vía X-Company-ID.
    """
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        df, dt = _dates(request)
        currency = request.query_params.get("currency") or None
        data = DashboardService.snapshot(
            company,
            branch_id=_branch(request),
            date_from=df,
            date_to=dt,
            currency=currency,
        )
        return Response(data)


class SalesSummaryView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        df, dt = _dates(request)
        return Response(SalesReportService.summary(company, df, dt, _branch(request)))


class SalesByPeriodView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        df, dt = _dates(request)
        gran = request.query_params.get("granularity", "day")
        return Response(SalesReportService.by_period(company, gran, df, dt, _branch(request)))


class SalesByDimensionView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        df, dt = _dates(request)
        dim = request.query_params.get("dimension", "branch")
        return Response(SalesReportService.by_dimension(company, dim, df, dt, _branch(request)))


class SalesMarginView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        df, dt = _dates(request)
        return Response(SalesReportService.margin(company, df, dt, _branch(request)))


class InventoryValuationView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        return Response(InventoryReportService.stock_valuation(
            company,
            warehouse_id=request.query_params.get("warehouse_id"),
            branch_id=_branch(request),
        ))


class InventoryLowStockView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        return Response(InventoryReportService.low_stock(
            company, warehouse_id=request.query_params.get("warehouse_id")
        ))


class InventoryMovementsView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        df, dt = _dates(request)
        return Response(InventoryReportService.movements(
            company, df, dt, warehouse_id=request.query_params.get("warehouse_id")
        ))


class FinancialOverviewView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        df, dt = _dates(request)
        return Response(FinancialReportService.overview(company, df, dt, _branch(request)))




class GrossProfitDetailView(APIView):
    """Utilidad bruta línea a línea con costo histórico."""
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        df, dt = _dates(request)
        limit = int(request.query_params.get("limit", 200))
        return Response(
            SalesReportService.gross_profit_detail(
                company, df, dt, _branch(request), limit=limit
            )
        )


class ReceivablesAgingView(APIView):
    """Antigüedad de cartera CxC."""
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        as_of = request.query_params.get("as_of")
        return Response(
            FinancialReportService.receivables_aging(
                company, as_of=as_of, branch_id=_branch(request)
            )
        )


class PayablesAgingView(APIView):
    """Antigüedad de cuentas por pagar."""
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        as_of = request.query_params.get("as_of")
        return Response(
            FinancialReportService.payables_aging(
                company, as_of=as_of, branch_id=_branch(request)
            )
        )


class CashFlowView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        df, dt = _dates(request)
        return Response(FinancialReportService.cash_flow(company, df, dt, _branch(request)))


class CustomersReportView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        df, dt = _dates(request)
        inactive = int(request.query_params.get("inactive_days", 90))
        return Response(CustomerReportService.overview(company, df, dt, inactive_days=inactive))


class BranchComparisonView(APIView):
    """Spec 23.5 – comparación entre sucursales."""
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        df, dt = _dates(request)
        sales = SalesReportService.by_dimension(company, "branch", df, dt)
        margin = SalesReportService.margin(company, df, dt)
        return Response({
            "sales_by_branch": sales,
            "company_margin": margin,
            "note": "Comparación consolidada; cada gerente ve según permisos de membresía.",
        })


class ExportSalesCSVView(APIView):
    """Exportación CSV de ventas del periodo (spec §26.3)."""
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        import csv
        from io import StringIO
        from django.http import HttpResponse
        company = _require_company(request)
        df, dt = _dates(request)
        data = SalesReportService.by_period(company, "day", df, dt, _branch(request))
        buf = StringIO()
        w = csv.writer(buf)
        w.writerow(["period", "total", "operations", "avg_ticket"])
        for row in data.get("rows", []):
            w.writerow([row["period"], row["total"], row["operations"], row["avg_ticket"]])
        resp = HttpResponse(buf.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="sales_report.csv"'
        return resp


class ExportInventoryXLSXView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        from io import BytesIO
        from django.http import HttpResponse
        try:
            from openpyxl import Workbook
        except ImportError:
            raise ValidationError({"detail": "openpyxl no disponible"})
        company = _require_company(request)
        data = InventoryReportService.stock_valuation(company, branch_id=_branch(request))
        wb = Workbook()
        ws = wb.active
        ws.title = "Inventario"
        ws.append(["sku", "name", "warehouse", "quantity", "unit_cost", "value"])
        for r in data.get("rows", []):
            ws.append([r["sku"], r["name"], r["warehouse"], r["quantity"], r["unit_cost"], r["value"]])
        bio = BytesIO()
        wb.save(bio)
        resp = HttpResponse(
            bio.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = 'attachment; filename="inventory.xlsx"'
        return resp



class FxSalesByCurrencyView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        date_from, date_to = _dates(request)
        branch_id = _branch(request)
        data = FxReportService.sales_by_currency(
            company, date_from=date_from, date_to=date_to, branch_id=branch_id
        )
        return Response(data)


class FxDifferentialView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        as_of = request.query_params.get("as_of")
        if as_of:
            from datetime import date as date_cls
            as_of = date_cls.fromisoformat(as_of)
        else:
            as_of = None
        data = FxReportService.open_fx_differential(company, as_of=as_of)
        return Response(data)


class FxRateHistoryView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = _require_company(request)
        base = request.query_params.get("base", "USD")
        quote = request.query_params.get("quote", "VES")
        limit = int(request.query_params.get("limit", 90))
        data = FxReportService.rate_history(company, base=base, quote=quote, limit=limit)
        return Response(data)
