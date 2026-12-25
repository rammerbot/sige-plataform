from datetime import date
from decimal import Decimal
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.inventory.models import (
    StockBalance, StockDocument, StockDocumentLine, StockMovement,
    StockTransfer, StockTransferLine, StockAlert,
    StockCount, StockCountLine, ProductLot, SerialNumber,
)
from apps.inventory.serializers import (
    StockBalanceSerializer, StockDocumentSerializer, StockMovementSerializer,
    StockTransferSerializer, StockAlertSerializer,
    StockCountSerializer, ProductLotSerializer, SerialNumberSerializer,
)
from apps.inventory.services import InventoryService, InsufficientStockError, PhysicalCountService, AlertService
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
        import uuid
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        lines_data = self.request.data.get("lines", [])
        number = serializer.validated_data.get("number") or f"TR-{uuid.uuid4().hex[:10].upper()}"
        transfer = serializer.save(
            company=company,
            tenant=company.tenant,
            number=number,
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



class StockCountViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = StockCountSerializer
    filterset_fields = ["status", "warehouse"]

    def get_queryset(self):
        return self.get_company_queryset(
            StockCount.objects.prefetch_related("lines__product").select_related("warehouse")
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        warehouse_id = self.request.data.get("warehouse")
        from apps.warehouses.models import Warehouse
        warehouse = Warehouse.objects.get(id=warehouse_id, company=company)
        count_date = self.request.data.get("count_date") or date.today().isoformat()
        product_ids = self.request.data.get("product_ids")
        session = PhysicalCountService.open_session(
            company=company,
            warehouse=warehouse,
            count_date=count_date,
            user=self.request.user,
            notes=self.request.data.get("notes", ""),
            product_ids=product_ids,
        )
        # replace serializer instance
        self._created = session

    def create(self, request, *args, **kwargs):
        self.perform_create(None)
        ser = self.get_serializer(self._created)
        return Response(ser.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="record-line")
    def record_line(self, request, pk=None):
        session = self.get_object()
        line_id = request.data.get("line_id")
        qty = request.data.get("counted_quantity")
        if line_id is None or qty is None:
            raise ValidationError({"detail": "line_id y counted_quantity son requeridos"})
        line = session.lines.get(id=line_id)
        line = PhysicalCountService.record_count(line, qty)
        return Response(StockCountSerializer(session).data)

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        session = PhysicalCountService.submit_for_review(self.get_object())
        return Response(StockCountSerializer(session).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        session = PhysicalCountService.approve_and_adjust(self.get_object(), user=request.user)
        return Response(StockCountSerializer(session).data)


class ProductLotViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ProductLotSerializer
    filterset_fields = ["product", "warehouse"]

    def get_queryset(self):
        return self.get_company_queryset(ProductLot.objects.select_related("product", "warehouse"))

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant)


class SerialNumberViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SerialNumberSerializer
    filterset_fields = ["product", "warehouse", "status"]

    def get_queryset(self):
        return self.get_company_queryset(SerialNumber.objects.select_related("product", "warehouse"))

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant)


class StockAlertViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = StockAlertSerializer
    filterset_fields = ["alert_type", "is_resolved", "warehouse"]

    def get_queryset(self):
        qs = StockAlert.objects.select_related("product", "warehouse")
        resolved = self.request.query_params.get("is_resolved")
        if resolved is not None:
            val = str(resolved).lower() in ("1", "true", "yes")
            qs = qs.filter(is_resolved=val)
        return self.get_company_queryset(qs)

    @action(detail=False, methods=["post"])
    def refresh(self, request):
        company = getattr(request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        created = AlertService.refresh_for_company(company)
        return Response({"created": len(created)})

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        alert = AlertService.resolve(self.get_object())
        return Response(StockAlertSerializer(alert).data)
