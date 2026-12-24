from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CampaignViewSet, CouponViewSet, PromotionViewSet

router = DefaultRouter()
router.register("campaigns", CampaignViewSet, basename="campaigns")
router.register("coupons", CouponViewSet, basename="coupons")
router.register("promotions", PromotionViewSet, basename="promotions")
urlpatterns = [path("", include(router.urls))]
