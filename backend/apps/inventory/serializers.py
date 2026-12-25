from rest_framework import serializers
from apps.inventory.models import (
    StockBalance, StockDocument, StockDocumentLine, StockMovement,
    StockTransfer, StockTransferLine, StockAlert,
)


class StockBalanceSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    quantity_available = serializers.DecimalField(
        max_digits=18, decimal_places=6, read_only=True
    )

    class Meta:
        model = StockBalance
        fields = [
            "id", "company", "warehouse", "warehouse_code",
            "product", "product_sku", "product_name", "variant",
            "quantity_on_hand", "quantity_reserved", "quantity_in_transit",
            "quantity_damaged", "quantity_quarantine", "quantity_available",
            "avg_cost", "updated_at",
        ]
        read_only_fields = fields


class StockDocumentLineSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)

    class Meta:
        model = StockDocumentLine
        fields = [
            "id", "product", "product_sku", "variant", "quantity",
            "unit_cost", "lot", "notes",
        ]


class StockDocumentSerializer(serializers.ModelSerializer):
    lines = StockDocumentLineSerializer(many=True, required=False)

    class Meta:
        model = StockDocument
        fields = [
            "id", "company", "document_type", "number", "status",
            "branch", "warehouse", "warehouse_dest", "document_date",
            "reason", "notes", "reference", "confirmed_at", "lines",
            "created_at",
        ]
        read_only_fields = ["id", "company", "status", "confirmed_at", "created_at"]


class StockMovementSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            "id", "document", "product", "product_sku", "variant",
            "warehouse", "warehouse_code", "direction", "quantity",
            "unit_cost", "total_cost", "balance_before", "balance_after",
            "reason", "movement_date", "created_at",
        ]
        read_only_fields = fields


class StockTransferLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockTransferLine
        fields = ["id", "product", "variant", "quantity", "unit_cost"]


class StockTransferSerializer(serializers.ModelSerializer):
    lines = StockTransferLineSerializer(many=True, required=False)

    class Meta:
        model = StockTransfer
        extra_kwargs = {"number": {"required": False, "allow_blank": True}}
        fields = [
            "id", "company", "number", "status",
            "warehouse_from", "warehouse_to", "transfer_date",
            "notes", "lines", "created_at",
        ]
        read_only_fields = ["id", "company", "status", "created_at"]


class StockAlertSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)

    class Meta:
        model = StockAlert
        fields = [
            "id", "alert_type", "product", "product_sku", "variant",
            "warehouse", "message", "is_resolved", "created_at",
        ]
        read_only_fields = fields


from apps.inventory.models import StockCount, StockCountLine, ProductLot, SerialNumber

class StockCountLineSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = StockCountLine
        fields = [
            "id", "product", "product_sku", "product_name", "variant",
            "system_quantity", "counted_quantity", "difference",
        ]
        read_only_fields = ["id", "system_quantity", "difference"]


class StockCountSerializer(serializers.ModelSerializer):
    lines = StockCountLineSerializer(many=True, read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = StockCount
        fields = [
            "id", "number", "warehouse", "warehouse_code", "status", "count_date",
            "notes", "approved_at", "approved_by", "lines", "created_at",
        ]
        read_only_fields = ["id", "number", "status", "approved_at", "approved_by"]


class ProductLotSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)

    class Meta:
        model = ProductLot
        fields = [
            "id", "product", "product_sku", "variant", "lot_number",
            "manufactured_at", "expires_at", "warehouse", "quantity", "supplier_ref",
            "is_active", "created_at",
        ]
        read_only_fields = ["id"]


class SerialNumberSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)

    class Meta:
        model = SerialNumber
        fields = [
            "id", "product", "product_sku", "variant", "serial", "warehouse",
            "status", "lot", "is_active", "created_at",
        ]
        read_only_fields = ["id"]
