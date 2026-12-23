from django.contrib import admin
from .models import ExpenseCategory, Expense
@admin.register(ExpenseCategory)
class ExpenseCategoryAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "company")
@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("number", "description", "amount", "currency", "status", "expense_date", "branch")
    list_filter = ("status",)
