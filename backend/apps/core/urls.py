from django.urls import path
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    return Response({
        "status": "ok",
        "service": "SIGE API",
        "version": "0.14.0",
        "phase": "14 - V3 Inventario operativo UI",
        "brand": "RammerBot",
    })


urlpatterns = [
    path("health/", health_check, name="health"),
]
