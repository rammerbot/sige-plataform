from rest_framework import serializers
from apps.pos.models import POSTerminal, POSSession, POSTicket, POSTicketLine


class POSTerminalSerializer(serializers.ModelSerializer):
    class Meta:
        model = POSTerminal
        fields = ["id", "code", "name", "branch", "warehouse", "cash_register", "is_open", "is_active"]
        read_only_fields = ["id", "is_open"]


class POSSessionSerializer(serializers.ModelSerializer):
    terminal_code = serializers.CharField(source="terminal.code", read_only=True)

    class Meta:
        model = POSSession
        fields = [
            "id", "terminal", "terminal_code", "cashier", "status", "opened_at", "closed_at",
            "opening_float", "closing_amount", "expected_amount", "difference", "notes",
        ]
        read_only_fields = ["id", "status", "opened_at", "closed_at", "expected_amount", "difference"]


class POSTicketLineSerializer(serializers.ModelSerializer):
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = POSTicketLine
        fields = ["id", "product", "product_sku", "product_name", "quantity", "unit_price", "line_total"]


class POSTicketSerializer(serializers.ModelSerializer):
    lines = POSTicketLineSerializer(many=True, read_only=True)

    class Meta:
        model = POSTicket
        fields = [
            "id", "session", "number", "status", "sale", "customer",
            "subtotal", "tax_total", "total", "notes", "lines", "created_at",
        ]
        read_only_fields = ["id", "number", "status", "sale", "subtotal", "tax_total", "total"]
