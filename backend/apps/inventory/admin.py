from django.contrib import admin
from apps.inventory.models import (
    StockBalance, StockDocument, StockDocumentLine, StockMovement,
    StockTransfer, StockAlert, ProductLot, SerialNumber,
)


class StockDocumentLineInline(admin.TabularInline):
    model = StockDocumentLine
    extra = 0
    raw_id_fields = ("product", "variant", "lot")


@admin.register(StockDocument)
class StockDocumentAdmin(admin.ModelAdmin):
    list_display = ("number", "document_type", "status", "company", "document_date")
    list_filter = ("document_type", "status")
    search_fields = ("number",)
    raw_id_fields = ("tenant", "company", "branch", "warehouse", "warehouse_dest")
    inlines = [StockDocumentLineInline]
    readonly_fields = ("confirmed_at", "confirmed_by")


@admin.register(StockBalance)
class StockBalanceAdmin(admin.ModelAdmin):
    list_display = ("product", "warehouse", "quantity_on_hand", "quantity_reserved", "avg_cost")
    list_filter = ("warehouse",)
    search_fields = ("product__sku", "product__name")
    raw_id_fields = ("tenant", "company", "warehouse", "product", "variant")


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("movement_date", "direction", "product", "warehouse", "quantity", "balance_after")
    list_filter = ("direction",)
    search_fields = ("product__sku",)
    raw_id_fields = ("tenant", "company", "document", "product", "warehouse")
    readonly_fields = [f.name for f in StockMovement._meta.fields]


@admin.register(StockTransfer)
class StockTransferAdmin(admin.ModelAdmin):
    list_display = ("number", "status", "warehouse_from", "warehouse_to", "transfer_date")
    list_filter = ("status",)
    raw_id_fields = ("tenant", "company", "warehouse_from", "warehouse_to")


@admin.register(StockAlert)
class StockAlertAdmin(admin.ModelAdmin):
    list_display = ("alert_type", "product", "warehouse", "is_resolved", "created_at")
    list_filter = ("alert_type", "is_resolved")
    raw_id_fields = ("tenant", "company", "product", "warehouse")


@admin.register(ProductLot)
class ProductLotAdmin(admin.ModelAdmin):
    list_display = ("lot_number", "product", "expires_at", "quantity", "warehouse")
    raw_id_fields = ("tenant", "company", "product", "warehouse")


@admin.register(SerialNumber)
class SerialNumberAdmin(admin.ModelAdmin):
    list_display = ("serial", "product", "status", "warehouse")
    list_filter = ("status",)
    raw_id_fields = ("tenant", "company", "product", "warehouse")
