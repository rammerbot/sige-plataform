from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.catalog.views import (
    CategoryViewSet, BrandViewSet, UnitOfMeasureViewSet,
    ProductViewSet, ProductVariantViewSet,
    SalesChannelViewSet, PriceListViewSet, ProductPriceViewSet,
)

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("brands", BrandViewSet, basename="brand")
router.register("units", UnitOfMeasureViewSet, basename="unit")
router.register("products", ProductViewSet, basename="product")
router.register("variants", ProductVariantViewSet, basename="variant")
router.register("channels", SalesChannelViewSet, basename="channel")
router.register("price-lists", PriceListViewSet, basename="price-list")
router.register("prices", ProductPriceViewSet, basename="product-price")

urlpatterns = [
    path("", include(router.urls)),
]
