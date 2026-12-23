from django.contrib import admin
from .models import CashRegister, CashSession, CashMovement

@admin.register(CashRegister)
class CashRegisterAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "branch", "currency", "company", "is_active")

class MovementInline(admin.TabularInline):
    model = CashMovement
    extra = 0

@admin.register(CashSession)
class CashSessionAdmin(admin.ModelAdmin):
    list_display = ("cash_register", "status", "opening_amount", "expected_cash", "counted_cash", "difference", "opened_at")
    list_filter = ("status",)
    inlines = [MovementInline]
