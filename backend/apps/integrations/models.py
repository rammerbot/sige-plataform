import uuid
from django.db import models
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class IntegrationConnector(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Conector configurado (no ficticio: estado y prueba documentados). Spec §27."""

    class Provider(models.TextChoices):
        WEBHOOK = "webhook", "Webhook genérico"
        EMAIL = "email", "Correo SMTP"
        WHATSAPP = "whatsapp", "WhatsApp Business"
        PAYMENT = "payment", "Pasarela de pago"
        ACCOUNTING = "accounting", "Contabilidad"
        CUSTOM = "custom", "Personalizado"

    class Status(models.TextChoices):
        DISABLED = "disabled", "Deshabilitado"
        CONFIGURED = "configured", "Configurado"
        ACTIVE = "active", "Activo"
        ERROR = "error", "Error"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.CharField(max_length=30, choices=Provider.choices)
    name = models.CharField(max_length=120)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DISABLED)
    config = models.JSONField(default=dict, blank=True, help_text="Credenciales/endpoints (no loguear secretos)")
    last_test_at = models.DateTimeField(null=True, blank=True)
    last_test_ok = models.BooleanField(null=True, blank=True)
    last_error = models.TextField(blank=True)

    class Meta:
        unique_together = [("company", "provider", "name")]


class WebhookDelivery(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    connector = models.ForeignKey(IntegrationConnector, on_delete=models.CASCADE, related_name="deliveries")
    event = models.CharField(max_length=80)
    payload = models.JSONField(default=dict)
    response_status = models.PositiveIntegerField(null=True, blank=True)
    success = models.BooleanField(default=False)
    error_message = models.TextField(blank=True)
