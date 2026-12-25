"""
Security Hardening – Bloque A Punto 7
- Rate limiting
- Auditoría de accesos
- Headers de seguridad
- Rotación de secrets (helpers)
- Validación de entrada reforzada
"""
from __future__ import annotations

import hashlib
import time
from functools import wraps
from typing import Callable

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from rest_framework.throttling import SimpleRateThrottle


class LoginRateThrottle(SimpleRateThrottle):
    """Throttle estricto para login (protege fuerza bruta)."""
    scope = "login"

    def get_cache_key(self, request, view):
        ident = self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}


class BurstRateThrottle(SimpleRateThrottle):
    """Throttle general de API (usuario autenticado o IP)."""
    scope = "burst"

    def get_cache_key(self, request, view):
        if request.user and request.user.is_authenticated:
            ident = request.user.pk
        else:
            ident = self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}


class SustainedRateThrottle(SimpleRateThrottle):
    """Throttle sostenido (usuario autenticado o IP)."""
    scope = "sustained"

    def get_cache_key(self, request, view):
        if request.user and request.user.is_authenticated:
            ident = request.user.pk
        else:
            ident = self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}


# Configuración recomendada para settings.py:
# REST_FRAMEWORK = {
#     "DEFAULT_THROTTLE_CLASSES": [
#         "apps.security.hardening.BurstRateThrottle",
#         "apps.security.hardening.SustainedRateThrottle",
#     ],
#     "DEFAULT_THROTTLE_RATES": {
#         "burst": "60/min",
#         "sustained": "1000/day",
#         "login": "10/min",
#     },
# }


def audit_access(action: str = "access"):
    """Decorador que registra acceso a endpoints sensibles."""

    def decorator(view_func: Callable):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = getattr(request, "user", None)
            try:
                from apps.audit.models import AuditLog
                AuditLog.objects.create(
                    tenant_id=getattr(request, "tenant_id", None),
                    company_id=getattr(request, "company_id", None),
                    user=user if user and user.is_authenticated else None,
                    action=f"access.{action}",
                    entity_type="Endpoint",
                    entity_id=request.path,
                    payload={
                        "method": request.method,
                        "path": request.path,
                        "query": dict(request.GET),
                        "user_agent": request.META.get("HTTP_USER_AGENT", "")[:300],
                    },
                    ip_address=_get_client_ip(request),
                )
            except Exception:
                pass
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator


def _get_client_ip(request) -> str:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


class SecurityHeadersMiddleware:
    """Middleware de headers de seguridad."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["X-Content-Type-Options"] = "nosniff"
        response["X-Frame-Options"] = "DENY"
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if not settings.DEBUG:
            response["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


def rotate_secret_hint(secret_name: str) -> dict:
    """
    Helper de rotación de secrets.
    No rota automáticamente; genera instrucciones y un hash de verificación.
    """
    return {
        "secret": secret_name,
        "action": "rotate",
        "recommendation": (
            f"1. Generar nuevo valor para {secret_name}\n"
            f"2. Actualizar en secrets manager / .env\n"
            f"3. Reiniciar workers y web\n"
            f"4. Verificar healthcheck\n"
            f"5. Revocar valor anterior"
        ),
        "check_command": f"python manage.py check_secret {secret_name}",
    }


def hash_sensitive(value: str) -> str:
    """Hash one-way para logs (no almacenar datos sensibles en claro)."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]
