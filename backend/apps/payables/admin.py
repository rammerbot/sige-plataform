from django.contrib import admin
from .models import AccountPayable, PayablePayment
class PayInline(admin.TabularInline):
    model = PayablePayment
    extra = 0
@admin.register(AccountPayable)
class AccountPayableAdmin(admin.ModelAdmin):
    list_display = ("number", "supplier", "balance", "currency", "due_date", "status", "company")
    list_filter = ("status",)
    inlines = [PayInline]
