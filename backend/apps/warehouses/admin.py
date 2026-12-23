from django.contrib import admin
from apps.warehouses.models import Warehouse


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "branch", "warehouse_type", "is_default", "allows_sales", "is_active")
    list_filter = ("warehouse_type", "is_active", "allows_sales")
    search_fields = ("name", "code", "branch__name")
    raw_id_fields = ("tenant", "company", "branch")
