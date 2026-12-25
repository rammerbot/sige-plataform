from rest_framework import serializers
from .models import CashRegister, CashSession, CashMovement
from .services import CashRegisterService


class CashRegisterSerializer(serializers.ModelSerializer):
    class Meta:
        model = CashRegister
        fields = (
            "id", "code", "name", "branch", "currency",
            "assigned_user", "is_active", "company",
        )
        read_only_fields = ("id", "company")


class CashMovementSerializer(serializers.ModelSerializer):
    movement_type_display = serializers.CharField(
        source="get_movement_type_display", read_only=True
    )

    class Meta:
        model = CashMovement
        fields = (
            "id", "movement_type", "movement_type_display", "amount",
            "currency", "reference", "notes", "affects_cash", "created_at",
            "created_by",
        )
        read_only_fields = ("id", "created_at", "created_by")


class CashSessionSerializer(serializers.ModelSerializer):
    movements = CashMovementSerializer(many=True, read_only=True)
    summary = serializers.SerializerMethodField()
    cash_register_code = serializers.CharField(
        source="cash_register.code", read_only=True
    )
    status_display = serializers.CharField(
        source="get_status_display", read_only=True
    )
    opened_by_name = serializers.SerializerMethodField()
    closed_by_name = serializers.SerializerMethodField()
    approved_by_name = serializers.SerializerMethodField()

    class Meta:
        model = CashSession
        fields = (
            "id", "cash_register", "cash_register_code", "branch",
            "status", "status_display", "currency",
            "opening_amount", "expected_cash", "counted_cash",
            "difference", "difference_reason",
            "opened_by", "opened_by_name",
            "closed_by", "closed_by_name",
            "approved_by", "approved_by_name",
            "opened_at", "closed_at", "notes",
            "movements", "summary", "company",
        )
        read_only_fields = (
            "id", "status", "expected_cash", "counted_cash", "difference",
            "opened_by", "closed_by", "approved_by",
            "opened_at", "closed_at", "company", "summary",
        )

    def get_summary(self, obj):
        try:
            return CashRegisterService.session_summary(obj)
        except Exception:
            return None

    def get_opened_by_name(self, obj):
        u = getattr(obj, "opened_by", None)
        return str(u) if u else None

    def get_closed_by_name(self, obj):
        u = getattr(obj, "closed_by", None)
        return str(u) if u else None

    def get_approved_by_name(self, obj):
        u = getattr(obj, "approved_by", None)
        return str(u) if u else None
