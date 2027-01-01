from rest_framework import serializers
from django.db import transaction
from apps.tenants.models import Tenant
from apps.subscriptions.models import Subscription, Plan, PlanFeature


class PlanFeatureSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanFeature
        fields = ["id", "key", "value", "description"]
        read_only_fields = ["id"]


class PlanSerializer(serializers.ModelSerializer):
    """
    Serializer de planes SaaS.
    - Lectura: incluye features anidadas.
    - Escritura: acepta features opcionales [{key, value, description?}, ...]
      y las sincroniza (crea/actualiza por key).
      Con replace_features=true elimina keys no enviadas.
    """

    features = PlanFeatureSerializer(many=True, required=False)
    replace_features = serializers.BooleanField(
        write_only=True, required=False, default=False
    )
    features_count = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Plan
        fields = [
            "id",
            "code",
            "name",
            "description",
            "price_monthly",
            "price_yearly",
            "currency",
            "is_public",
            "sort_order",
            "is_active",
            "features",
            "features_count",
            "replace_features",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "features_count"]

    def get_features_count(self, obj):
        if hasattr(obj, "_prefetched_objects_cache") and "features" in obj._prefetched_objects_cache:
            return len(obj.features.all())
        return obj.features.count()

    def validate_code(self, value):
        value = (value or "").strip().lower().replace(" ", "_")
        if not value:
            raise serializers.ValidationError("El código del plan es obligatorio.")
        qs = Plan.objects.filter(code=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Ya existe un plan con este código.")
        return value

    def validate_price_monthly(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("El precio no puede ser negativo.")
        return value

    def validate_price_yearly(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("El precio no puede ser negativo.")
        return value

    def _sync_features(self, plan, features_data, replace=False):
        if features_data is None:
            return
        if replace:
            keep_keys = {str(row.get("key")) for row in features_data if row.get("key")}
            plan.features.exclude(key__in=keep_keys).delete()
        for row in features_data:
            key = (row.get("key") or "").strip()
            if not key:
                continue
            PlanFeature.objects.update_or_create(
                plan=plan,
                key=key,
                defaults={
                    "value": str(row.get("value", "")),
                    "description": (row.get("description") or "")[:255],
                },
            )

    @transaction.atomic
    def create(self, validated_data):
        features_data = validated_data.pop("features", None)
        validated_data.pop("replace_features", None)
        plan = Plan.objects.create(**validated_data)
        self._sync_features(plan, features_data, replace=True)
        return plan

    @transaction.atomic
    def update(self, instance, validated_data):
        features_data = validated_data.pop("features", None)
        replace = validated_data.pop("replace_features", False)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        self._sync_features(instance, features_data, replace=replace)
        return instance


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = PlanSerializer(read_only=True)
    plan_id = serializers.UUIDField(write_only=True, required=False)
    tenant_name = serializers.CharField(source="tenant.name", read_only=True)
    plan_code = serializers.CharField(source="plan.code", read_only=True)
    plan_name = serializers.CharField(source="plan.name", read_only=True)

    class Meta:
        model = Subscription
        fields = [
            "id",
            "tenant",
            "tenant_name",
            "plan",
            "plan_id",
            "plan_code",
            "plan_name",
            "status",
            "billing_cycle",
            "starts_at",
            "ends_at",
            "trial_ends_at",
            "is_active",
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
            "id",
            "name",
            "slug",
            "legal_name",
            "tax_id",
            "email",
            "phone",
            "status",
            "default_currency",
            "timezone",
            "is_active",
            "created_at",
            "active_subscription",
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
