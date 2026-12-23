from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import AccountPayableViewSet
router = DefaultRouter()
router.register("payables", AccountPayableViewSet, basename="payables")
urlpatterns = [path("", include(router.urls))]
