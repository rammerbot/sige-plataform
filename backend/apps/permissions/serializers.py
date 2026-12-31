from rest_framework import serializers
from apps.permissions.models import Permission, Role, UserMembership


class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ["id", "code", "module", "name", "description"]


class RoleSerializer(serializers.ModelSerializer):
    permission_codes = serializers.SlugRelatedField(
        many=True,
        slug_field="code",
        queryset=Permission.objects.all(),
        source="permissions",
        required=False,
    )
    permissions_detail = PermissionSerializer(source="permissions", many=True, read_only=True)

    class Meta:
        model = Role
        fields = [
            "id",
            "code",
            "name",
            "description",
            "is_system",
            "company",
            "tenant",
            "permission_codes",
            "permissions_detail",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "is_system", "tenant", "company", "created_at"]


class UserMembershipSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True)
    role_name = serializers.CharField(source="role.name", read_only=True, allow_null=True)
    role_code = serializers.CharField(source="role.code", read_only=True, allow_null=True)
    company_name = serializers.SerializerMethodField()
    permission_codes = serializers.SerializerMethodField()

    class Meta:
        model = UserMembership
        fields = [
            "id",
            "user",
            "user_email",
            "tenant",
            "company",
            "company_name",
            "role",
            "role_name",
            "role_code",
            "permission_codes",
            "is_owner",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def get_company_name(self, obj):
        return str(obj.company) if obj.company_id else None

    def get_permission_codes(self, obj):
        if getattr(obj, "is_owner", False):
            from apps.permissions.models import Permission
            return list(Permission.objects.values_list("code", flat=True)) or ["*"]
        if not obj.role_id:
            return []
        return list(obj.role.permissions.values_list("code", flat=True))
