from django.contrib import admin
from apps.subscriptions.models import Plan, PlanFeature, Subscription


class PlanFeatureInline(admin.TabularInline):
    model = PlanFeature
    extra = 1


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "price_monthly", "price_yearly", "currency", "is_public", "is_active")
    list_filter = ("is_public", "is_active")
    search_fields = ("code", "name")
    inlines = [PlanFeatureInline]


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("tenant", "plan", "status", "billing_cycle", "starts_at", "ends_at", "is_active")
    list_filter = ("status", "billing_cycle", "is_active")
    search_fields = ("tenant__name", "plan__code")
    raw_id_fields = ("tenant", "plan")
