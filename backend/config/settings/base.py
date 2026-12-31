"""
SIGE - Configuración base de Django
Arquitectura: Monolito modular multiempresa
"""
import os
from pathlib import Path
from datetime import timedelta

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.environ.get("SECRET_KEY", "dev-insecure-change-me")
DEBUG = os.environ.get("DEBUG", "False").lower() in ("true", "1", "yes")
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third party
    "rest_framework",
    "rest_framework_simplejwt",
    "django_filters",
    "drf_spectacular",
    "corsheaders",
    "django_celery_beat",
    "django_celery_results",
    # SIGE domains
    "apps.core",
    "apps.tenants",
    "apps.platform",
    "apps.subscriptions",
    "apps.accounts",
    "apps.permissions",
    "apps.companies",
    "apps.branches",
    "apps.warehouses",
    "apps.customers",
    "apps.suppliers",
    "apps.catalog",
    "apps.inventory",
    "apps.purchasing",
    "apps.sales",
    "apps.pos",
    "apps.invoicing",
    "apps.taxes",
    "apps.cash_registers",
    "apps.treasury",
    "apps.receivables",
    "apps.payables",
    "apps.expenses",
    "apps.commissions",
    "apps.production",
    "apps.currencies",
    "apps.reports",
    "apps.analytics",
    "apps.marketing",
    "apps.integrations",
    "apps.notifications",
    "apps.imports",
    "apps.audit",
    "apps.security",
    "apps.support",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.security.hardening.SecurityHeadersMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.core.middleware.TenantContextMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "sige"),
        "USER": os.environ.get("POSTGRES_USER", "sige"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "sige_secure_password"),
        "HOST": os.environ.get("POSTGRES_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es-ve"
TIME_ZONE = "America/Caracas"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Custom user model
AUTH_USER_MODEL = "accounts.User"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Rate limits activos (Bloque A – seguridad)
    "DEFAULT_THROTTLE_CLASSES": [
        "apps.security.hardening.BurstRateThrottle",
        "apps.security.hardening.SustainedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "burst": os.environ.get("THROTTLE_BURST", "120/min"),
        "sustained": os.environ.get("THROTTLE_SUSTAINED", "5000/day"),
        "login": os.environ.get("THROTTLE_LOGIN", "10/min"),
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=60),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "UPDATE_LAST_LOGIN": True,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "SIGE API",
    "DESCRIPTION": "Sistema Integral de Gestión Empresarial - API REST (Familia RammerBot)",
    "VERSION": "0.22.66",
    "SERVE_INCLUDE_SCHEMA": False,
}

CORS_ALLOWED_ORIGINS = os.environ.get(
    "CORS_ALLOWED_ORIGINS", "http://localhost:3200,http://127.0.0.1:3200"
).split(",")
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    "accept",
    "accept-encoding",
    "authorization",
    "content-type",
    "dnt",
    "origin",
    "user-agent",
    "x-csrftoken",
    "x-requested-with",
    "x-company-id",
    "x-tenant-id",
    "x-branch-id",
]
CSRF_TRUSTED_ORIGINS = os.environ.get(
    "CSRF_TRUSTED_ORIGINS", "http://localhost:3200"
).split(",")

# Celery
CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://redis:6379/0")
CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", "redis://redis:6379/0")
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE

# Branding
BRAND_PRIMARY_COLOR = "#EF7522"
BRAND_NAME = "SIGE"
BRAND_FAMILY = "RammerBot"


# ---------------------------------------------------------------------------
# Seguridad / hardening (Bloque A punto 8)
# ---------------------------------------------------------------------------
# Secrets: SECRET_KEY y POSTGRES_PASSWORD DEBEN venir de entorno en producción.
# Nunca commitear valores reales.
SIGE_REQUIRE_SECURE_SECRETS = os.environ.get("SIGE_REQUIRE_SECURE_SECRETS", "false").lower() in ("1", "true", "yes")
# Solo en producción / cuando se exige explícitamente (no tumbar desarrollo local)
if SIGE_REQUIRE_SECURE_SECRETS and not DEBUG:
    if not os.environ.get("SECRET_KEY") or str(SECRET_KEY).startswith("dev-") or SECRET_KEY == "change-me-in-production-use-long-random-string":
        raise RuntimeError("SECRET_KEY inseguro o ausente. Configure un secret de producción.")
    if os.environ.get("POSTGRES_PASSWORD", "sige_secure_password") in ("sige_secure_password", "postgres", "password"):
        raise RuntimeError("POSTGRES_PASSWORD por defecto no permitido en modo seguro.")

# RLS opcional (PostgreSQL). Activar con: python manage.py enable_rls
SIGE_ENABLE_RLS = os.environ.get("SIGE_ENABLE_RLS", "false").lower() in ("1", "true", "yes")

# Headers adicionales (además de SecurityHeadersMiddleware)
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"


# ---------------------------------------------------------------------------
# Monitoreo Sentry (opcional – activar con SENTRY_DSN)
# ---------------------------------------------------------------------------
SENTRY_DSN = os.environ.get("SENTRY_DSN", "").strip()
SENTRY_ENVIRONMENT = os.environ.get("SENTRY_ENVIRONMENT", "development")
SENTRY_TRACES_SAMPLE_RATE = float(os.environ.get("SENTRY_TRACES_SAMPLE_RATE", "0.1"))
if SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration
    from sentry_sdk.integrations.celery import CeleryIntegration

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        integrations=[
            DjangoIntegration(transaction_style="url"),
            CeleryIntegration(),
        ],
        environment=SENTRY_ENVIRONMENT,
        traces_sample_rate=SENTRY_TRACES_SAMPLE_RATE,
        send_default_pii=False,
        release=os.environ.get("SENTRY_RELEASE", "sige@0.22.66"),
    )


# Email (SMTP)
EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "True").lower() in ("1", "true", "yes")
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "noreply@sige.rammerbot.com")


# Gastos recurrentes – diario 06:00 (requiere celery beat)
CELERY_BEAT_SCHEDULE = {
    **globals().get("CELERY_BEAT_SCHEDULE", {}),
    "expenses-generate-recurring-daily": {
        "task": "expenses.generate_recurring_due",
        "schedule": 60.0 * 60.0 * 24.0,  # cada 24h; en prod usar crontab 0 6 * * *
    },
}
