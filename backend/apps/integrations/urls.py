from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import IntegrationConnectorViewSet, WebhookDeliveryViewSet

router = DefaultRouter()
router.register("connectors", IntegrationConnectorViewSet, basename="connectors")
router.register("deliveries", WebhookDeliveryViewSet, basename="webhook-deliveries")
urlpatterns = [path("", include(router.urls))]
