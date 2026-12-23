"""Vistas de autenticación y perfil."""
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from apps.accounts.serializers import (
    EmailTokenObtainPairSerializer,
    UserSerializer,
    MeSerializer,
    MembershipSerializer,
)
from apps.accounts.models import User


class LoginView(TokenObtainPairView):
    serializer_class = EmailTokenObtainPairSerializer
    permission_classes = [permissions.AllowAny]


class RefreshView(TokenRefreshView):
    permission_classes = [permissions.AllowAny]


class MeView(APIView):
    """Perfil del usuario autenticado + membresías activas."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        memberships = user.get_memberships()
        data = {
            "user": UserSerializer(user).data,
            "memberships": MembershipSerializer(memberships, many=True).data,
            "context": {
                "tenant_id": str(request.tenant.id) if getattr(request, "tenant", None) else None,
                "company_id": str(request.company.id) if getattr(request, "company", None) else None,
                "branch_id": str(request.branch.id) if getattr(request, "branch", None) else None,
            },
        }
        return Response(data)
