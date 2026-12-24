import uuid
from django.conf import settings
from django.db import models
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class ImportJob(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    class Resource(models.TextChoices):
        PRODUCTS = "products", "Productos"
        CATEGORIES = "categories", "Categorías"
        CUSTOMERS = "customers", "Clientes"
        SUPPLIERS = "suppliers", "Proveedores"
        STOCK = "stock", "Existencias"

    class Status(models.TextChoices):
        UPLOADED = "uploaded", "Cargado"
        VALIDATED = "validated", "Validado"
        CONFIRMED = "confirmed", "Confirmado"
        FAILED = "failed", "Fallido"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    resource = models.CharField(max_length=30, choices=Resource.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.UPLOADED)
    original_filename = models.CharField(max_length=255, blank=True)
    file_format = models.CharField(max_length=10, blank=True)  # csv | xlsx
    total_rows = models.PositiveIntegerField(default=0)
    valid_rows = models.PositiveIntegerField(default=0)
    invalid_rows = models.PositiveIntegerField(default=0)
    duplicate_rows = models.PositiveIntegerField(default=0)
    result_summary = models.JSONField(default=dict, blank=True)
    errors = models.JSONField(default=list, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="import_jobs"
    )
