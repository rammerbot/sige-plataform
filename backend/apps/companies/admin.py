from django.contrib import admin
from apps.companies.models import Company, CompanySettings


class CompanySettingsInline(admin.StackedInline):
    model = CompanySettings
    can_delete = False


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("legal_name", "trade_name", "tax_id", "tenant", "functional_currency", "is_active")
    list_filter = ("is_active", "functional_currency", "taxpayer_type")
    search_fields = ("legal_name", "trade_name", "tax_id", "code")
    raw_id_fields = ("tenant",)
    inlines = [CompanySettingsInline]
    readonly_fields = ("id", "created_at", "updated_at")
