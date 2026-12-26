from django.urls import path
from .views import (
    FxSalesByCurrencyView, FxDifferentialView, FxRateHistoryView,
    ExportSalesCSVView, ExportInventoryXLSXView,
    DashboardView, SalesSummaryView, SalesByPeriodView, SalesByDimensionView, SalesMarginView,
    InventoryValuationView, InventoryLowStockView, InventoryMovementsView,
    FinancialOverviewView, CashFlowView, CustomersReportView, BranchComparisonView,
    GrossProfitDetailView, ReceivablesAgingView, PayablesAgingView,
)

urlpatterns = [
    path("dashboard/", DashboardView.as_view(), name="reports-dashboard"),
    path("sales/summary/", SalesSummaryView.as_view(), name="reports-sales-summary"),
    path("sales/by-period/", SalesByPeriodView.as_view(), name="reports-sales-period"),
    path("sales/by-dimension/", SalesByDimensionView.as_view(), name="reports-sales-dimension"),
    path("sales/margin/", SalesMarginView.as_view(), name="reports-sales-margin"),
    path("inventory/valuation/", InventoryValuationView.as_view(), name="reports-inventory-valuation"),
    path("inventory/low-stock/", InventoryLowStockView.as_view(), name="reports-inventory-low-stock"),
    path("inventory/movements/", InventoryMovementsView.as_view(), name="reports-inventory-movements"),
    path("financial/overview/", FinancialOverviewView.as_view(), name="reports-financial-overview"),
    path("financial/cash-flow/", CashFlowView.as_view(), name="reports-cash-flow"),
    path("financial/gross-profit/", GrossProfitDetailView.as_view(), name="reports-gross-profit"),
    path("financial/receivables-aging/", ReceivablesAgingView.as_view(), name="reports-ar-aging"),
    path("financial/payables-aging/", PayablesAgingView.as_view(), name="reports-ap-aging"),
    path("customers/", CustomersReportView.as_view(), name="reports-customers"),
    path("branches/comparison/", BranchComparisonView.as_view(), name="reports-branch-comparison"),
    path("export/sales.csv", ExportSalesCSVView.as_view(), name="export-sales-csv"),
    path("export/inventory.xlsx", ExportInventoryXLSXView.as_view(), name="export-inventory-xlsx"),
]

# Multimoneda / diferencial cambiario
urlpatterns += [
    path("fx/sales-by-currency/", FxSalesByCurrencyView.as_view(), name="reports-fx-sales-by-currency"),
    path("fx/differential/", FxDifferentialView.as_view(), name="reports-fx-differential"),
    path("fx/rate-history/", FxRateHistoryView.as_view(), name="reports-fx-rate-history"),
]
