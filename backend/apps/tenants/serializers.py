from rest_framework import serializers
from apps.tenants.models import Tenant
from apps.subscriptions.models import Subscription, Plan, PlanFeature


class PlanFeatureSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanFeature
        fields = ["id", "key", "value", "description"]
        read_only_fields = ["id"]


class PlanSerializer(serializers.ModelSerializer):
    features = PlanFeatureSerializer(many=True, read_only=True)

    class Meta:
        model = Plan
        fields = [
            "id", "code", "name", "description",
            "price_monthly", "price_yearly", "currency",
            "is_public", "sort_order", "is_active",
            "features",
        ]
        read_only_fields = ["id"]


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = PlanSerializer(read_only=True)
    plan_id = serializers.UUIDField(write_only=True, required=False)
    tenant_name = serializers.CharField(source="tenant.name", read_only=True)
    plan_code = serializers.CharField(source="plan.code", read_only=True)
    plan_name = serializers.CharField(source="plan.name", read_only=True)

    class Meta:
        model = Subscription
        fields = [
            "id", "tenant", "tenant_name", "plan", "plan_id", "plan_code", "plan_name",
            "status", "billing_cycle",
            "starts_at", "ends_at", "trial_ends_at", "is_active",
        ]
        read_only_fields = ["id"]

    def create(self, validated_data):
        plan_id = validated_data.pop("plan_id", None)
        if plan_id:
            validated_data["plan_id"] = plan_id
        return super().create(validated_data)

    def update(self, instance, validated_data):
        plan_id = validated_data.pop("plan_id", None)
        if plan_id:
            instance.plan_id = plan_id
        return super().update(instance, validated_data)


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
        sub = (
            obj.subscriptions.filter(is_active=True)
            .exclude(status__in=["cancelled", "suspended"])
            .select_related("plan")
            .order_by("-starts_at")
            .first()
        )
        if sub:
            return SubscriptionSerializer(sub).data
        return None
