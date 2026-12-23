from rest_framework import serializers
from .models import FinancialAccount, FinancialMovement, BankReconciliation

class FinancialAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinancialAccount
        fields = (
            "id", "code", "name", "account_type", "currency", "bank_name",
            "account_number", "balance", "branch", "is_active", "company",
        )
        read_only_fields = ("id", "balance", "company")

class FinancialMovementSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinancialMovement
        fields = (
            "id", "movement_type", "account", "counterparty_account", "amount", "currency",
            "exchange_rate", "amount_functional", "movement_date", "reference",
            "transfer_group", "notes", "is_reconciled", "created_at",
        )
        read_only_fields = ("id", "transfer_group", "is_reconciled", "created_at")

class BankReconciliationSerializer(serializers.ModelSerializer):
    class Meta:
        model = BankReconciliation
        fields = (
            "id", "account", "period_start", "period_end", "statement_balance",
            "system_balance", "difference", "status", "notes", "completed_at", "company",
        )
        read_only_fields = ("id", "system_balance", "difference", "status", "completed_at", "company")
