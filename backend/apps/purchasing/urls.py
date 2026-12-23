from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.purchasing.views import (
    PurchaseOrderViewSet, GoodsReceiptViewSet,
    SupplierInvoiceViewSet, PurchaseCostAllocationViewSet,
)

router = DefaultRouter()
router.register("orders", PurchaseOrderViewSet, basename="purchase-order")
router.register("receipts", GoodsReceiptViewSet, basename="goods-receipt")
router.register("invoices", SupplierInvoiceViewSet, basename="supplier-invoice")
router.register("extra-costs", PurchaseCostAllocationViewSet, basename="purchase-cost")

urlpatterns = [path("", include(router.urls))]
