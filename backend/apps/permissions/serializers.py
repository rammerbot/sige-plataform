from rest_framework import serializers
from apps.permissions.models import Permission, Role, RolePermission, UserMembership


class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ["id", "code", "module", "name", "description"]


class RoleSerializer(serializers.ModelSerializer):
    permission_ids = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Permission.objects.all(), source="permissions", required=False
    )

    class Meta:
        model = Role
        fields = ["id", "code", "name", "description", "is_system", "company", "permission_ids", "is_active"]
        read_only_fields = ["id", "is_system"]


class UserMembershipSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True)
    role_name = serializers.CharField(source="role.name", read_only=True)

    class Meta:
        model = UserMembership
        fields = [
            "id", "user", "user_email", "tenant", "company", "role", "role_name",
            "is_active", "created_at",
        ]
        read_only_fields = ["id"]
