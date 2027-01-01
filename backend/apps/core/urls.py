from django.db import connection
from django.urls import path
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([])
def health_check(request):
    """
    Healthcheck para orquestadores y monitoreo.
    ?deep=1 incluye ping a base de datos.
    """
    payload = {
        "status": "ok",
        "service": "SIGE API",
        "version": "0.23.0.2",
        "phase": "Puertos 8200/3200 + compose producción",
        "brand": "RammerBot",
    }
    deep = request.query_params.get("deep") in ("1", "true", "yes")
    if deep:
        try:
            with connection.cursor() as c:
                c.execute("SELECT 1")
                c.fetchone()
            payload["database"] = "ok"
        except Exception as e:
            payload["status"] = "degraded"
            payload["database"] = f"error: {e.__class__.__name__}"
            return Response(payload, status=503)
    return Response(payload)


urlpatterns = [
    path("health/", health_check, name="health"),
]
