"""Vistas de autenticación y perfil."""
from django.contrib.auth import authenticate
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework_simplejwt.tokens import RefreshToken
from apps.accounts.serializers import (
    EmailTokenObtainPairSerializer,
    UserSerializer,
    MembershipSerializer,
)


class LoginView(TokenObtainPairView):
    serializer_class = EmailTokenObtainPairSerializer
    permission_classes = [permissions.AllowAny]


class RefreshView(TokenRefreshView):
    permission_classes = [permissions.AllowAny]


class LoginExplicitView(APIView):
    """
    Login explícito email+password (alternativa robusta).
    POST { "email": "...", "password": "..." }
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = (request.data.get("email") or request.data.get("username") or "").strip()
        password = request.data.get("password") or ""
        if not email or not password:
            return Response(
                {"detail": "Email y contraseña son requeridos."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = authenticate(request, email=email, password=password)
        if user is None:
            # Fallback: buscar por email y check_password
            from apps.accounts.models import User
            try:
                user_obj = User.objects.get(email__iexact=email)
            except User.DoesNotExist:
                return Response(
                    {"detail": "Credenciales inválidas."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            if not user_obj.check_password(password):
                return Response(
                    {"detail": "Credenciales inválidas."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            if not user_obj.is_active:
                return Response(
                    {"detail": "Usuario inactivo."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            user = user_obj
        if not user.is_active:
            return Response({"detail": "Usuario inactivo."}, status=status.HTTP_401_UNAUTHORIZED)

        refresh = RefreshToken.for_user(user)
        memberships = user.get_memberships()
        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": UserSerializer(user).data,
            "memberships": MembershipSerializer(memberships, many=True).data,
        })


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
