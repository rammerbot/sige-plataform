from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CurrencyViewSet, ExchangeRateViewSet, bcv_rate

router = DefaultRouter()
router.register("list", CurrencyViewSet, basename="currencies")
router.register("exchange-rates", ExchangeRateViewSet, basename="exchange-rates")

urlpatterns = [
    path("bcv-rate/", bcv_rate, name="bcv-rate"),
    path("", include(router.urls)),
]
