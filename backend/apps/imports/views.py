from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from rest_framework import serializers
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember
from apps.catalog.views import CompanyScopedMixin
from .models import ImportJob
from .services import ImportService


class ImportJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportJob
        fields = [
            "id", "resource", "status", "original_filename", "file_format",
            "total_rows", "valid_rows", "invalid_rows", "duplicate_rows",
            "result_summary", "errors", "created_at",
        ]
        read_only_fields = fields


class ImportJobViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = ImportJobSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_queryset(self):
        return self.get_company_queryset(ImportJob.objects.all())

    @action(detail=False, methods=["post"], url_path="upload")
    def upload(self, request):
        company = getattr(request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        f = request.FILES.get("file")
        resource = request.data.get("resource", "products")
        if not f:
            raise ValidationError({"file": "Archivo requerido (CSV o XLSX)."})
        content = f.read()
        headers, rows = ImportService.parse_file(content, f.name)
        job = ImportJob.objects.create(
            tenant=company.tenant, company=company,
            resource=resource, original_filename=f.name,
            file_format="xlsx" if f.name.lower().endswith(".xlsx") else "csv",
            total_rows=len(rows), uploaded_by=request.user,
            status=ImportJob.Status.UPLOADED,
        )
        validators = {
            "products": ImportService.validate_products,
            "customers": ImportService.validate_customers,
            "suppliers": ImportService.validate_suppliers,
            "inventory_initial": ImportService.validate_inventory_initial,
        }
        validator = validators.get(resource)
        if validator:
            valid, invalid, duplicates = validator(company, rows)
            job.valid_rows = len(valid)
            job.invalid_rows = len(invalid)
            job.duplicate_rows = len(duplicates)
            job.errors = invalid + duplicates
            job.result_summary = {"valid": valid, "headers": headers}
            job.status = ImportJob.Status.VALIDATED
            job.save()
        else:
            job.status = ImportJob.Status.FAILED
            job.errors = [{"message": f"Recurso {resource} no soportado"}]
            job.save()
        return Response(ImportJobSerializer(job).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        job = self.get_object()
        if job.status != ImportJob.Status.VALIDATED:
            raise ValidationError("El trabajo debe estar validado.")
        company = job.company
        confirmers = {
            "products": ImportService.confirm_products,
            "customers": ImportService.confirm_customers,
            "suppliers": ImportService.confirm_suppliers,
            "inventory_initial": ImportService.confirm_inventory_initial,
        }
        confirmer = confirmers.get(job.resource)
        if confirmer:
            valid = job.result_summary.get("valid", [])
            created = confirmer(company, valid, user=request.user)
            job.result_summary["created_ids"] = created
            job.status = ImportJob.Status.CONFIRMED
            job.save()
        else:
            raise ValidationError("Recurso no soportado.")
        return Response(ImportJobSerializer(job).data)
