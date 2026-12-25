from rest_framework import serializers
from apps.warehouses.models import Warehouse


class WarehouseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Warehouse
        fields = (
            "id", "code", "name", "branch", "warehouse_type",
            "is_default", "is_active", "company",
        )
        read_only_fields = ("id", "company")
