from django.contrib import admin
from .models import Tax, TaxRate, FiscalCategory, ExemptionRule, WithholdingRule

@admin.register(Tax)
class TaxAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "tax_type", "company", "is_active")

@admin.register(TaxRate)
class TaxRateAdmin(admin.ModelAdmin):
    list_display = ("code", "tax", "rate_percent", "valid_from", "valid_to", "is_default", "company")
    list_filter = ("is_default",)

@admin.register(FiscalCategory)
class FiscalCategoryAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "default_tax_rate", "company")

@admin.register(ExemptionRule)
class ExemptionRuleAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "tax", "scope", "valid_from", "valid_to")

@admin.register(WithholdingRule)
class WithholdingRuleAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "tax", "rate_percent", "applies_to")
