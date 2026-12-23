from datetime import date
from decimal import Decimal
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.inventory.models import (
    StockBalance, StockDocument, StockDocumentLine, StockMovement,
    StockTransfer, StockTransferLine, StockAlert,
)
from apps.inventory.serializers import (
    StockBalanceSerializer, StockDocumentSerializer, StockMovementSerializer,
    StockTransferSerializer, StockAlertSerializer,
)
from apps.inventory.services import InventoryService, InsufficientStockError
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember
from apps.catalog.views import CompanyScopedMixin


class StockBalanceViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = StockBalanceSerializer
    filterset_fields = ["warehouse", "product"]

    def get_queryset(self):
        return self.get_company_queryset(
            StockBalance.objects.select_related("product", "variant", "warehouse")
        )


class StockDocumentViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = StockDocumentSerializer
    filterset_fields = ["document_type", "status", "warehouse"]

    def get_queryset(self):
        return self.get_company_queryset(
            StockDocument.objects.prefetch_related("lines").select_related(
                "warehouse", "branch"
            )
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        lines_data = self.request.data.get("lines", [])
        doc = serializer.save(
            company=company,
            tenant=company.tenant,
            created_by=self.request.user,
        )
        for line in lines_data:
            StockDocumentLine.objects.create(
                tenant=company.tenant,
                company=company,
                document=doc,
                product_id=line["product"],
                variant_id=line.get("variant"),
                quantity=Decimal(str(line["quantity"])),
                unit_cost=Decimal(str(line.get("unit_cost", "0"))),
                notes=line.get("notes", ""),
            )

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        doc = self.get_object()
        try:
            InventoryService.apply_document(doc, user=request.user)
        except InsufficientStockError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except ValidationError as e:
            return Response({"detail": e.messages if hasattr(e, "messages") else str(e)}, status=400)
        doc.refresh_from_db()
        return Response(StockDocumentSerializer(doc).data)


class StockMovementViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    """Kardex – solo lectura (movimientos confirmados no se borran)."""
    serializer_class = StockMovementSerializer
    filterset_fields = ["product", "warehouse", "direction", "document"]

    def get_queryset(self):
        return self.get_company_queryset(
            StockMovement.objects.select_related("product", "warehouse", "document")
        )


class StockTransferViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = StockTransferSerializer

    def get_queryset(self):
        return self.get_company_queryset(
            StockTransfer.objects.prefetch_related("lines").select_related(
                "warehouse_from", "warehouse_to"
            )
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        lines_data = self.request.data.get("lines", [])
        transfer = serializer.save(
            company=company,
            tenant=company.tenant,
            created_by=self.request.user,
        )
        for line in lines_data:
            StockTransferLine.objects.create(
                tenant=company.tenant,
                company=company,
                transfer=transfer,
                product_id=line["product"],
                variant_id=line.get("variant"),
                quantity=Decimal(str(line["quantity"])),
                unit_cost=Decimal(str(line.get("unit_cost", "0"))),
            )

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        transfer = self.get_object()
        try:
            InventoryService.confirm_transfer(transfer, user=request.user)
        except (InsufficientStockError, ValidationError) as e:
            msg = e.messages if hasattr(e, "messages") else str(e)
            return Response({"detail": msg}, status=status.HTTP_400_BAD_REQUEST)
        transfer.refresh_from_db()
        return Response(StockTransferSerializer(transfer).data)


class StockAlertViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = StockAlertSerializer
    filterset_fields = ["alert_type", "is_resolved", "warehouse"]

    def get_queryset(self):
        return self.get_company_queryset(
            StockAlert.objects.filter(is_active=True).select_related("product", "warehouse")
        )
