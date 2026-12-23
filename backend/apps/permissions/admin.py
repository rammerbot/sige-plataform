from django.contrib import admin
from apps.permissions.models import Permission, Role, RolePermission, UserMembership, UserBranchAccess


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "module")
    list_filter = ("module",)
    search_fields = ("code", "name")


class RolePermissionInline(admin.TabularInline):
    model = RolePermission
    extra = 1
    raw_id_fields = ("permission",)


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "tenant", "company", "is_system", "is_active")
    list_filter = ("is_system", "is_active")
    search_fields = ("name", "code")
    inlines = [RolePermissionInline]


class UserBranchAccessInline(admin.TabularInline):
    model = UserBranchAccess
    extra = 0
    raw_id_fields = ("branch",)


@admin.register(UserMembership)
class UserMembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "tenant", "company", "role", "is_owner", "is_active")
    list_filter = ("is_active", "is_owner")
    search_fields = ("user__email", "tenant__name", "company__legal_name")
    raw_id_fields = ("user", "tenant", "company", "role")
    inlines = [UserBranchAccessInline]
