"""Settings de producción – secrets obligatorios, TLS, CORS estricto."""
import os
from .base import *  # noqa: F401,F403

DEBUG = False

# Secrets obligatorios
SECRET_KEY = os.environ["SECRET_KEY"]
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()]
if not ALLOWED_HOSTS:
    raise RuntimeError("ALLOWED_HOSTS debe configurarse en producción.")

CORS_ALLOWED_ORIGINS = [
    o.strip() for o in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",") if o.strip()
]
CSRF_TRUSTED_ORIGINS = [
    o.strip() for o in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()
]

# TLS / cookies
SECURE_SSL_REDIRECT = os.environ.get("SECURE_SSL_REDIRECT", "true").lower() in ("1", "true", "yes")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "31536000"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Rate limits más estrictos en producción
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_RATES": {
        "burst": os.environ.get("THROTTLE_BURST", "60/min"),
        "sustained": os.environ.get("THROTTLE_SUSTAINED", "3000/day"),
        "login": os.environ.get("THROTTLE_LOGIN", "5/min"),
    },
}


# Demo / seed: nunca en producción
SIGE_ALLOW_SEED = os.environ.get("SIGE_ALLOW_SEED", "false").lower() in ("1", "true", "yes")
SIGE_DEMO_CREDENTIALS = False

# Validación explícita de secrets (además de SECRET_KEY = os.environ["SECRET_KEY"])
if not SECRET_KEY or str(SECRET_KEY).startswith("dev-") or len(str(SECRET_KEY)) < 40:
    raise RuntimeError("SECRET_KEY inseguro o ausente en producción (mín. 40 caracteres).")

# Healthchecks internos (HTTP) no deben redirigir a HTTPS
SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/?$"]

