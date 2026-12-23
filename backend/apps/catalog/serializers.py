from rest_framework import serializers
from apps.catalog.models import (
    Category, Brand, UnitOfMeasure, Product, ProductVariant,
    SalesChannel, PriceList, ProductPrice,
)


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = [
            "id", "tenant", "company", "parent", "code", "name",
            "description", "sort_order", "is_active", "created_at",
        ]
        read_only_fields = ["id", "tenant", "company", "created_at"]


class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ["id", "tenant", "company", "name", "description", "is_active", "created_at"]
        read_only_fields = ["id", "tenant", "company", "created_at"]


class UnitOfMeasureSerializer(serializers.ModelSerializer):
    class Meta:
        model = UnitOfMeasure
        fields = [
            "id", "tenant", "company", "code", "name", "symbol",
            "is_base", "is_active", "created_at",
        ]
        read_only_fields = ["id", "tenant", "company", "created_at"]


class ProductVariantSerializer(serializers.ModelSerializer):
    effective_cost = serializers.SerializerMethodField()
    effective_sale_price = serializers.SerializerMethodField()

    class Meta:
        model = ProductVariant
        fields = [
            "id", "product", "sku", "barcode", "name", "attributes",
            "cost", "sale_price", "effective_cost", "effective_sale_price",
            "is_active", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def get_effective_cost(self, obj):
        return obj.effective_cost()

    def get_effective_sale_price(self, obj):
        return obj.effective_sale_price()


class ProductSerializer(serializers.ModelSerializer):
    variants = ProductVariantSerializer(many=True, read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)
    brand_name = serializers.CharField(source="brand.name", read_only=True, default=None)
    unit_code = serializers.CharField(source="unit.code", read_only=True)

    class Meta:
        model = Product
        fields = [
            "id", "tenant", "company", "sku", "barcode", "name", "description",
            "product_type", "category", "category_name", "brand", "brand_name",
            "model_name", "unit", "unit_code",
            "cost", "sale_price", "tax_rate",
            "track_inventory", "min_stock", "max_stock", "safety_stock",
            "track_lots", "track_serials", "track_expiry",
            "is_active", "created_at", "variants",
        ]
        read_only_fields = ["id", "tenant", "company", "created_at"]


class SalesChannelSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalesChannel
        fields = ["id", "tenant", "company", "code", "name", "description", "is_active"]
        read_only_fields = ["id", "tenant", "company"]


class PriceListSerializer(serializers.ModelSerializer):
    class Meta:
        model = PriceList
        fields = [
            "id", "tenant", "company", "code", "name", "currency",
            "is_default", "valid_from", "valid_to", "is_active",
        ]
        read_only_fields = ["id", "tenant", "company"]


class ProductPriceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductPrice
        fields = [
            "id", "tenant", "company", "product", "variant",
            "price_list", "channel", "price", "min_quantity",
        ]
        read_only_fields = ["id", "tenant", "company"]
