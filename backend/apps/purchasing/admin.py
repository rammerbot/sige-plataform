from django.contrib import admin
from apps.purchasing.models import (
    PurchaseOrder, PurchaseOrderLine, GoodsReceipt, GoodsReceiptLine,
    SupplierInvoice, PurchaseCostAllocation,
)


class POLInline(admin.TabularInline):
    model = PurchaseOrderLine
    extra = 0
    raw_id_fields = ("product", "variant")


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = ("number", "supplier", "status", "order_date", "total", "company")
    list_filter = ("status",)
    search_fields = ("number",)
    raw_id_fields = ("tenant", "company", "branch", "warehouse", "supplier")
    inlines = [POLInline]


class GRLInline(admin.TabularInline):
    model = GoodsReceiptLine
    extra = 0
    raw_id_fields = ("product", "purchase_order_line")


@admin.register(GoodsReceipt)
class GoodsReceiptAdmin(admin.ModelAdmin):
    list_display = ("number", "purchase_order", "status", "receipt_date", "warehouse")
    list_filter = ("status",)
    raw_id_fields = ("tenant", "company", "purchase_order", "warehouse")
    inlines = [GRLInline]


@admin.register(SupplierInvoice)
class SupplierInvoiceAdmin(admin.ModelAdmin):
    list_display = ("number", "supplier", "status", "payment_status", "total", "issue_date")
    list_filter = ("status", "payment_status")
    raw_id_fields = ("tenant", "company", "supplier", "purchase_order", "goods_receipt")


@admin.register(PurchaseCostAllocation)
class PurchaseCostAdmin(admin.ModelAdmin):
    list_display = ("purchase_order", "cost_type", "amount", "allocated")
    raw_id_fields = ("tenant", "company", "purchase_order", "goods_receipt")
