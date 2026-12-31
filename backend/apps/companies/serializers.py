from rest_framework import serializers
from apps.companies.models import Company, CompanySettings
from apps.branches.models import Branch


class CompanySettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanySettings
        fields = [
            "allow_negative_stock", "cost_method", "require_customer_on_sale",
            "require_cash_session_on_sale", "max_line_discount_percent",
            "default_sales_channel", "fiscal_enabled", "default_tax_rate", "extra",
            "imprenta_name", "imprenta_tax_id", "imprenta_authorization", "control_assignment_date",
        ]


class BranchBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Branch
        fields = ["id", "code", "name", "is_main", "is_active"]


class CompanySerializer(serializers.ModelSerializer):
    settings = CompanySettingsSerializer(read_only=True)
    branches = BranchBriefSerializer(many=True, read_only=True, source="branch_set")

    class Meta:
        model = Company
        fields = [
            "id", "tenant", "code", "legal_name", "trade_name", "tax_id",
            "taxpayer_type", "economic_activity", "address", "state",
            "municipality", "city", "phone", "email",
            "functional_currency", "timezone", "is_active",
            "created_at", "settings", "branches",
        ]
        read_only_fields = ["id", "created_at"]  # tenant escribible en alta (platform)
