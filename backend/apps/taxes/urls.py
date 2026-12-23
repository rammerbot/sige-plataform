from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import TaxViewSet, TaxRateViewSet, FiscalCategoryViewSet, ExemptionRuleViewSet, WithholdingRuleViewSet

router = DefaultRouter()
router.register("taxes", TaxViewSet, basename="taxes")
router.register("tax-rates", TaxRateViewSet, basename="tax-rates")
router.register("fiscal-categories", FiscalCategoryViewSet, basename="fiscal-categories")
router.register("exemptions", ExemptionRuleViewSet, basename="exemptions")
router.register("withholdings", WithholdingRuleViewSet, basename="withholdings")

urlpatterns = [path("", include(router.urls))]
