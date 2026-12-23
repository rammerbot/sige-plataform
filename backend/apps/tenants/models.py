"""
Tenants (cuentas SaaS) del sistema SIGE.
Una cuenta SaaS puede administrar una o varias empresas legales según el plan.
"""
import uuid
from django.db import models
from django.utils.text import slugify
from apps.core.models import TimeStampedModel, SoftDeleteModel


class Tenant(TimeStampedModel, SoftDeleteModel):
    """
    Cuenta organizacional del SaaS.
    Equivale al "cliente SaaS" de la especificación.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, verbose_name="Nombre")
    slug = models.SlugField(max_length=100, unique=True, verbose_name="Slug")
    legal_name = models.CharField(max_length=255, blank=True, verbose_name="Razón social del titular")
    tax_id = models.CharField(max_length=30, blank=True, verbose_name="RIF / identificación fiscal")
    email = models.EmailField(blank=True, verbose_name="Correo de contacto")
    phone = models.CharField(max_length=30, blank=True, verbose_name="Teléfono")

    # Estado operativo
    STATUS_ACTIVE = "active"
    STATUS_TRIAL = "trial"
    STATUS_SUSPENDED = "suspended"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, "Activo"),
        (STATUS_TRIAL, "Prueba"),
        (STATUS_SUSPENDED, "Suspendido"),
        (STATUS_CANCELLED, "Cancelado"),
    ]
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_TRIAL,
        verbose_name="Estado",
    )

    # Configuración
    default_currency = models.CharField(max_length=3, default="VES", verbose_name="Moneda predeterminada")
    timezone = models.CharField(max_length=50, default="America/Caracas", verbose_name="Zona horaria")

    notes = models.TextField(blank=True, verbose_name="Notas internas")

    class Meta:
        verbose_name = "Tenant"
        verbose_name_plural = "Tenants"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or "tenant"
            slug = base
            counter = 1
            while Tenant.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def is_operational(self):
        """Puede operar (no está cancelado ni suspendido de forma permanente)."""
        return self.is_active and self.status in (self.STATUS_ACTIVE, self.STATUS_TRIAL)
