from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.pos.views import POSTerminalViewSet, POSSessionViewSet, POSTicketViewSet

router = DefaultRouter()
router.register("terminals", POSTerminalViewSet, basename="pos-terminals")
router.register("sessions", POSSessionViewSet, basename="pos-sessions")
router.register("tickets", POSTicketViewSet, basename="pos-tickets")

urlpatterns = [path("", include(router.urls))]
