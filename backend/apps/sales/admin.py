from django.contrib import admin
from .models import (
    PaymentMethod, SalesOrder, SalesOrderLine,
    Sale, SaleLine, SalePayment, SalesReturn, SalesReturnLine,
    CommissionRule, CommissionEntry,
)


@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "method_type", "currency", "is_default", "is_active", "company")
    list_filter = ("method_type", "currency", "is_active", "is_default")
    search_fields = ("code", "name")
    ordering = ("sort_order", "name")


class SaleLineInline(admin.TabularInline):
    model = SaleLine
    extra = 0


class SalePaymentInline(admin.TabularInline):
    model = SalePayment
    extra = 0


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ("number", "customer", "status", "payment_status", "total", "company", "confirmed_at")
    list_filter = ("status", "payment_status")
    search_fields = ("number",)
    inlines = [SaleLineInline, SalePaymentInline]


@admin.register(SalesOrder)
class SalesOrderAdmin(admin.ModelAdmin):
    list_display = ("number", "customer", "status", "total", "company")


@admin.register(SalesReturn)
class SalesReturnAdmin(admin.ModelAdmin):
    list_display = ("number", "sale", "status", "total", "resolution")


@admin.register(CommissionRule)
class CommissionRuleAdmin(admin.ModelAdmin):
    list_display = ("name", "percent", "seller", "channel", "company")


@admin.register(CommissionEntry)
class CommissionEntryAdmin(admin.ModelAdmin):
    list_display = ("sale", "seller", "percent", "amount", "created_at")
