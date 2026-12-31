from django.contrib import admin
from .models import (
    ExpenseCategory, Expense, ExpenseApprovalPolicy,
    ExpenseApprovalLog, RecurringExpense,
)

@admin.register(ExpenseCategory)
class ExpenseCategoryAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "company", "is_active")
    search_fields = ("code", "name")

@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("number", "description", "amount", "currency", "status", "expense_date", "company")
    list_filter = ("status", "currency")
    search_fields = ("number", "description")

@admin.register(ExpenseApprovalPolicy)
class ExpenseApprovalPolicyAdmin(admin.ModelAdmin):
    list_display = ("name", "min_amount", "currency", "required_permission", "is_enabled", "company")

@admin.register(RecurringExpense)
class RecurringExpenseAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "amount", "frequency", "next_run", "is_enabled", "company")
    list_filter = ("frequency", "is_enabled")

@admin.register(ExpenseApprovalLog)
class ExpenseApprovalLogAdmin(admin.ModelAdmin):
    list_display = ("expense", "action", "actor", "created_at")
    list_filter = ("action",)
