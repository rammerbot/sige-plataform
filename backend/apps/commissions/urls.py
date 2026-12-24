from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CommissionRuleViewSet, CommissionEntryViewSet, CommissionSummaryView

router = DefaultRouter()
router.register("rules", CommissionRuleViewSet, basename="commission-rules")
router.register("entries", CommissionEntryViewSet, basename="commission-entries")

urlpatterns = [
    path("summary/", CommissionSummaryView.as_view()),
    path("", include(router.urls)),
]
