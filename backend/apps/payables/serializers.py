from rest_framework import serializers
from .models import AccountPayable, PayablePayment

class PayablePaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = PayablePayment
        fields = (
            "id", "amount", "currency", "exchange_rate", "amount_applied",
            "payment_date", "financial_account", "reference", "notes", "created_at",
        )
        read_only_fields = ("id", "amount_applied", "created_at")

class AccountPayableSerializer(serializers.ModelSerializer):
    payments = PayablePaymentSerializer(many=True, read_only=True)
    class Meta:
        model = AccountPayable
        fields = (
            "id", "number", "supplier", "supplier_invoice", "branch", "issue_date", "due_date",
            "currency", "original_amount", "amount_paid", "balance", "exchange_rate",
            "status", "notes", "payments", "company", "created_at",
        )
        read_only_fields = ("id", "number", "amount_paid", "balance", "status", "company", "created_at")
