from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import PermissionViewSet, RoleViewSet, UserMembershipViewSet

router = DefaultRouter()
router.register("catalog", PermissionViewSet, basename="permissions-catalog")
router.register("roles", RoleViewSet, basename="roles")
router.register("memberships", UserMembershipViewSet, basename="memberships")

urlpatterns = [path("", include(router.urls))]
