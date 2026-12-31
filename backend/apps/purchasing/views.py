from decimal import Decimal
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.purchasing.models import (
    PurchaseOrder, PurchaseOrderLine, GoodsReceipt, GoodsReceiptLine,
    SupplierInvoice, PurchaseCostAllocation,
)
from apps.purchasing.serializers import (
    PurchaseOrderSerializer, GoodsReceiptSerializer,
    SupplierInvoiceSerializer, PurchaseCostAllocationSerializer,
)
from apps.purchasing.services import PurchasingService
from apps.catalog.views import CompanyScopedMixin


class PurchaseOrderViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = PurchaseOrderSerializer
    search_fields = ["number"]
    filterset_fields = ["status", "supplier", "warehouse"]

    def get_queryset(self):
        return self.get_company_queryset(
            PurchaseOrder.objects.select_related("supplier", "warehouse", "branch")
            .prefetch_related("lines")
        )

    def perform_create(self, serializer):
        import uuid
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        lines_data = self.request.data.get("lines", [])
        number = serializer.validated_data.get("number") or f"OC-{uuid.uuid4().hex[:10].upper()}"
        order = serializer.save(
            company=company,
            tenant=company.tenant,
            number=number,
            requested_by=self.request.user,
            created_by=self.request.user,
        )
        for line in lines_data:
            PurchaseOrderLine.objects.create(
                tenant=company.tenant,
                company=company,
                purchase_order=order,
                product_id=line["product"],
                variant_id=line.get("variant"),
                description=line.get("description", ""),
                quantity=Decimal(str(line["quantity"])),
                unit_cost=Decimal(str(line.get("unit_cost", "0"))),
                discount_percent=Decimal(str(line.get("discount_percent", "0"))),
                tax_rate=Decimal(str(line.get("tax_rate", "0"))),
            )
        order.recalculate_totals()

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        order = self.get_object()
        try:
            PurchasingService.approve_order(order, user=request.user)
        except Exception as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        order.refresh_from_db()
        return Response(PurchaseOrderSerializer(order).data)

    @action(detail=True, methods=["post"])
    def send(self, request, pk=None):
        order = self.get_object()
        if order.status != PurchaseOrder.STATUS_APPROVED:
            return Response(
                {"detail": "Solo se envían órdenes aprobadas."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        order.status = PurchaseOrder.STATUS_SENT
        order.save(update_fields=["status", "updated_at"])
        return Response(PurchaseOrderSerializer(order).data)


class GoodsReceiptViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = GoodsReceiptSerializer
    filterset_fields = ["status", "purchase_order", "warehouse"]

    def get_queryset(self):
        return self.get_company_queryset(
            GoodsReceipt.objects.select_related("purchase_order", "warehouse")
            .prefetch_related("lines")
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        import uuid
        lines_data = self.request.data.get("lines", [])
        number = serializer.validated_data.get("number") or f"GR-{uuid.uuid4().hex[:10].upper()}"
        receipt = serializer.save(
            company=company,
            tenant=company.tenant,
            number=number,
            created_by=self.request.user,
        )
        for line in lines_data:
            GoodsReceiptLine.objects.create(
                tenant=company.tenant,
                company=company,
                receipt=receipt,
                purchase_order_line_id=line.get("purchase_order_line"),
                product_id=line["product"],
                variant_id=line.get("variant"),
                quantity_ordered=Decimal(str(line.get("quantity_ordered", "0"))),
                quantity_received=Decimal(str(line["quantity_received"])),
                quantity_rejected=Decimal(str(line.get("quantity_rejected", "0"))),
                unit_cost=Decimal(str(line.get("unit_cost", "0"))),
                lot_number=line.get("lot_number", ""),
                notes=line.get("notes", ""),
            )

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        receipt = self.get_object()
        try:
            PurchasingService.confirm_receipt(receipt, user=request.user)
        except Exception as e:
            msg = e.messages if hasattr(e, "messages") else str(e)
            return Response({"detail": msg}, status=status.HTTP_400_BAD_REQUEST)
        receipt.refresh_from_db()
        return Response(GoodsReceiptSerializer(receipt).data)


class SupplierInvoiceViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SupplierInvoiceSerializer
    filterset_fields = ["status", "payment_status", "supplier"]
    search_fields = ["number"]

    def get_queryset(self):
        return self.get_company_queryset(
            SupplierInvoice.objects.select_related("supplier", "purchase_order", "goods_receipt").prefetch_related("lines", "lines__product")
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(
            company=company, tenant=company.tenant, created_by=self.request.user
        )

    @action(detail=True, methods=["post"])
    def post_invoice(self, request, pk=None):
        invoice = self.get_object()
        try:
            PurchasingService.post_supplier_invoice(invoice, user=request.user)
        except Exception as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        invoice.refresh_from_db()
        return Response(SupplierInvoiceSerializer(invoice).data)

    @action(detail=False, methods=["post"], url_path="register")
    def register(self, request):
        """Registro integral: stock + factura + CxP."""
        company = getattr(request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        try:
            payload = request.data if isinstance(request.data, dict) else dict(request.data)
            result = PurchasingService.register_purchase_invoice(
                company=company, user=request.user, data=payload
            )
        except Exception as e:
            msg = getattr(e, "message_dict", None) or getattr(e, "messages", None) or str(e)
            return Response({"detail": msg}, status=status.HTTP_400_BAD_REQUEST)
        inv = result["invoice"]
        inv = (
            SupplierInvoice.objects.select_related(
                "supplier", "purchase_order", "goods_receipt"
            )
            .prefetch_related("lines", "lines__product")
            .get(pk=inv.pk)
        )
        return Response(
            {
                "invoice": SupplierInvoiceSerializer(inv).data,
                "purchase_order_id": str(result["purchase_order"].id),
                "goods_receipt_id": str(result["goods_receipt"].id),
            },
            status=status.HTTP_201_CREATED,
        )


class PurchaseCostAllocationViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = PurchaseCostAllocationSerializer

    def get_queryset(self):
        return self.get_company_queryset(PurchaseCostAllocation.objects.all())

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(
            company=company, tenant=company.tenant, created_by=self.request.user
        )
