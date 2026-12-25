from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    ConvertAmountView, RegisterRateView,
    CurrencyViewSet, ExchangeRateViewSet, bcv_rate,
)

router = DefaultRouter()
router.register("list", CurrencyViewSet, basename="currencies")
router.register("exchange-rates", ExchangeRateViewSet, basename="exchange-rates")

urlpatterns = [
    path("bcv-rate/", bcv_rate, name="bcv-rate"),
    path("", include(router.urls)),
]

urlpatterns += [
    path("convert/", ConvertAmountView.as_view(), name="currency-convert"),
    path("rates/register/", RegisterRateView.as_view(), name="currency-rate-register"),
]
