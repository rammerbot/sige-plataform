"""
Clases de permiso DRF orientadas a multi-tenancy.
"""
from rest_framework.permissions import BasePermission
from apps.core.tenant_resolve import resolve_tenant_context


class IsPlatformAdmin(BasePermission):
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
    def has_permission(self, request, view):
        resolve_tenant_context(request)
        return bool(getattr(request, "tenant", None))


class HasCompanyContext(BasePermission):
    def has_permission(self, request, view):
        resolve_tenant_context(request)
        return bool(
            getattr(request, "tenant", None) and getattr(request, "company", None)
        )


class IsTenantMember(BasePermission):
    """
    Usuario con membresía activa en el tenant del contexto (o platform admin).
    Resuelve contexto desde cabeceras tras autenticación DRF.
    """

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if getattr(user, "is_platform_admin", False):
            resolve_tenant_context(request)
            return True

        resolve_tenant_context(request)
        tenant = getattr(request, "tenant", None)
        if not tenant:
            # Sin cabecera: si tiene al menos una membresía, permitir listados filtrados
            return user.memberships.filter(is_active=True).exists()
        return user.memberships.filter(tenant=tenant, is_active=True).exists()
