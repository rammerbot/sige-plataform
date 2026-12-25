from datetime import date
from decimal import Decimal
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.inventory.services import LotSerialService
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
        require_all = str(request.data.get("require_all_counted", "true")).lower() not in ("0", "false", "no")
        session = PhysicalCountService.submit_for_review(
            self.get_object(), require_all_counted=require_all
        )
        return Response(StockCountSerializer(session).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        refresh = str(request.data.get("refresh_system_qty", "")).lower() in ("1", "true", "yes")
        session = PhysicalCountService.approve_and_adjust(
            self.get_object(), user=request.user, refresh_system_qty=refresh
        )
        return Response(StockCountSerializer(session).data)

    @action(detail=True, methods=["post"], url_path="record-lines")
    def record_lines(self, request, pk=None):
        session = self.get_object()
        items = request.data.get("lines") or request.data.get("items") or []
        if not isinstance(items, list) or not items:
            raise ValidationError({"lines": "Lista de {line_id|product_id, counted_quantity} requerida"})
        PhysicalCountService.record_counts_bulk(session, items)
        session.refresh_from_db()
        return Response(StockCountSerializer(session).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        session = PhysicalCountService.cancel(
            self.get_object(),
            user=request.user,
            reason=request.data.get("reason", ""),
        )
        return Response(StockCountSerializer(session).data)

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        session = self.get_object()
        lines = list(session.lines.all())
        total = len(lines)
        counted = sum(1 for l in lines if l.counted_quantity is not None)
        surpluses = sum(
            1
            for l in lines
            if l.difference is not None and l.difference > 0
        )
        shortages = sum(
            1
            for l in lines
            if l.difference is not None and l.difference < 0
        )
        from decimal import Decimal
        net = sum((l.difference or Decimal("0")) for l in lines)
        return Response({
            "number": session.number,
            "status": session.status,
            "lines_total": total,
            "lines_counted": counted,
            "lines_pending": total - counted,
            "lines_surplus": surpluses,
            "lines_shortage": shortages,
            "net_difference": str(net),
        })


class ProductLotViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ProductLotSerializer
    filterset_fields = ["product", "warehouse"]
    search_fields = ["lot_number", "product__sku", "supplier_ref"]
    ordering_fields = ["expires_at", "lot_number", "quantity", "created_at"]

    def get_queryset(self):
        qs = ProductLot.objects.select_related("product", "warehouse", "variant")
        expiring = self.request.query_params.get("expiring_days")
        if expiring is not None:
            from datetime import date, timedelta
            try:
                days = int(expiring)
                today = date.today()
                qs = qs.filter(
                    expires_at__isnull=False,
                    expires_at__gte=today,
                    expires_at__lte=today + timedelta(days=days),
                    quantity__gt=0,
                )
            except ValueError:
                pass
        expired = self.request.query_params.get("expired")
        if expired in ("1", "true", "yes"):
            from datetime import date
            qs = qs.filter(expires_at__lt=date.today(), quantity__gt=0)
        return self.get_company_queryset(qs)

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant)

    @action(detail=False, methods=["get"])
    def fefo_preview(self, request):
        """Preview de consumo FEFO sin side-effects."""
        company = getattr(request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        product_id = request.query_params.get("product")
        warehouse_id = request.query_params.get("warehouse")
        qty = request.query_params.get("quantity", "1")
        if not product_id:
            raise ValidationError({"product": "Requerido"})
        from decimal import Decimal
        from django.db import transaction
        from apps.catalog.models import Product
        from apps.warehouses.models import Warehouse

        try:
            product = Product.objects.get(pk=product_id, company=company)
        except Product.DoesNotExist:
            raise ValidationError({"product": "No encontrado"})
        warehouse = None
        if warehouse_id:
            warehouse = Warehouse.objects.filter(pk=warehouse_id, company=company).first()

        with transaction.atomic():
            allocs = LotSerialService.allocate_fefo(
                company=company,
                warehouse=warehouse,
                product=product,
                variant=None,
                quantity=Decimal(str(qty)),
            )
            data = []
            for lot, q, _ in allocs:
                data.append({
                    "lot_id": str(lot.id) if lot else None,
                    "lot_number": lot.lot_number if lot else None,
                    "expires_at": lot.expires_at.isoformat() if lot and lot.expires_at else None,
                    "available": str(lot.quantity) if lot else None,
                    "allocate": str(q),
                })
            transaction.set_rollback(True)
        return Response({"product": str(product.id), "quantity": qty, "allocations": data})

    @action(detail=True, methods=["get"])
    def trace(self, request, pk=None):
        lot = self.get_object()
        result = LotSerialService.trace_lot(lot)
        return Response({
            "lot": ProductLotSerializer(result["lot"]).data,
            "movements": StockMovementSerializer(result["movements"], many=True).data,
            "serials": SerialNumberSerializer(result["serials"], many=True).data,
        })


class SerialNumberViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SerialNumberSerializer
    filterset_fields = ["product", "warehouse", "status", "lot"]
    search_fields = ["serial", "product__sku"]

    def get_queryset(self):
        return self.get_company_queryset(
            SerialNumber.objects.select_related("product", "warehouse", "lot")
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(
            company=company,
            tenant=company.tenant,
            status=serializer.validated_data.get("status") or SerialNumber.STATUS_IN_STOCK,
        )

    @action(detail=False, methods=["get"])
    def trace(self, request):
        """GET /inventory/serials/trace/?serial=XXX&product=optional"""
        company = getattr(request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serial = request.query_params.get("serial")
        if not serial:
            raise ValidationError({"serial": "Requerido"})
        product = None
        product_id = request.query_params.get("product")
        if product_id:
            from apps.catalog.models import Product
            product = Product.objects.filter(pk=product_id, company=company).first()
        result = LotSerialService.trace_serial(company, serial, product=product)
        return Response({
            "serial": SerialNumberSerializer(result["serial"]).data,
            "movements": StockMovementSerializer(result["movements"], many=True).data,
        })
