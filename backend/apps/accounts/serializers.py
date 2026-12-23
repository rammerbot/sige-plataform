"""Serializadores de autenticación y perfil de usuario."""
from django.contrib.auth import authenticate
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from apps.accounts.models import User
from apps.permissions.models import UserMembership


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "is_platform_admin",
            "preferred_language",
            "timezone",
            "date_joined",
        ]
        read_only_fields = ["id", "is_platform_admin", "date_joined"]


class MembershipSerializer(serializers.ModelSerializer):
    tenant_name = serializers.CharField(source="tenant.name", read_only=True)
    company_name = serializers.SerializerMethodField()
    role_name = serializers.CharField(source="role.name", read_only=True, default=None)

    class Meta:
        model = UserMembership
        fields = [
            "id",
            "tenant",
            "tenant_name",
            "company",
            "company_name",
            "role",
            "role_name",
            "is_owner",
            "is_active",
        ]

    def get_company_name(self, obj):
        return str(obj.company) if obj.company else None


class MeSerializer(serializers.Serializer):
    user = UserSerializer()
    memberships = MembershipSerializer(many=True)


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Login con email + password. Incluye datos básicos del usuario en la respuesta."""

    username_field = User.USERNAME_FIELD

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["email"] = user.email
        token["is_platform_admin"] = user.is_platform_admin
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        memberships = self.user.get_memberships()
        data["memberships"] = MembershipSerializer(memberships, many=True).data
        return data
