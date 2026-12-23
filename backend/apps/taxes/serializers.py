from rest_framework import serializers
from .models import Tax, TaxRate, FiscalCategory, ExemptionRule, WithholdingRule

class TaxSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tax
        fields = ("id", "code", "name", "tax_type", "is_compound", "is_active", "company")
        read_only_fields = ("id", "company")

class TaxRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaxRate
        fields = (
            "id", "tax", "code", "name", "rate_percent", "valid_from", "valid_to",
            "is_default", "is_active", "company",
        )
        read_only_fields = ("id", "company")

class FiscalCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = FiscalCategory
        fields = ("id", "code", "name", "default_tax_rate", "is_active", "company")
        read_only_fields = ("id", "company")

class ExemptionRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExemptionRule
        fields = (
            "id", "code", "name", "tax", "scope", "legal_reference",
            "valid_from", "valid_to", "is_active", "company",
        )
        read_only_fields = ("id", "company")

class WithholdingRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = WithholdingRule
        fields = (
            "id", "code", "name", "tax", "rate_percent", "applies_to",
            "valid_from", "valid_to", "is_active", "company",
        )
        read_only_fields = ("id", "company")
