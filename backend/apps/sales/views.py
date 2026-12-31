import uuid
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from apps.core.permissions import IsTenantMember
from .models import (
    PaymentMethod, SalesOrder, Sale, SalesReturn,
    CommissionRule, CommissionEntry,
)
from .serializers import (
    SalesChannelSerializer, PaymentMethodSerializer, SalesOrderSerializer,
    SaleSerializer, SalePaymentSerializer, SalesReturnSerializer,
    CommissionRuleSerializer, CommissionEntrySerializer,
)
from .services import SalesService


class SalesChannelViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SalesChannelSerializer
    search_fields = ["code", "name"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(SalesChannel.objects.filter(is_active=True))


class PaymentMethodViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    """CRUD de métodos de pago por empresa (Spec §11.5 / §14).

    - Listado operativo (POS/ventas): solo activos (`?active_only=1`, default).
    - Administración: `?active_only=0` incluye inactivos (soft-deleted).
    """

    serializer_class = PaymentMethodSerializer
    search_fields = ["code", "name"]
    filterset_fields = ["method_type", "currency", "is_active", "is_default"]
    ordering_fields = ["sort_order", "name", "currency", "code"]
    ordering = ["sort_order", "name"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        qs = PaymentMethod.objects.select_related("financial_account").all()
        # Por defecto solo activos (compatibilidad POS). Admin pasa active_only=0.
        active_only = self.request.query_params.get("active_only", "1")
        if str(active_only).lower() in ("1", "true", "yes"):
            qs = qs.filter(is_active=True)
        return self.get_company_queryset(qs)

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        instance = serializer.save(
            company=company,
            tenant=company.tenant,
            created_by=self.request.user,
        )
        self._ensure_single_default(instance)

    def perform_update(self, serializer):
        instance = serializer.save(updated_by=self.request.user)
        self._ensure_single_default(instance)

    def perform_destroy(self, instance):
        # Soft-delete (no borrar físicamente si hay pagos históricos)
        user = getattr(self.request, "user", None)
        if hasattr(instance, "soft_delete"):
            instance.soft_delete(user=user)
        else:
            instance.is_active = False
            instance.save(update_fields=["is_active", "updated_at"])

    def _ensure_single_default(self, instance):
        """Solo un método predeterminado por empresa+moneda."""
        if not instance.is_default:
            return
        PaymentMethod.objects.filter(
            company=instance.company,
            currency=instance.currency,
            is_default=True,
            is_active=True,
        ).exclude(pk=instance.pk).update(is_default=False)



class SalesOrderViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SalesOrderSerializer
    search_fields = ["number"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(
            SalesOrder.objects.filter(is_active=True).prefetch_related("lines")
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        number = serializer.validated_data.get("number") or f"PV-{uuid.uuid4().hex[:10].upper()}"
        serializer.save(
            company=company,
            tenant=company.tenant,
            number=number,
            created_by=self.request.user,
            seller=serializer.validated_data.get("seller") or self.request.user,
        )


class SaleViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SaleSerializer
    search_fields = ["number"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(
            Sale.objects.filter(is_active=True).prefetch_related("lines", "payments")
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        number = serializer.validated_data.get("number") or f"VT-{uuid.uuid4().hex[:10].upper()}"
        data = dict(serializer.validated_data)
        branch = data.get("branch")
        warehouse = data.get("warehouse")
        # Resolver sucursal desde header si no viene
        if not branch:
            branch_id = self.request.headers.get("X-Branch-ID")
            if branch_id:
                from apps.branches.models import Branch
                branch = Branch.objects.filter(pk=branch_id, company=company).first()
        # Resolver almacén: explícito → default de sucursal → primer almacén de empresa
        if not warehouse:
            from apps.warehouses.models import Warehouse
            qs = Warehouse.objects.filter(company=company, is_active=True)
            if branch:
                warehouse = qs.filter(branch=branch, is_default=True).first() or qs.filter(branch=branch).first()
            if not warehouse:
                warehouse = qs.filter(is_default=True).first() or qs.first()
        if not warehouse:
            raise ValidationError(
                {"warehouse": "No hay almacén configurado. Cree una sucursal/almacén antes de vender."}
            )
        if not branch:
            branch = warehouse.branch
        serializer.save(
            company=company,
            tenant=company.tenant,
            number=number,
            branch=branch,
            warehouse=warehouse,
            created_by=self.request.user,
            seller=data.get("seller") or self.request.user,
        )

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        sale = self.get_object()
        payments = request.data.get("payments") if isinstance(request.data, dict) else None
        create_fiscal = bool(request.data.get("create_fiscal_draft")) if isinstance(request.data, dict) else False
        issue_document = True
        if isinstance(request.data, dict) and "issue_document" in request.data:
            issue_document = bool(request.data.get("issue_document"))
        prefer_fiscal = bool(request.data.get("prefer_fiscal")) if isinstance(request.data, dict) else False
        try:
            sale = SalesService.confirm_sale(
                sale,
                user=request.user,
                create_fiscal_draft=create_fiscal or prefer_fiscal,
                payments=payments,
            )
            # Asegurar documento comercial/fiscal emitido para impresión
            fiscal_docs = []
            doc_error = None
            if issue_document:
                from apps.invoicing.services import InvoicingService
                from apps.invoicing.models import FiscalDocument
                try:
                    doc = InvoicingService.ensure_sale_document(
                        sale,
                        user=request.user,
                        prefer_non_fiscal=not (create_fiscal or prefer_fiscal),
                    )
                    if doc is None:
                        raise ValidationError("No se pudo generar el documento de la venta.")
                    if doc.status == FiscalDocument.Status.DRAFT:
                        doc = InvoicingService.issue(doc, user=request.user)
                    # Refrescar por si issue actualizó número/control
                    doc.refresh_from_db()
                    fiscal_docs.append({
                        "id": str(doc.id),
                        "number": doc.number,
                        "control_number": doc.control_number or "",
                        "document_type": doc.document_type,
                        "status": doc.status,
                        "is_fiscal": bool(getattr(doc.series, "is_fiscal", False)),
                        "content_hash": getattr(doc, "content_hash", "") or "",
                        "pdf_url": f"/api/v1/invoicing/documents/{doc.id}/pdf/",
                    })
                except Exception as doc_exc:
                    # La venta ya está confirmada: no revertir cobro, pero avisar
                    doc_error = str(doc_exc)
        except Exception as e:
            raise ValidationError(str(e))
        data = SaleSerializer(sale).data
        data["fiscal_documents"] = fiscal_docs
        if doc_error:
            data["fiscal_document_error"] = doc_error
        return Response(data)

    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        sale = self.get_object()
        method_id = request.data.get("payment_method")
        amount = request.data.get("amount")
        if not method_id or amount is None:
            raise ValidationError("payment_method y amount son requeridos.")
        try:
            method = PaymentMethod.objects.get(pk=method_id, company=sale.company)
        except PaymentMethod.DoesNotExist:
            raise ValidationError("Método de pago no encontrado.")
        try:
            payment = SalesService.register_payment(
                sale,
                method,
                amount,
                currency=request.data.get("currency"),
                reference=request.data.get("reference", ""),
                change_amount=request.data.get("change_amount", 0),
                user=request.user,
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response(SalePaymentSerializer(payment).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        sale = self.get_object()
        reason = request.data.get("reason", "")
        if not reason:
            raise ValidationError("Se requiere motivo de anulación.")
        try:
            sale = SalesService.void_sale(sale, reason, user=request.user)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(SaleSerializer(sale).data)


class SalesReturnViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = SalesReturnSerializer

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(
            SalesReturn.objects.filter(is_active=True).prefetch_related("lines")
        )

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        number = serializer.validated_data.get("number") or f"DV-{uuid.uuid4().hex[:10].upper()}"
        serializer.save(
            company=company,
            tenant=company.tenant,
            number=number,
            created_by=self.request.user,
        )

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        ret = self.get_object()
        try:
            ret = SalesService.confirm_return(ret, user=request.user)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(SalesReturnSerializer(ret).data)


class CommissionRuleViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = CommissionRuleSerializer

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(CommissionRule.objects.filter(is_active=True))


class CommissionEntryViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = CommissionEntrySerializer

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(
            CommissionEntry.objects.select_related("sale", "seller")
        )
