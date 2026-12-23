from django.contrib import admin
from .models import (
    DocumentSeries, DocumentTemplate, EmissionProvider,
    FiscalDocument, FiscalDocumentLine, FiscalDocumentEvent,
)

@admin.register(DocumentSeries)
class DocumentSeriesAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "document_type", "prefix", "next_number", "is_fiscal", "company")

@admin.register(DocumentTemplate)
class DocumentTemplateAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "document_type", "is_default", "company")

@admin.register(EmissionProvider)
class EmissionProviderAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "provider_type", "is_default", "company")

class LineInline(admin.TabularInline):
    model = FiscalDocumentLine
    extra = 0
    readonly_fields = ("taxable_base", "tax_amount", "line_total")

class EventInline(admin.TabularInline):
    model = FiscalDocumentEvent
    extra = 0
    readonly_fields = ("event_type", "message", "created_at", "user")

@admin.register(FiscalDocument)
class FiscalDocumentAdmin(admin.ModelAdmin):
    list_display = ("number", "document_type", "status", "customer_name", "total", "issued_at", "company")
    list_filter = ("document_type", "status")
    search_fields = ("number", "control_number", "customer_tax_id")
    readonly_fields = ("number", "control_number", "status", "issued_at", "issued_payload", "subtotal", "tax_total", "total")
    inlines = [LineInline, EventInline]
