from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember
from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from .models import DocumentSeries, DocumentTemplate, EmissionProvider, FiscalDocument
from .serializers import (
    DocumentSeriesSerializer, DocumentTemplateSerializer, EmissionProviderSerializer,
    FiscalDocumentSerializer,
)
from .services import InvoicingService


class DocumentSeriesViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = DocumentSeriesSerializer
    search_fields = ["code", "name"]
    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(DocumentSeries.objects.filter(is_active=True))


class DocumentTemplateViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = DocumentTemplateSerializer
    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(DocumentTemplate.objects.filter(is_active=True))


class EmissionProviderViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = EmissionProviderSerializer
    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(EmissionProvider.objects.filter(is_active=True))


class FiscalDocumentViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = FiscalDocumentSerializer
    search_fields = ["number", "control_number", "customer_name", "customer_tax_id"]
    http_method_names = ["get", "post", "head", "options"]  # no PATCH/PUT on issued (immutability)

    def get_queryset(self):
        resolve_tenant_context(self.request)
        qs = FiscalDocument.objects.filter(is_active=True).prefetch_related("lines", "events")
        dtype = self.request.query_params.get("document_type")
        st = self.request.query_params.get("status")
        if dtype:
            qs = qs.filter(document_type=dtype)
        if st:
            qs = qs.filter(status=st)
        return self.get_company_queryset(qs)

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        series = serializer.validated_data.get("series")
        serializer.save(
            company=company,
            tenant=company.tenant,
            document_type=series.document_type if series else serializer.validated_data.get("document_type"),
            number=f"DRAFT-TMP",
            issuer_tax_id=serializer.validated_data.get("issuer_tax_id") or company.tax_id,
            issuer_name=serializer.validated_data.get("issuer_name") or company.legal_name,
            created_by=self.request.user,
        )

    def update(self, request, *args, **kwargs):
        doc = self.get_object()
        if doc.status != FiscalDocument.Status.DRAFT:
            raise ValidationError("Los documentos emitidos son inmutables (Spec 13.4). Use NC/ND.")
        return super().update(request, *args, **kwargs)

    @action(detail=True, methods=["post"])
    def issue(self, request, pk=None):
        doc = self.get_object()
        try:
            doc = InvoicingService.issue(doc, user=request.user)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(FiscalDocumentSerializer(doc).data)

    @action(detail=False, methods=["post"])
    def from_sale(self, request):
        resolve_tenant_context(request)
        sale_id = request.data.get("sale")
        series_id = request.data.get("series")
        if not sale_id or not series_id:
            raise ValidationError("sale y series son requeridos.")
        from apps.sales.models import Sale
        try:
            sale = Sale.objects.get(pk=sale_id, company=request.company)
            series = DocumentSeries.objects.get(pk=series_id, company=request.company)
        except (Sale.DoesNotExist, DocumentSeries.DoesNotExist):
            raise ValidationError("Venta o serie no encontrada.")
        try:
            doc = InvoicingService.create_from_sale(sale, series, user=request.user)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(FiscalDocumentSerializer(doc).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def credit_note(self, request, pk=None):
        original = self.get_object()
        series_id = request.data.get("series")
        lines = request.data.get("lines", [])
        reason = request.data.get("reason", "")
        if not series_id or not lines:
            raise ValidationError("series y lines son requeridos.")
        try:
            series = DocumentSeries.objects.get(pk=series_id, company=original.company)
        except DocumentSeries.DoesNotExist:
            raise ValidationError("Serie no encontrada.")
        try:
            doc = InvoicingService.issue_credit_note(original, series, lines, reason, user=request.user)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(FiscalDocumentSerializer(doc).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def contingency(self, request, pk=None):
        doc = self.get_object()
        reason = request.data.get("reason", "")
        if not reason:
            raise ValidationError("Se requiere motivo de contingencia.")
        try:
            doc = InvoicingService.mark_contingency(doc, reason, user=request.user)
        except Exception as e:
            raise ValidationError(str(e))
        return Response(FiscalDocumentSerializer(doc).data)


from rest_framework.views import APIView
from django.http import HttpResponse as DjangoHttpResponse


class FiscalDocumentPDFView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request, pk):
        from apps.invoicing.models import FiscalDocument
        from apps.invoicing.pdf import generate_fiscal_pdf
        company = getattr(request, "company", None)
        qs = FiscalDocument.objects.all()
        if company:
            qs = qs.filter(company=company)
        doc = qs.get(pk=pk)
        content = generate_fiscal_pdf(doc)
        content_type = "application/pdf" if content[:4] == b"%PDF" else "text/html; charset=utf-8"
        resp = DjangoHttpResponse(content, content_type=content_type)
        resp["Content-Disposition"] = f'inline; filename="{doc.number}.pdf"'
        return resp
