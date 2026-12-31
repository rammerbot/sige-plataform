from rest_framework import serializers
from .models import (
    ExpenseCategory,
    Expense,
    ExpenseApprovalPolicy,
    ExpenseApprovalLog,
    RecurringExpense,
)


class ExpenseCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpenseCategory
        fields = ("id", "code", "name", "parent", "is_active", "company")
        read_only_fields = ("id", "company")


class ExpenseApprovalPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = ExpenseApprovalPolicy
        fields = (
            "id", "name", "min_amount", "currency", "required_permission",
            "priority", "is_enabled", "is_active", "company", "created_at",
        )
        read_only_fields = ("id", "company", "created_at")


class ExpenseApprovalLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = ExpenseApprovalLog
        fields = (
            "id", "expense", "action", "actor", "actor_name", "notes",
            "amount_snapshot", "created_at",
        )
        read_only_fields = fields

    def get_actor_name(self, obj):
        if not obj.actor:
            return None
        return getattr(obj.actor, "get_full_name", lambda: None)() or str(obj.actor)


class ExpenseSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    policy_name = serializers.CharField(source="approval_policy.name", read_only=True, default=None)

    class Meta:
        model = Expense
        fields = (
            "id", "number", "category", "category_name", "branch", "expense_date",
            "description", "amount", "currency", "exchange_rate", "amount_functional",
            "status", "financial_account", "cash_session", "paid_by", "notes",
            "requires_approval", "approval_policy", "policy_name",
            "submitted_at", "submitted_by", "approved_at", "approved_by",
            "rejection_reason", "recurring_source",
            "company", "created_at",
        )
        read_only_fields = (
            "id", "number", "status", "amount_functional", "company", "created_at",
            "requires_approval", "approval_policy", "submitted_at", "submitted_by",
            "approved_at", "approved_by", "rejection_reason", "recurring_source",
        )


class RecurringExpenseSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = RecurringExpense
        fields = (
            "id", "code", "name", "category", "category_name", "branch",
            "description", "amount", "currency", "financial_account",
            "frequency", "day_of_month", "next_run", "end_date",
            "auto_submit", "is_enabled", "last_generated_at", "notes",
            "company", "created_at",
        )
        read_only_fields = ("id", "company", "last_generated_at", "created_at")
