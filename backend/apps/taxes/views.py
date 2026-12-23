from rest_framework import viewsets
from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from .models import Tax, TaxRate, FiscalCategory, ExemptionRule, WithholdingRule
from .serializers import (
    TaxSerializer, TaxRateSerializer, FiscalCategorySerializer,
    ExemptionRuleSerializer, WithholdingRuleSerializer,
)

class TaxViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = TaxSerializer
    search_fields = ["code", "name"]
    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(Tax.objects.filter(is_active=True))

class TaxRateViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = TaxRateSerializer
    search_fields = ["code", "name"]
    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(TaxRate.objects.filter(is_active=True).select_related("tax"))

class FiscalCategoryViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = FiscalCategorySerializer
    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(FiscalCategory.objects.filter(is_active=True))

class ExemptionRuleViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ExemptionRuleSerializer
    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(ExemptionRule.objects.filter(is_active=True))

class WithholdingRuleViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = WithholdingRuleSerializer
    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(WithholdingRule.objects.filter(is_active=True))
