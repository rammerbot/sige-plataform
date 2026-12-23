from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CurrencyViewSet, ExchangeRateViewSet

router = DefaultRouter()
router.register("currencies", CurrencyViewSet, basename="currencies")
router.register("exchange-rates", ExchangeRateViewSet, basename="exchange-rates")

urlpatterns = [path("", include(router.urls))]
