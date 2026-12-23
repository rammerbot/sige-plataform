from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from .models import Currency, ExchangeRate
from .serializers import CurrencySerializer, ExchangeRateSerializer

class CurrencyViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CurrencySerializer
    permission_classes = [IsAuthenticated]
    queryset = Currency.objects.filter(is_active=True)

class ExchangeRateViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ExchangeRateSerializer
    search_fields = ["base_currency", "quote_currency"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(ExchangeRate.objects.filter(is_active=True))
