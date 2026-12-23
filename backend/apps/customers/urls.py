from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CustomerViewSet, CustomerTagViewSet, CustomerInteractionViewSet

router = DefaultRouter()
router.register("customers", CustomerViewSet, basename="customers")
router.register("customer-tags", CustomerTagViewSet, basename="customer-tags")
router.register("customer-interactions", CustomerInteractionViewSet, basename="customer-interactions")

urlpatterns = [
    path("", include(router.urls)),
]
