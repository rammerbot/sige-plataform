from django.contrib import admin
from .models import AccountReceivable, ReceivablePayment
class PayInline(admin.TabularInline):
    model = ReceivablePayment
    extra = 0
@admin.register(AccountReceivable)
class AccountReceivableAdmin(admin.ModelAdmin):
    list_display = ("number", "customer", "balance", "currency", "due_date", "status", "company")
    list_filter = ("status",)
    inlines = [PayInline]
