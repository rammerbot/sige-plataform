from rest_framework import serializers
from .models import ExpenseCategory, Expense

class ExpenseCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpenseCategory
        fields = ("id", "code", "name", "parent", "is_active", "company")
        read_only_fields = ("id", "company")

class ExpenseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Expense
        fields = (
            "id", "number", "category", "branch", "expense_date", "description",
            "amount", "currency", "exchange_rate", "amount_functional", "status",
            "financial_account", "cash_session", "paid_by", "notes", "company", "created_at",
        )
        read_only_fields = ("id", "number", "status", "amount_functional", "company", "created_at")
