from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    SalesChannelViewSet, PaymentMethodViewSet, SalesOrderViewSet,
    SaleViewSet, SalesReturnViewSet, CommissionRuleViewSet, CommissionEntryViewSet,
)

router = DefaultRouter()
router.register("channels", SalesChannelViewSet, basename="sales-channels")
router.register("payment-methods", PaymentMethodViewSet, basename="payment-methods")
router.register("orders", SalesOrderViewSet, basename="sales-orders")
router.register("sales", SaleViewSet, basename="sales")
router.register("returns", SalesReturnViewSet, basename="sales-returns")
router.register("commission-rules", CommissionRuleViewSet, basename="commission-rules")
router.register("commissions", CommissionEntryViewSet, basename="commissions")

urlpatterns = [
    path("", include(router.urls)),
]
