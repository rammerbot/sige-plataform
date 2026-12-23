"""
Clases de permiso DRF orientadas a multi-tenancy.
"""
from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsPlatformAdmin(BasePermission):
    """Solo administradores globales del SaaS."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and getattr(request.user, "is_platform_admin", False)
        )


class IsAuthenticatedAndActive(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
        )


class HasTenantContext(BasePermission):
    """Exige que la petición tenga un tenant resuelto."""

    def has_permission(self, request, view):
        return bool(getattr(request, "tenant", None))


class HasCompanyContext(BasePermission):
    """Exige tenant + company."""

    def has_permission(self, request, view):
        return bool(getattr(request, "tenant", None) and getattr(request, "company", None))


class IsTenantMember(BasePermission):
    """
    El usuario debe tener membresía activa en el tenant del contexto
    (o ser platform admin).
    """

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if getattr(user, "is_platform_admin", False):
            return True
        tenant = getattr(request, "tenant", None)
        if not tenant:
            return False
        return user.memberships.filter(tenant=tenant, is_active=True).exists()
