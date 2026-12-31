from rest_framework import viewsets, status
from rest_framework.decorators import action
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




class SoftDeleteDestroyMixin:
    """DELETE → soft-delete (is_active=False). Evita ProtectedError y conserva historial."""

    def perform_destroy(self, instance):
        from django.db.models.deletion import ProtectedError
        from rest_framework.exceptions import ValidationError

        user = getattr(self.request, "user", None)
        if hasattr(instance, "soft_delete"):
            try:
                instance.soft_delete(user=user)
                return
            except ProtectedError as e:
                raise ValidationError(
                    "No se puede desactivar: hay registros que dependen de este elemento. "
                    f"Detalle: {e}"
                )
        # Fallback: intentar soft manual o error claro
        try:
            if hasattr(instance, "is_active"):
                instance.is_active = False
                if hasattr(instance, "deleted_at"):
                    from django.utils import timezone
                    instance.deleted_at = timezone.now()
                instance.save()
                return
            instance.delete()
        except ProtectedError:
            raise ValidationError(
                "No se puede eliminar porque está en uso por otros registros "
                "(por ejemplo, productos que usan esta unidad o categoría)."
            )



class ActiveFilterMixin:
    """Lista activos por defecto; ``?active_only=0`` incluye desactivados."""

    def filter_active(self, qs):
        active_only = self.request.query_params.get("active_only", "1")
        if str(active_only).lower() in ("0", "false", "no", "all"):
            return qs  # todos
        return qs.filter(is_active=True)


class RestoreMixin:
    """POST /{id}/restore/ reactiva un registro soft-deleted."""

    @action(detail=True, methods=["post"], url_path="restore")
    def restore(self, request, pk=None):
        from rest_framework.response import Response
        from rest_framework.exceptions import NotFound

        model = self.serializer_class.Meta.model
        company = getattr(request, "company", None)
        base = model.objects.all()
        if company is not None and hasattr(model, "company"):
            base = base.filter(company=company)
        try:
            instance = base.get(pk=pk)
        except model.DoesNotExist as exc:
            raise NotFound() from exc
        if hasattr(instance, "restore"):
            instance.restore(user=getattr(request, "user", None))
        else:
            instance.is_active = True
            if hasattr(instance, "deleted_at"):
                instance.deleted_at = None
            instance.save()
        return Response(self.get_serializer(instance).data)



class CatalogPermissionMixin:
    """
    Lectura: catalog.view o catalog.manage
    Escritura: catalog.manage
    """
    def get_required_permissions(self):
        write = self.action in ("create", "update", "partial_update", "destroy")
        if write:
            return ["catalog.manage"]
        return ["catalog.view", "catalog.manage"]  # any of — handled below

    def check_permissions(self, request):
        from rest_framework.exceptions import PermissionDenied
        super().check_permissions(request)
        user = request.user
        if getattr(user, "is_platform_admin", False) or getattr(user, "is_superuser", False):
            return
        from apps.permissions.enforcement import _load_permission_codes
        codes = set(getattr(request, "permission_codes", []) or [])
        if not codes:
            codes = _load_permission_codes(user, request)
        if "*" in codes:
            return
        write = getattr(self, "action", None) in ("create", "update", "partial_update", "destroy")
        need = ["catalog.manage"] if write else ["catalog.view", "catalog.manage"]
        if not any(c in codes for c in need):
            raise PermissionDenied(
                detail="Permiso de catálogo insuficiente (se requiere %s)."
                % ("catalog.manage" if write else "catalog.view o catalog.manage")
            )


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


class CategoryViewSet(RestoreMixin, ActiveFilterMixin, SoftDeleteDestroyMixin, CatalogPermissionMixin, CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    search_fields = ["name", "code"]

    def get_queryset(self):
        qs = Category.objects.select_related("parent").all()
        # restore/retrieve: no filtrar activos aquí; ActiveFilterMixin en list
        if getattr(self, "action", None) in ("list", None):
            qs = self.filter_active(qs)
        return self.get_company_queryset(qs)


class BrandViewSet(RestoreMixin, ActiveFilterMixin, SoftDeleteDestroyMixin, CatalogPermissionMixin, CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = BrandSerializer
    search_fields = ["name"]

    def get_queryset(self):
        qs = Brand.objects.all()
        if getattr(self, "action", None) in ("list", None):
            qs = self.filter_active(qs)
        return self.get_company_queryset(qs)


class UnitOfMeasureViewSet(RestoreMixin, ActiveFilterMixin, SoftDeleteDestroyMixin, CatalogPermissionMixin, CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = UnitOfMeasureSerializer
    search_fields = ["code", "name"]

    def get_queryset(self):
        qs = UnitOfMeasure.objects.all()
        if getattr(self, "action", None) in ("list", None):
            qs = self.filter_active(qs)
        return self.get_company_queryset(qs)


class ProductViewSet(RestoreMixin, ActiveFilterMixin, SoftDeleteDestroyMixin, CatalogPermissionMixin, CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ProductSerializer
    search_fields = ["sku", "name", "barcode"]
    filterset_fields = ["product_type", "category", "brand"]

    def get_queryset(self):
        qs = (
            Product.objects.select_related("category", "brand", "unit")
            .prefetch_related("variants")
            .all()
        )
        if getattr(self, "action", None) in ("list", None):
            qs = self.filter_active(qs)
        return self.get_company_queryset(qs)


class ProductVariantViewSet(SoftDeleteDestroyMixin, CatalogPermissionMixin, CompanyScopedMixin, viewsets.ModelViewSet):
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


class SalesChannelViewSet(SoftDeleteDestroyMixin, CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SalesChannelSerializer

    def get_queryset(self):
        return self.get_company_queryset(SalesChannel.objects.filter(is_active=True))


class PriceListViewSet(SoftDeleteDestroyMixin, CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = PriceListSerializer

    def get_queryset(self):
        return self.get_company_queryset(PriceList.objects.filter(is_active=True))


class ProductPriceViewSet(CatalogPermissionMixin, CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ProductPriceSerializer

    def get_queryset(self):
        return self.get_company_queryset(
            ProductPrice.objects.select_related("product", "variant", "price_list", "channel")
        )
