from rest_framework import viewsets
from apps.suppliers.models import Supplier, SupplierProduct
from apps.suppliers.serializers import SupplierSerializer, SupplierProductSerializer
from apps.catalog.views import CompanyScopedMixin


class SupplierViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SupplierSerializer
    search_fields = ["code", "legal_name", "trade_name", "tax_id"]

    def get_queryset(self):
        return self.get_company_queryset(
            Supplier.objects.filter(is_active=True).prefetch_related("contacts")
        )


class SupplierProductViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SupplierProductSerializer

    def get_queryset(self):
        return self.get_company_queryset(
            SupplierProduct.objects.select_related("product", "supplier")
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant, created_by=self.request.user)
