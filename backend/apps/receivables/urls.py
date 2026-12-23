from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import AccountReceivableViewSet
router = DefaultRouter()
router.register("receivables", AccountReceivableViewSet, basename="receivables")
urlpatterns = [path("", include(router.urls))]
