"""
Usuario personalizado del sistema SIGE.
Un mismo usuario puede pertenecer a múltiples empresas con roles distintos.
"""
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("El email es obligatorio")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_platform_admin", True)
        extra_fields.setdefault("is_active", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser debe tener is_staff=True")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser debe tener is_superuser=True")
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """
    Usuario de la plataforma.
    - is_platform_admin: administrador global del SaaS (RammerBot).
    - Los roles por empresa se gestionan vía UserMembership / UserRole.
    """

    email = models.EmailField(unique=True, verbose_name="Correo electrónico")
    first_name = models.CharField(max_length=150, blank=True, verbose_name="Nombre")
    last_name = models.CharField(max_length=150, blank=True, verbose_name="Apellido")
    phone = models.CharField(max_length=30, blank=True, verbose_name="Teléfono")

    is_active = models.BooleanField(default=True, verbose_name="Activo")
    is_staff = models.BooleanField(default=False, verbose_name="Staff")
    is_platform_admin = models.BooleanField(
        default=False,
        verbose_name="Administrador global SaaS",
        help_text="Puede administrar tenants, planes y toda la plataforma.",
    )

    date_joined = models.DateTimeField(default=timezone.now, verbose_name="Fecha de registro")
    last_login = models.DateTimeField(null=True, blank=True, verbose_name="Último acceso")

    # Preferencias
    preferred_language = models.CharField(max_length=10, default="es", verbose_name="Idioma")
    timezone = models.CharField(max_length=50, default="America/Caracas", verbose_name="Zona horaria")

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = "Usuario"
        verbose_name_plural = "Usuarios"
        ordering = ["email"]

    def __str__(self):
        return self.email

    @property
    def full_name(self):
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.email

    def get_memberships(self, active_only=True):
        qs = self.memberships.select_related("tenant", "company", "role")
        if active_only:
            qs = qs.filter(is_active=True, company__is_active=True)
        return qs
