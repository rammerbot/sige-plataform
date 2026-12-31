from rest_framework import serializers
from .models import (
    DocumentSeries, DocumentTemplate, EmissionProvider,
    FiscalDocument, FiscalDocumentLine, FiscalDocumentEvent,
)

class DocumentSeriesSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentSeries
        fields = (
            "id", "code", "name", "document_type", "prefix", "next_number", "padding",
            "is_fiscal", "control_number_next", "branch", "is_active", "company",
        )
        read_only_fields = ("id", "next_number", "control_number_next", "company")

class DocumentTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentTemplate
        fields = ("id", "code", "name", "document_type", "body_html", "is_default", "is_active", "company")
        read_only_fields = ("id", "company")

class EmissionProviderSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmissionProvider
        fields = ("id", "code", "name", "provider_type", "config", "is_default", "is_active", "company")
        read_only_fields = ("id", "company")

class FiscalDocumentLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = FiscalDocumentLine
        fields = (
            "id", "product", "description", "quantity", "unit_price", "discount_percent",
            "tax_rate", "tax_rate_percent", "taxable_base", "tax_amount", "line_total", "sort_order",
        )
        read_only_fields = ("id", "taxable_base", "tax_amount", "line_total")

class FiscalDocumentEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = FiscalDocumentEvent
        fields = ("id", "event_type", "message", "payload", "user", "created_at")
        read_only_fields = fields

class FiscalDocumentSerializer(serializers.ModelSerializer):
    lines = FiscalDocumentLineSerializer(many=True, required=False)
    events = FiscalDocumentEventSerializer(many=True, read_only=True)

    class Meta:
        model = FiscalDocument
        fields = (
            "id", "series", "document_type", "number", "control_number", "status",
            "branch", "customer", "issuer_tax_id", "issuer_name", "issuer_address",
            "customer_tax_id", "customer_name", "customer_address",
            "sale", "related_document", "issued_at", "issued_by",
            "emission_provider", "template", "currency", "exchange_rate", "amount_functional",
            "subtotal", "discount_total", "taxable_base", "tax_total", "total",
            "notes", "contingency_reason", "issued_payload", "lines", "events",
            "company", "created_at",
        )
        read_only_fields = (
            "id", "number", "control_number", "status", "issued_at", "issued_by",
            "subtotal", "discount_total", "taxable_base", "tax_total", "total",
            "amount_functional", "issued_payload", "content_hash", "company", "created_at",
        )

    def create(self, validated_data):
        lines = validated_data.pop("lines", [])
        doc = FiscalDocument.objects.create(**validated_data)
        for i, ln in enumerate(lines):
            FiscalDocumentLine.objects.create(
                document=doc, company=doc.company, tenant=doc.tenant, sort_order=i, **ln
            )
        from .services import InvoicingService
        InvoicingService._recalc_document(doc)
        return doc
