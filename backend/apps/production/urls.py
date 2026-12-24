from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    BillOfMaterialsViewSet, ProductionOrderViewSet,
    DiningAreaViewSet, DiningTableViewSet, TableOrderViewSet,
)

router = DefaultRouter()
router.register("boms", BillOfMaterialsViewSet, basename="boms")
router.register("orders", ProductionOrderViewSet, basename="production-orders")
router.register("dining-areas", DiningAreaViewSet, basename="dining-areas")
router.register("tables", DiningTableViewSet, basename="dining-tables")
router.register("table-orders", TableOrderViewSet, basename="table-orders")

urlpatterns = [path("", include(router.urls))]
