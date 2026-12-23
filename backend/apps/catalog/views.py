from rest_framework import viewsets, status
from rest_framework.response import Response
from apps.catalog.models import (
    Category, Brand, UnitOfMeasure, Product, ProductVariant,
    SalesChannel, PriceList, ProductPrice,
)
from apps.catalog.serializers import (
    CategorySerializer, BrandSerializer, UnitOfMeasureSerializer,
    ProductSerializer, ProductVariantSerializer,
    SalesChannelSerializer, PriceListSerializer, ProductPriceSerializer,
)
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember
from apps.core.tenant_resolve import resolve_tenant_context


class CompanyScopedMixin:
    """Filtra por empresa del contexto o membresías del usuario (RB-001)."""

    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_company_queryset(self, qs):
        resolve_tenant_context(self.request)
        user = self.request.user
        company = getattr(self.request, "company", None)
        if company:
            return qs.filter(company=company)
        if getattr(user, "is_platform_admin", False):
            tenant = getattr(self.request, "tenant", None)
            return qs.filter(tenant=tenant) if tenant else qs
        from django.db.models import Q
        memberships = user.memberships.filter(is_active=True)
        company_ids = list(
            memberships.exclude(company__isnull=True).values_list("company_id", flat=True)
        )
        tenant_ids = list(
            memberships.filter(company__isnull=True).values_list("tenant_id", flat=True)
        )
        return qs.filter(Q(company_id__in=company_ids) | Q(tenant_id__in=tenant_ids))

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"company": "Se requiere cabecera X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant, created_by=self.request.user)


class CategoryViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    search_fields = ["name", "code"]

    def get_queryset(self):
        return self.get_company_queryset(
            Category.objects.filter(is_active=True).select_related("parent")
        )


class BrandViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = BrandSerializer
    search_fields = ["name"]

    def get_queryset(self):
        return self.get_company_queryset(Brand.objects.filter(is_active=True))


class UnitOfMeasureViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = UnitOfMeasureSerializer
    search_fields = ["code", "name"]

    def get_queryset(self):
        return self.get_company_queryset(UnitOfMeasure.objects.filter(is_active=True))


class ProductViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ProductSerializer
    search_fields = ["sku", "name", "barcode"]
    filterset_fields = ["product_type", "category", "brand"]

    def get_queryset(self):
        return self.get_company_queryset(
            Product.objects.filter(is_active=True)
            .select_related("category", "brand", "unit")
            .prefetch_related("variants")
        )


class ProductVariantViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ProductVariantSerializer
    search_fields = ["sku", "name", "barcode"]

    def get_queryset(self):
        return self.get_company_queryset(
            ProductVariant.objects.filter(is_active=True).select_related("product")
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"company": "Se requiere cabecera X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant, created_by=self.request.user)


class SalesChannelViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SalesChannelSerializer

    def get_queryset(self):
        return self.get_company_queryset(SalesChannel.objects.filter(is_active=True))


class PriceListViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = PriceListSerializer

    def get_queryset(self):
        return self.get_company_queryset(PriceList.objects.filter(is_active=True))


class ProductPriceViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ProductPriceSerializer

    def get_queryset(self):
        return self.get_company_queryset(
            ProductPrice.objects.select_related("product", "variant", "price_list", "channel")
        )
