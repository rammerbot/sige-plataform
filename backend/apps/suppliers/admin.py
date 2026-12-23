from django.contrib import admin
from apps.suppliers.models import Supplier, SupplierContact, SupplierDocument, SupplierProduct


class SupplierContactInline(admin.TabularInline):
    model = SupplierContact
    extra = 0


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("code", "legal_name", "tax_id", "company", "currency", "is_active")
    search_fields = ("code", "legal_name", "tax_id")
    list_filter = ("is_active",)
    raw_id_fields = ("tenant", "company")
    inlines = [SupplierContactInline]


@admin.register(SupplierProduct)
class SupplierProductAdmin(admin.ModelAdmin):
    list_display = ("supplier", "product", "last_cost", "currency")
    raw_id_fields = ("tenant", "company", "supplier", "product")
