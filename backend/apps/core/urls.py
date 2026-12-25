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
        "version": "0.21.0",
        "phase": "21 - V10 Estabilización, comisiones y config empresa",
        "brand": "RammerBot",
    })


urlpatterns = [
    path("health/", health_check, name="health"),
]
