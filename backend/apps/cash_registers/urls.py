from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CashRegisterViewSet, CashSessionViewSet

router = DefaultRouter()
router.register("registers", CashRegisterViewSet, basename="cash-registers")
router.register("sessions", CashSessionViewSet, basename="cash-sessions")

urlpatterns = [path("", include(router.urls))]
