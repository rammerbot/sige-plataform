import uuid
from django.conf import settings
from django.db import models
from apps.core.models import TimeStampedModel, CompanyScopedModel


class Notification(TimeStampedModel, CompanyScopedModel):
    class Channel(models.TextChoices):
        IN_APP = "in_app", "En aplicación"
        EMAIL = "email", "Correo"
        SMS = "sms", "SMS"

    class Level(models.TextChoices):
        INFO = "info", "Info"
        WARNING = "warning", "Advertencia"
        CRITICAL = "critical", "Crítico"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    channel = models.CharField(max_length=20, choices=Channel.choices, default=Channel.IN_APP)
    level = models.CharField(max_length=20, choices=Level.choices, default=Level.INFO)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    link = models.CharField(max_length=300, blank=True)
    meta = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
