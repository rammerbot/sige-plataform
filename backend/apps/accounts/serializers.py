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
            "password",
            "date_joined",
        ]
        read_only_fields = ["id", "is_platform_admin", "date_joined"]
        extra_kwargs = {"password": {"write_only": True, "required": False}}



    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        user = super().update(instance, validated_data)
        if password:
            user.set_password(password)
            user.save(update_fields=["password"])
        return user

class MembershipSerializer(serializers.ModelSerializer):
    tenant_name = serializers.CharField(source="tenant.name", read_only=True)
    company_name = serializers.SerializerMethodField()
    role_name = serializers.CharField(source="role.name", read_only=True, default=None)
    role_code = serializers.CharField(source="role.code", read_only=True, default=None)
    permission_codes = serializers.SerializerMethodField()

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
            "role_code",
            "permission_codes",
            "is_owner",
            "is_active",
        ]

    def get_company_name(self, obj):
        return str(obj.company) if obj.company else None

    def get_permission_codes(self, obj):
        if obj.is_owner:
            from apps.permissions.models import Permission
            return list(Permission.objects.values_list("code", flat=True)) or ["*"]
        if not obj.role_id:
            return []
        return list(obj.role.permissions.values_list("code", flat=True))


class MeSerializer(serializers.Serializer):
    user = UserSerializer()
    memberships = MembershipSerializer(many=True)


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Login con email + password. Acepta email o username en el body."""

    username_field = "email"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Asegura que el campo se llame email en el serializer
        if "username" in self.fields and "email" not in self.fields:
            self.fields["email"] = self.fields.pop("username")
        self.fields.setdefault("email", self.fields.get("email"))

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["email"] = user.email
        token["is_platform_admin"] = bool(getattr(user, "is_platform_admin", False))
        return token

    def validate(self, attrs):
        # Normaliza: si viene username, mapear a email
        if "email" not in attrs and "username" in attrs:
            attrs["email"] = attrs["username"]
        # simplejwt espera la clave = username_field
        attrs[self.username_field] = attrs.get("email") or attrs.get(self.username_field)
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        memberships = self.user.get_memberships()
        data["memberships"] = MembershipSerializer(memberships, many=True).data
        return data

