from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import FinancialAccountViewSet, FinancialMovementViewSet, BankReconciliationViewSet

router = DefaultRouter()
router.register("accounts", FinancialAccountViewSet, basename="financial-accounts")
router.register("movements", FinancialMovementViewSet, basename="financial-movements")
router.register("reconciliations", BankReconciliationViewSet, basename="bank-reconciliations")

urlpatterns = [path("", include(router.urls))]
