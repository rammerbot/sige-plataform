from rest_framework.routers import DefaultRouter
from .views import (
    PlatformTenantViewSet,
    PlatformPlanViewSet,
    PlatformUserViewSet,
    PlatformCompanyViewSet,
    PlatformSubscriptionViewSet,
    PlatformStatsViewSet,
)

router = DefaultRouter()
router.register("tenants", PlatformTenantViewSet, basename="platform-tenants")
router.register("companies", PlatformCompanyViewSet, basename="platform-companies")
router.register("plans", PlatformPlanViewSet, basename="platform-plans")
router.register("users", PlatformUserViewSet, basename="platform-users")
router.register("subscriptions", PlatformSubscriptionViewSet, basename="platform-subscriptions")
router.register("stats", PlatformStatsViewSet, basename="platform-stats")

urlpatterns = router.urls
