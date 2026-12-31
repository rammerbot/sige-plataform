from rest_framework import serializers
from apps.branches.models import Branch
from apps.warehouses.models import Warehouse


class WarehouseBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Warehouse
        fields = ["id", "code", "name", "warehouse_type", "is_default", "allows_sales", "is_active"]


class BranchSerializer(serializers.ModelSerializer):
    warehouses = WarehouseBriefSerializer(many=True, read_only=True)
    company_name = serializers.CharField(source="company.display_name", read_only=True)

    class Meta:
        model = Branch
        fields = [
            "id", "tenant", "company", "company_name", "code", "name",
            "address", "state", "municipality", "city", "phone",
            "manager_name", "opening_hours", "is_main", "is_active",
            "created_at", "warehouses",
        ]
        read_only_fields = ["id", "tenant", "company", "created_at", "warehouses", "company_name"]
        extra_kwargs = {"code": {"required": True}, "name": {"required": True}}
