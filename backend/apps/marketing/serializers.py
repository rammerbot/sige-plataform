from rest_framework import serializers
from .models import Campaign, Coupon, Promotion


class CampaignSerializer(serializers.ModelSerializer):
    class Meta:
        model = Campaign
        fields = ["id", "code", "name", "description", "status", "starts_at", "ends_at", "is_active"]


class CouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = [
            "id", "campaign", "code", "discount_type", "value", "max_uses",
            "used_count", "min_order_amount", "valid_from", "valid_to", "is_active",
        ]
        read_only_fields = ["id", "used_count"]


class PromotionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Promotion
        fields = [
            "id", "name", "product", "category", "discount_percent",
            "buy_qty", "get_qty", "valid_from", "valid_to", "is_active",
        ]
