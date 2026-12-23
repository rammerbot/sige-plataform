from rest_framework import serializers
from .models import AccountReceivable, ReceivablePayment

class ReceivablePaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReceivablePayment
        fields = (
            "id", "amount", "currency", "exchange_rate", "amount_applied",
            "payment_date", "payment_method", "financial_account", "reference", "notes", "created_at",
        )
        read_only_fields = ("id", "amount_applied", "created_at")

class AccountReceivableSerializer(serializers.ModelSerializer):
    payments = ReceivablePaymentSerializer(many=True, read_only=True)
    class Meta:
        model = AccountReceivable
        fields = (
            "id", "number", "customer", "sale", "branch", "issue_date", "due_date",
            "currency", "original_amount", "amount_paid", "balance", "exchange_rate",
            "status", "notes", "payments", "company", "created_at",
        )
        read_only_fields = ("id", "number", "amount_paid", "balance", "status", "company", "created_at")
