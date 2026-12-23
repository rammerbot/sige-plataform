from django.contrib import admin
from .models import FinancialAccount, FinancialMovement, BankReconciliation

@admin.register(FinancialAccount)
class FinancialAccountAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "account_type", "currency", "balance", "company")

@admin.register(FinancialMovement)
class FinancialMovementAdmin(admin.ModelAdmin):
    list_display = ("movement_type", "account", "amount", "currency", "movement_date", "is_reconciled")
    list_filter = ("movement_type",)

@admin.register(BankReconciliation)
class BankReconciliationAdmin(admin.ModelAdmin):
    list_display = ("account", "period_start", "period_end", "status", "difference")
