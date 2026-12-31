from django.contrib import admin
from apps.subscriptions.models import Plan, PlanFeature, Subscription


# Claves recomendadas (documentación en admin)
KNOWN_FEATURE_KEYS = """
Límites: max_companies, max_branches, max_users, max_warehouses, max_cash_registers, max_fiscal_docs_month
Módulos: feature_pos, feature_api, feature_production, feature_reports
Facturación:
  feature_fiscal_invoicing     — true/false  Facturas fiscales (FACT)
  feature_non_fiscal_ticket    — true/false  Comprobantes TICKET (plan básico)
  feature_credit_debit_notes   — true/false  NC / ND
  feature_digital_emission     — true/false  Proveedor digital (futuro)
Plan básico típico: fiscal=false, ticket=true
Plan profesional: fiscal=true, NC/ND=true
"""


class PlanFeatureInline(admin.TabularInline):
    model = PlanFeature
    extra = 1
    fields = ("key", "value", "description")
    verbose_name = "Característica / límite"
    verbose_name_plural = "Características y límites del plan (incl. facturación)"


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "price_monthly",
        "price_yearly",
        "currency",
        "is_public",
        "is_active",
        "feature_count",
    )
    list_filter = ("is_public", "is_active")
    search_fields = ("code", "name")
    inlines = [PlanFeatureInline]
    readonly_fields = ("feature_keys_help",)
    fieldsets = (
        (None, {"fields": ("code", "name", "description", "sort_order", "is_public")}),
        ("Precios", {"fields": ("price_monthly", "price_yearly", "currency")}),
        (
            "Facturación y features",
            {
                "fields": ("feature_keys_help",),
                "description": "Gestione flags fiscales en el inline inferior (PlanFeature).",
            },
        ),
    )

    @admin.display(description="Features")
    def feature_count(self, obj):
        return obj.features.count()

    @admin.display(description="Claves conocidas")
    def feature_keys_help(self, obj):
        return KNOWN_FEATURE_KEYS


@admin.register(PlanFeature)
class PlanFeatureAdmin(admin.ModelAdmin):
    list_display = ("plan", "key", "value", "description")
    list_filter = ("key", "plan")
    search_fields = ("key", "plan__code", "description")
    raw_id_fields = ("plan",)


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("tenant", "plan", "status", "billing_cycle", "starts_at", "ends_at", "is_active")
    list_filter = ("status", "billing_cycle", "is_active", "plan")
    search_fields = ("tenant__name", "plan__code")
    raw_id_fields = ("tenant", "plan")
    list_select_related = ("tenant", "plan")
