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
    class Meta:
        model = PaymentMethod
        fields = (
            "id", "code", "name", "method_type", "currency",
            "requires_reference", "is_active", "company",
        )
        read_only_fields = ("id", "company")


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

    def create(self, validated_data):
        lines = validated_data.pop("lines", [])
        order = SalesOrder.objects.create(**validated_data)
        for ln in lines:
            SalesOrderLine.objects.create(
                order=order, company=order.company, tenant=order.tenant, **ln
            )
        return order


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

    class Meta:
        model = Sale
        fields = (
            "id", "number", "status", "payment_status", "branch", "warehouse", "customer",
            "channel", "order", "seller", "currency", "exchange_rate", "cash_session",
            "notes", "void_reason",
            "subtotal", "discount_total", "tax_total", "total", "amount_paid", "amount_due",
            "confirmed_at", "voided_at", "lines", "payments", "company", "created_at",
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
        }

    def create(self, validated_data):
        lines = validated_data.pop("lines", [])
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
        fields = ("id", "name", "percent", "seller", "channel", "is_active", "company")
        read_only_fields = ("id", "company")


class CommissionEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = CommissionEntry
        fields = ("id", "sale", "seller", "rule", "base_amount", "percent", "amount", "created_at")
        read_only_fields = fields
