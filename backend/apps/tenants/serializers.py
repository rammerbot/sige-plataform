from rest_framework import serializers
from apps.tenants.models import Tenant
from apps.subscriptions.models import Subscription, Plan


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = ["id", "code", "name", "description", "price_monthly", "price_yearly", "currency"]


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = PlanSerializer(read_only=True)

    class Meta:
        model = Subscription
        fields = [
            "id", "plan", "status", "billing_cycle",
            "starts_at", "ends_at", "trial_ends_at", "is_active",
        ]


class TenantSerializer(serializers.ModelSerializer):
    active_subscription = serializers.SerializerMethodField()

    class Meta:
        model = Tenant
        fields = [
            "id", "name", "slug", "legal_name", "tax_id", "email", "phone",
            "status", "default_currency", "timezone", "is_active",
            "created_at", "active_subscription",
        ]
        read_only_fields = ["id", "slug", "created_at"]

    def get_active_subscription(self, obj):
        sub = obj.subscriptions.filter(is_active=True).select_related("plan").first()
        if sub:
            return SubscriptionSerializer(sub).data
        return None
