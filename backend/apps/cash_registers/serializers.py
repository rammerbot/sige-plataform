from rest_framework import serializers
from .models import CashRegister, CashSession, CashMovement

class CashRegisterSerializer(serializers.ModelSerializer):
    class Meta:
        model = CashRegister
        fields = ("id", "code", "name", "branch", "currency", "assigned_user", "is_active", "company")
        read_only_fields = ("id", "company")

class CashMovementSerializer(serializers.ModelSerializer):
    class Meta:
        model = CashMovement
        fields = ("id", "movement_type", "amount", "currency", "reference", "notes", "affects_cash", "created_at")
        read_only_fields = ("id", "created_at")

class CashSessionSerializer(serializers.ModelSerializer):
    movements = CashMovementSerializer(many=True, read_only=True)

    class Meta:
        model = CashSession
        fields = (
            "id", "cash_register", "branch", "status", "currency", "opening_amount",
            "expected_cash", "counted_cash", "difference", "difference_reason",
            "opened_by", "closed_by", "approved_by", "opened_at", "closed_at",
            "notes", "movements", "company",
        )
        read_only_fields = (
            "id", "status", "expected_cash", "counted_cash", "difference",
            "opened_by", "closed_by", "approved_by", "opened_at", "closed_at", "company",
        )
