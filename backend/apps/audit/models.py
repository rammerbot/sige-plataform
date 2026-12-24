"""CA-15 – evidencia de acciones sensibles."""
import uuid
from django.conf import settings
from django.db import models
from apps.core.models import TimeStampedModel, CompanyScopedModel


class AuditLog(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_logs"
    )
    action = models.CharField(max_length=80)  # confirm_sale, void_document, approve_count, ...
    entity_type = models.CharField(max_length=80, blank=True)
    entity_id = models.CharField(max_length=64, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    message = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "action"]),
            models.Index(fields=["company", "entity_type", "entity_id"]),
        ]
        verbose_name = "Registro de auditoría"
