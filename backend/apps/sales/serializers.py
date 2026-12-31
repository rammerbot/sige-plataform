from apps.catalog.models import SalesChannel
from rest_framework import serializers
from .models import (
    PaymentMethod, SalesOrder, SalesOrderLine,
    Sale, SaleLine, SalePayment, SalesReturn, SalesReturnLine,
    CommissionRule, CommissionEntry,
)


class SalesChannelSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalesChannel
        fields = ("id", "code", "name", "description", "is_active", "company")
        read_only_fields = ("id", "company")


class PaymentMethodSerializer(serializers.ModelSerializer):
    financial_account_name = serializers.CharField(
        source="financial_account.name", read_only=True, default=None
    )
    method_type_display = serializers.CharField(
        source="get_method_type_display", read_only=True
    )

    class Meta:
        model = PaymentMethod
        fields = (
            "id",
            "code",
            "name",
            "method_type",
            "method_type_display",
            "currency",
            "requires_reference",
            "financial_account",
            "financial_account_name",
            "description",
            "sort_order",
            "is_default",
            "is_active",
            "company",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "company", "created_at", "updated_at", "method_type_display", "financial_account_name")


class SalesOrderLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalesOrderLine
        fields = (
            "id", "product", "variant", "description", "quantity", "unit_price",
            "discount_percent", "tax_rate", "line_subtotal", "line_total", "quantity_fulfilled",
        )
        read_only_fields = ("id", "line_subtotal", "line_total", "quantity_fulfilled")


class SalesOrderSerializer(serializers.ModelSerializer):
    lines = SalesOrderLineSerializer(many=True, required=False)

    class Meta:
        model = SalesOrder
        fields = (
            "id", "number", "status", "branch", "warehouse", "customer", "channel",
            "seller", "currency", "notes", "subtotal", "discount_total", "tax_total",
            "total", "confirmed_at", "lines", "company", "created_at",
        )
        read_only_fields = (
            "id", "status", "subtotal", "discount_total", "tax_total", "total",
            "confirmed_at", "company", "created_at",
        )



class SaleLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = SaleLine
        fields = (
            "id", "product", "variant", "description", "quantity", "unit_price",
            "unit_cost", "discount_percent", "tax_rate", "line_subtotal", "line_total",
            "quantity_returned",
        )
        read_only_fields = ("id", "line_subtotal", "line_total", "quantity_returned")


class SalePaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalePayment
        fields = (
            "id", "payment_method", "amount", "currency", "reference", "change_amount", "created_at",
        )
        read_only_fields = ("id", "created_at")


class SaleSerializer(serializers.ModelSerializer):
    lines = SaleLineSerializer(many=True, required=False)
    payments = SalePaymentSerializer(many=True, read_only=True)
    company_name = serializers.SerializerMethodField()
    company_tax_id = serializers.SerializerMethodField()
    company_address = serializers.SerializerMethodField()
    customer_name = serializers.SerializerMethodField()
    customer_tax_id = serializers.SerializerMethodField()
    control_number = serializers.SerializerMethodField()
    imprenta_name = serializers.SerializerMethodField()
    imprenta_tax_id = serializers.SerializerMethodField()
    control_from = serializers.SerializerMethodField()
    control_to = serializers.SerializerMethodField()

    class Meta:
        model = Sale
        fields = (
            "id", "number", "status", "payment_status", "branch", "warehouse", "customer",
            "channel", "order", "seller", "currency", "exchange_rate", "cash_session",
            "notes", "void_reason",
            "subtotal", "discount_total", "tax_total", "total", "amount_paid", "amount_due",
            "confirmed_at", "voided_at", "lines", "payments", "company", "created_at",
            "company_name", "company_tax_id", "company_address",
            "customer_name", "customer_tax_id",
            "control_number", "imprenta_name", "imprenta_tax_id", "control_from", "control_to",
        )
        read_only_fields = (
            "id", "status", "payment_status", "subtotal", "discount_total", "tax_total",
            "total", "amount_paid", "amount_due", "confirmed_at", "voided_at",
            "void_reason", "company", "created_at",
        )
        extra_kwargs = {
            "number": {"required": False, "allow_blank": True},
            "notes": {"required": False, "allow_blank": True},
            "currency": {"required": False},
            "customer": {"required": False, "allow_null": True},
            "channel": {"required": False, "allow_null": True},
            "cash_session": {"required": False, "allow_null": True},
            "warehouse": {"required": False, "allow_null": True},
            "branch": {"required": False, "allow_null": True},
        }

    def get_company_name(self, obj):
        return getattr(obj.company, "legal_name", None) or getattr(obj.company, "trade_name", "")

    def get_company_tax_id(self, obj):
        return getattr(obj.company, "tax_id", "")

    def get_company_address(self, obj):
        return getattr(obj.company, "address", "")

    def get_customer_name(self, obj):
        if obj.customer:
            return getattr(obj.customer, "legal_name", None) or getattr(obj.customer, "name", "")
        return "Consumidor final"

    def get_customer_tax_id(self, obj):
        if obj.customer:
            return getattr(obj.customer, "tax_id", "")
        return ""

    def get_control_number(self, obj):
        fd = obj.fiscal_documents.filter(status__in=["issued", "accepted"]).first()
        return getattr(fd, "control_number", None) if fd else None

    def get_imprenta_name(self, obj):
        settings = getattr(obj.company, "settings", None)
        return getattr(settings, "imprenta_name", "") if settings else ""

    def get_imprenta_tax_id(self, obj):
        settings = getattr(obj.company, "settings", None)
        return getattr(settings, "imprenta_tax_id", "") if settings else ""

    def get_control_from(self, obj):
        fd = obj.fiscal_documents.filter(status__in=["issued", "accepted"]).first()
        if fd and fd.series:
            return fd.series.control_number_from
        return None

    def get_control_to(self, obj):
        fd = obj.fiscal_documents.filter(status__in=["issued", "accepted"]).first()
        if fd and fd.series:
            return fd.series.control_number_to
        return None

    def to_internal_value(self, data):
        if hasattr(data, "copy"):
            data = data.copy()
        else:
            data = dict(data)
        if data.get("customer") in ("", None, "null"):
            data.pop("customer", None)
        return super().to_internal_value(data)

    def create(self, validated_data):
        lines = validated_data.pop("lines", [])
        if validated_data.get("customer") in ("", None):
            validated_data.pop("customer", None)
        sale = Sale.objects.create(**validated_data)
        for ln in lines:
            SaleLine.objects.create(
                sale=sale, company=sale.company, tenant=sale.tenant, **ln
            )
        return sale




class SalesReturnLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalesReturnLine
        fields = (
            "id", "sale_line", "product", "variant", "quantity",
            "unit_price", "line_total", "condition",
        )
        read_only_fields = ("id", "line_total")


class SalesReturnSerializer(serializers.ModelSerializer):
    lines = SalesReturnLineSerializer(many=True, required=False)

    class Meta:
        model = SalesReturn
        fields = (
            "id", "number", "status", "sale", "warehouse", "resolution", "reason",
            "restock", "total", "confirmed_at", "lines", "company", "created_at",
        )
        read_only_fields = ("id", "status", "total", "confirmed_at", "company", "created_at")
        extra_kwargs = {"number": {"required": False, "allow_blank": True}}

    def create(self, validated_data):
        lines = validated_data.pop("lines", [])
        ret = SalesReturn.objects.create(**validated_data)
        for ln in lines:
            SalesReturnLine.objects.create(
                sales_return=ret, company=ret.company, tenant=ret.tenant, **ln
            )
        return ret


class CommissionRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommissionRule
        fields = ("id", "name", "percent", "seller", "channel", "company", "is_active", "created_at")
        read_only_fields = ("id", "company", "created_at")


class CommissionEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = CommissionEntry
        fields = ("id", "sale", "seller", "rule", "base_amount", "percent", "amount", "created_at")
        read_only_fields = fields
