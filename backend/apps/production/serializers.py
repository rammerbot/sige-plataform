from rest_framework import serializers
from .models import (
    BillOfMaterials, BOMLine, ProductionOrder,
    DiningArea, DiningTable, TableOrder, TableOrderLine,
)


class BOMLineSerializer(serializers.ModelSerializer):
    component_sku = serializers.CharField(source="component.sku", read_only=True)

    class Meta:
        model = BOMLine
        fields = ["id", "component", "component_sku", "quantity", "waste_percent", "notes"]


class BillOfMaterialsSerializer(serializers.ModelSerializer):
    lines = BOMLineSerializer(many=True, required=False)
    product_sku = serializers.CharField(source="product.sku", read_only=True)

    class Meta:
        model = BillOfMaterials
        fields = [
            "id", "product", "product_sku", "code", "name", "version",
            "output_quantity", "notes", "is_default", "lines", "is_active",
        ]
        read_only_fields = ["id"]

    def create(self, validated):
        lines = validated.pop("lines", [])
        bom = BillOfMaterials.objects.create(**validated)
        for line in lines:
            BOMLine.objects.create(
                tenant=bom.tenant, company=bom.company, bom=bom, **line
            )
        return bom


class ProductionOrderSerializer(serializers.ModelSerializer):
    bom_code = serializers.CharField(source="bom.code", read_only=True)

    class Meta:
        model = ProductionOrder
        fields = [
            "id", "number", "bom", "bom_code", "warehouse", "quantity",
            "status", "planned_date", "completed_at", "notes", "created_at",
        ]
        read_only_fields = ["id", "number", "status", "completed_at"]


class DiningAreaSerializer(serializers.ModelSerializer):
    class Meta:
        model = DiningArea
        fields = ["id", "branch", "code", "name", "is_active"]


class DiningTableSerializer(serializers.ModelSerializer):
    area_name = serializers.CharField(source="area.name", read_only=True)

    class Meta:
        model = DiningTable
        fields = ["id", "area", "area_name", "code", "name", "seats", "status", "is_active"]


class TableOrderLineSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = TableOrderLine
        fields = [
            "id", "product", "product_name", "quantity", "unit_price",
            "line_total", "prep_status", "modifiers", "notes",
        ]


class TableOrderSerializer(serializers.ModelSerializer):
    lines = TableOrderLineSerializer(many=True, read_only=True)
    table_code = serializers.CharField(source="table.code", read_only=True)

    class Meta:
        model = TableOrder
        fields = [
            "id", "table", "table_code", "number", "status", "waiter", "customer",
            "sale", "covers", "notes", "service_charge", "lines", "created_at",
        ]
        read_only_fields = ["id", "number", "status", "sale"]
