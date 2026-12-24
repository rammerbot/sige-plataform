from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.inventory.views import (
    StockBalanceViewSet, StockDocumentViewSet, StockMovementViewSet,
    StockTransferViewSet, StockAlertViewSet,
    StockCountViewSet, ProductLotViewSet, SerialNumberViewSet,
)

router = DefaultRouter()
router.register("balances", StockBalanceViewSet, basename="stock-balance")
router.register("documents", StockDocumentViewSet, basename="stock-document")
router.register("movements", StockMovementViewSet, basename="stock-movement")
router.register("transfers", StockTransferViewSet, basename="stock-transfer")
router.register("alerts", StockAlertViewSet, basename="stock-alert")
router.register("counts", StockCountViewSet, basename="stock-counts")
router.register("lots", ProductLotViewSet, basename="product-lots")
router.register("serials", SerialNumberViewSet, basename="serial-numbers")

urlpatterns = [
    path("", include(router.urls)),
]
