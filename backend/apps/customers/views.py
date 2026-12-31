from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from .models import Customer, CustomerTag, CustomerInteraction
from .serializers import CustomerSerializer, CustomerTagSerializer, CustomerInteractionSerializer


class CustomerViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = CustomerSerializer
    search_fields = ["code", "full_name", "legal_name", "trade_name", "tax_id", "email"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(
            Customer.objects.filter(is_active=True).prefetch_related("contacts")
        )

    def perform_create(self, serializer):
        import uuid
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        code = serializer.validated_data.get("code") or f"CLI-{uuid.uuid4().hex[:8].upper()}"
        # display_name property may exist on model - if not, ignore
        serializer.save(
            company=company,
            tenant=company.tenant,
            code=code,
            created_by=self.request.user,
        )


class CustomerTagViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = CustomerTagSerializer

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(CustomerTag.objects.all())


class CustomerInteractionViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = CustomerInteractionSerializer

    def get_queryset(self):
        resolve_tenant_context(self.request)
        qs = CustomerInteraction.objects.select_related("customer")
        customer_id = self.request.query_params.get("customer")
        if customer_id:
            qs = qs.filter(customer_id=customer_id)
        return self.get_company_queryset(qs)

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(
            company=company,
            tenant=company.tenant,
            created_by=self.request.user,
        )
