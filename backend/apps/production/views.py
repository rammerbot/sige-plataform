from decimal import Decimal
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember
from apps.catalog.views import CompanyScopedMixin
from .models import (
    BillOfMaterials, ProductionOrder, DiningArea, DiningTable, TableOrder,
)
from .serializers import (
    BillOfMaterialsSerializer, ProductionOrderSerializer,
    DiningAreaSerializer, DiningTableSerializer, TableOrderSerializer, TableOrderLineSerializer,
)
from .services import ProductionService, RestaurantService


class BillOfMaterialsViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = BillOfMaterialsSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]
    search_fields = ["code", "name"]

    def get_queryset(self):
        return self.get_company_queryset(
            BillOfMaterials.objects.prefetch_related("lines__component").select_related("product")
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant)


class ProductionOrderViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ProductionOrderSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]
    filterset_fields = ["status", "warehouse"]

    def get_queryset(self):
        return self.get_company_queryset(ProductionOrder.objects.select_related("bom", "warehouse"))

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        from .services import ProductionService
        obj = serializer.save(
            company=company, tenant=company.tenant,
            number=ProductionService._order_number(company),
        )
        return obj

    @action(detail=True, methods=["post"])
    def release(self, request, pk=None):
        order = ProductionService.release(self.get_object())
        return Response(ProductionOrderSerializer(order).data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        try:
            order = ProductionService.complete(self.get_object(), user=request.user)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(ProductionOrderSerializer(order).data)


class DiningAreaViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = DiningAreaSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_queryset(self):
        return self.get_company_queryset(DiningArea.objects.select_related("branch"))

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant)


class DiningTableViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = DiningTableSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]
    filterset_fields = ["area", "status"]

    def get_queryset(self):
        return self.get_company_queryset(DiningTable.objects.select_related("area"))

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant)


class TableOrderViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = TableOrderSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]
    filterset_fields = ["status", "table"]

    def get_queryset(self):
        return self.get_company_queryset(
            TableOrder.objects.prefetch_related("lines__product").select_related("table")
        )

    @action(detail=False, methods=["post"])
    def open(self, request):
        company = getattr(request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        table = DiningTable.objects.get(id=request.data["table_id"], company=company)
        order = RestaurantService.open_table(
            table, waiter=request.user,
            covers=int(request.data.get("covers", 1)),
        )
        return Response(TableOrderSerializer(order).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def add_line(self, request, pk=None):
        order = self.get_object()
        from apps.catalog.models import Product
        product = Product.objects.get(id=request.data["product_id"], company=order.company)
        line = RestaurantService.add_line(
            order, product, request.data.get("quantity", 1),
            unit_price=request.data.get("unit_price"),
            modifiers=request.data.get("modifiers"),
            notes=request.data.get("notes", ""),
        )
        return Response(TableOrderLineSerializer(line).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def bill(self, request, pk=None):
        try:
            order = RestaurantService.bill_order(self.get_object(), user=request.user)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(TableOrderSerializer(order).data)
