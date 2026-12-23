from rest_framework import serializers
from apps.suppliers.models import Supplier, SupplierContact, SupplierProduct


class SupplierContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupplierContact
        fields = ["id", "name", "role", "phone", "email", "is_primary"]


class SupplierSerializer(serializers.ModelSerializer):
    contacts = SupplierContactSerializer(many=True, read_only=True)

    class Meta:
        model = Supplier
        fields = [
            "id", "tenant", "company", "code", "legal_name", "trade_name", "tax_id",
            "phone", "email", "address", "city", "state",
            "payment_terms", "credit_days", "currency",
            "bank_name", "bank_account", "notes", "is_active", "created_at", "contacts",
        ]
        read_only_fields = ["id", "tenant", "company", "created_at"]


class SupplierProductSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = SupplierProduct
        fields = [
            "id", "supplier", "product", "product_sku", "product_name",
            "supplier_sku", "last_cost", "currency", "lead_time_days",
        ]
        read_only_fields = ["id"]
