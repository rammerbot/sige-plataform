"""
Permission Enforcement – Bloque A Punto 3
Backend SIEMPRE valida permisos. Se elimina el modo "no disruptivo".

Reglas:
1. Si el usuario es platform admin → acceso total.
2. Si no hay membership activa → denegado.
3. Si el rol no tiene el permission_code requerido → denegado.
4. Nunca se permite "pasar" por falta de configuración.
"""
from __future__ import annotations

from functools import wraps
from typing import Callable, Iterable, Optional

from django.core.exceptions import PermissionDenied
from rest_framework.exceptions import PermissionDenied as DRFPermissionDenied
from rest_framework.permissions import BasePermission


class StrictPermission(BasePermission):
    """
    Clase base DRF: exige que el request.user tenga los permission_codes
    declarados en la vista (required_permissions).
    """

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False

        # Platform admin siempre pasa
        if getattr(user, "is_platform_admin", False) or getattr(user, "is_superuser", False):
            return True

        required = getattr(view, "required_permissions", None)
        if not required:
            # Si la vista no declara permisos, denegamos por defecto (fail-closed)
            # Las vistas públicas deben usar AllowAny explícitamente.
            return False

        if isinstance(required, str):
            required = [required]

        user_codes = set(getattr(request, "permission_codes", []) or [])
        if not user_codes:
            # Intentar cargar desde memberships si no vienen en el request
            user_codes = _load_permission_codes(user, request)

        if "*" in user_codes:
            return True
        for code in required:
            if code not in user_codes:
                return False
        return True


def _load_permission_codes(user, request=None) -> set:
    """
    Carga los permission_codes del usuario para el tenant/company actual.
    - is_owner / is_platform_admin → acceso total (*)
    - Rol M2M permissions → códigos del rol
    """
    from apps.permissions.models import UserMembership, Permission

    if getattr(user, "is_platform_admin", False) or getattr(user, "is_superuser", False):
        return {"*"}

    tenant_id = None
    company_id = None
    if request:
        tenant_id = getattr(request, "tenant_id", None) or request.headers.get("X-Tenant-ID")
        company_id = getattr(request, "company_id", None) or request.headers.get("X-Company-ID")
        company = getattr(request, "company", None)
        if company and not company_id:
            company_id = str(company.id)

    qs = UserMembership.objects.filter(user=user, is_active=True).select_related("role")
    if tenant_id:
        qs = qs.filter(tenant_id=tenant_id)
    if company_id:
        qs = qs.filter(company_id=company_id)

    # Sin filtro company: si el header no llegó, usar todas las membresías activas del user
    memberships = list(qs)
    if not memberships and company_id:
        memberships = list(
            UserMembership.objects.filter(user=user, is_active=True).select_related("role")
        )

    codes = set()
    for m in memberships:
        if m.is_owner:
            # Propietario: todos los permisos del catálogo
            return {"*"}
        if m.role_id:
            try:
                codes.update(
                    m.role.permissions.values_list("code", flat=True)
                )
            except Exception:
                pass
    return codes


def require_permissions(*codes: str):
    """
    Decorador para vistas basadas en funciones o métodos.
    Uso:
        @require_permissions("sales.create", "inventory.view")
        def my_view(request):
            ...
    """

    def decorator(view_func: Callable):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = request.user
            if not user or not user.is_authenticated:
                raise DRFPermissionDenied("Autenticación requerida.")

            if getattr(user, "is_platform_admin", False) or getattr(user, "is_superuser", False):
                return view_func(request, *args, **kwargs)

            user_codes = set(getattr(request, "permission_codes", []) or [])
            if not user_codes:
                user_codes = _load_permission_codes(user, request)

            for code in codes:
                if code not in user_codes:
                    raise DRFPermissionDenied(
                        f"No tiene permiso para realizar esta acción ({code})."
                    )
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


def assert_permission(user, code: str, request=None):
    """Helper para usar dentro de servicios de negocio."""
    if getattr(user, "is_platform_admin", False) or getattr(user, "is_superuser", False):
        return

    codes = _load_permission_codes(user, request)
    if code not in codes:
        raise PermissionDenied(f"Permiso denegado: {code}")


# Catálogo canónico de permisos (se sincroniza con seed)
PERMISSION_CATALOG = [
    # Core
    ("companies.view", "Ver empresas"),
    ("companies.create", "Crear empresas"),
    ("companies.edit", "Editar empresas"),
    ("branches.view", "Ver sucursales"),
    ("branches.create", "Crear sucursales"),
    ("branches.edit", "Editar sucursales"),
    ("warehouses.view", "Ver almacenes"),
    ("warehouses.create", "Crear almacenes"),
    ("warehouses.edit", "Editar almacenes"),
    # Usuarios y roles
    ("users.view", "Ver usuarios"),
    ("users.manage", "Gestionar usuarios y roles"),
    # Catálogo e inventario
    ("catalog.view", "Ver catálogo"),
    ("catalog.manage", "Gestionar productos"),
    ("inventory.view", "Ver inventario"),
    ("inventory.adjust", "Ajustar inventario"),
    ("inventory.transfer", "Transferir inventario"),
    ("inventory.count", "Realizar conteos físicos"),
    # Ventas y POS
    ("sales.view", "Ver ventas"),
    ("sales.create", "Registrar ventas"),
    ("sales.void", "Anular ventas"),
    ("sales.discount", "Aplicar descuentos"),
    ("sales.view_cost", "Ver costos de productos"),
    ("sales.view_margin", "Ver márgenes"),
    ("pos.access", "Acceder al POS"),
    # Compras
    ("purchasing.view", "Ver compras"),
    ("purchasing.create", "Crear órdenes de compra"),
    ("purchasing.approve", "Aprobar órdenes de compra"),
    # Clientes / Proveedores
    ("customers.view", "Ver clientes"),
    ("customers.manage", "Gestionar clientes"),
    ("suppliers.view", "Ver proveedores"),
    ("suppliers.manage", "Gestionar proveedores"),
    # Caja y tesorería
    ("cash.open", "Abrir caja"),
    ("cash.close", "Cerrar caja"),
    ("cash.approve_diff", "Aprobar diferencias de caja"),
    ("treasury.view", "Ver tesorería"),
    ("treasury.move", "Realizar movimientos de tesorería"),
    # CxC / CxP
    ("receivables.view", "Ver cuentas por cobrar"),
    ("receivables.collect", "Registrar cobros"),
    ("payables.view", "Ver cuentas por pagar"),
    ("payables.pay", "Registrar pagos"),
    # Fiscal
    ("fiscal.view", "Ver documentos fiscales"),
    ("fiscal.issue", "Emitir documentos fiscales"),
    ("fiscal.credit_note", "Emitir notas de crédito"),
    # Reportes y finanzas
    ("reports.view", "Ver reportes"),
    ("reports.financial", "Ver reportes financieros"),
    ("expenses.view", "Ver gastos"),
    ("expenses.manage", "Gestionar gastos"),
    # Administración
    ("settings.manage", "Gestionar configuración"),
    ("audit.view", "Ver auditoría"),
]
