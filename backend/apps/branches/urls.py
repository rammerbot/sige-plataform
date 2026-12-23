from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.branches.views import BranchViewSet

router = DefaultRouter()
router.register("", BranchViewSet, basename="branch")

urlpatterns = [
    path("", include(router.urls)),
]
