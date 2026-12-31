from rest_framework import serializers
from apps.purchasing.models import (
    PurchaseOrder, PurchaseOrderLine, GoodsReceipt, GoodsReceiptLine,
    SupplierInvoice, SupplierInvoiceLine, PurchaseCostAllocation,
)


class PurchaseOrderLineSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    quantity_pending = serializers.DecimalField(
        max_digits=18, decimal_places=6, read_only=True
    )
    line_total = serializers.DecimalField(max_digits=18, decimal_places=6, read_only=True)

    class Meta:
        model = PurchaseOrderLine
        fields = [
            "id", "product", "product_sku", "variant", "description",
            "quantity", "quantity_received", "quantity_pending",
            "unit_cost", "discount_percent", "tax_rate", "line_total",
        ]


class PurchaseOrderSerializer(serializers.ModelSerializer):
    lines = PurchaseOrderLineSerializer(many=True, required=False)
    supplier_name = serializers.CharField(source="supplier.legal_name", read_only=True, allow_null=True)

    class Meta:
        model = PurchaseOrder
        extra_kwargs = {"number": {"required": False, "allow_blank": True}}
        fields = [
            "id", "company", "number", "status", "branch", "warehouse",
            "supplier", "supplier_name", "order_date", "expected_date",
            "currency", "exchange_rate", "payment_terms", "notes",
            "subtotal", "discount_total", "tax_total", "total",
            "approved_at", "lines", "created_at",
        ]
        read_only_fields = [
            "id", "company", "status", "subtotal", "discount_total",
            "tax_total", "total", "approved_at", "created_at",
        ]


class GoodsReceiptLineSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)

    class Meta:
        model = GoodsReceiptLine
        fields = [
            "id", "purchase_order_line", "product", "product_sku", "variant",
            "quantity_ordered", "quantity_received", "quantity_rejected",
            "unit_cost", "lot_number", "notes",
        ]


class GoodsReceiptSerializer(serializers.ModelSerializer):
    # number opcional: se genera en perform_create

    lines = GoodsReceiptLineSerializer(many=True, required=False)

    class Meta:
        model = GoodsReceipt
        extra_kwargs = {"number": {"required": False, "allow_blank": True}}
        fields = [
            "id", "company", "number", "status", "purchase_order", "warehouse",
            "receipt_date", "notes", "confirmed_at", "lines", "created_at",
        ]
        read_only_fields = ["id", "company", "status", "confirmed_at", "created_at"]


class SupplierInvoiceLineSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = SupplierInvoiceLine
        fields = [
            "id", "product", "product_sku", "product_name", "description",
            "quantity", "unit_cost", "tax_rate",
            "line_subtotal", "tax_amount", "line_total",
        ]

class SupplierInvoiceSerializer(serializers.ModelSerializer):
    balance_due = serializers.DecimalField(max_digits=18, decimal_places=6, read_only=True)
    lines = SupplierInvoiceLineSerializer(many=True, read_only=True)
    supplier_name = serializers.CharField(source="supplier.legal_name", read_only=True)

    class Meta:
        model = SupplierInvoice
        fields = [
            "id", "company", "number", "control_number", "supplier", "purchase_order", "goods_receipt",
            "status", "payment_status", "issue_date", "due_date",
            "currency", "exchange_rate", "subtotal", "tax_total", "discount_total",
            "total", "amount_paid", "balance_due", "payment_reference", "notes",
            "lines", "supplier_name", "created_at",
        ]
        read_only_fields = ["id", "company", "status", "amount_paid", "created_at"]


class PurchaseCostAllocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseCostAllocation
        fields = [
            "id", "purchase_order", "goods_receipt", "cost_type",
            "description", "amount", "currency", "allocated",
        ]


