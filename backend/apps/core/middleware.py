import logging
from django.conf import settings

logger = logging.getLogger(__name__)

"""
Middleware de contexto multiempresa.
Lee cabeceras X-Tenant-ID, X-Company-ID, X-Branch-ID y valida acceso del usuario.
"""
from django.utils.functional import SimpleLazyObject
from apps.core.context import (
    set_current_tenant,
    set_current_company,
    set_current_branch,
    set_current_user,
    clear_context,
)


class TenantContextMiddleware:
    """
    Establece el contexto organizacional de la petición.
    Cabeceras:
      - X-Tenant-ID
      - X-Company-ID
      - X-Branch-ID
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        clear_context()
        user = getattr(request, "user", None)
        if user is not None and getattr(user, "is_authenticated", False):
            set_current_user(user)
            self._resolve_context(request, user)
        # RLS opcional: contexto de empresa en sesión PostgreSQL
        try:
            company = getattr(request, "company", None)
            user = getattr(request, "user", None)
            bypass = bool(user and getattr(user, "is_platform_admin", False))
            apply_rls_db_context(getattr(company, "id", None), bypass=bypass)
        except Exception:
            logger.debug("middleware context skip", exc_info=True)
        response = self.get_response(request)
        clear_context()
        return response

    def _resolve_context(self, request, user):
        from apps.tenants.models import Tenant
        from apps.companies.models import Company
        from apps.branches.models import Branch
        from apps.permissions.models import UserMembership

        tenant_id = request.headers.get("X-Tenant-ID") or request.META.get("HTTP_X_TENANT_ID")
        company_id = request.headers.get("X-Company-ID") or request.META.get("HTTP_X_COMPANY_ID")
        branch_id = request.headers.get("X-Branch-ID") or request.META.get("HTTP_X_BRANCH_ID")

        # Administrador de plataforma: puede operar sin membresía
        if getattr(user, "is_platform_admin", False):
            if tenant_id:
                try:
                    tenant = Tenant.objects.get(pk=tenant_id, is_active=True)
                    set_current_tenant(tenant)
                    request.tenant = tenant
                except (Tenant.DoesNotExist, ValueError):
                    logger.debug("tenant/company/branch resolve miss", exc_info=False)
            if company_id:
                try:
                    company = Company.objects.get(pk=company_id, is_active=True)
                    set_current_company(company)
                    set_current_tenant(company.tenant)
                    request.company = company
                    request.tenant = company.tenant
                except (Company.DoesNotExist, ValueError):
                    logger.debug("tenant/company/branch resolve miss", exc_info=False)
            if branch_id:
                try:
                    branch = Branch.objects.select_related("company", "tenant").get(
                        pk=branch_id, is_active=True
                    )
                    set_current_branch(branch)
                    set_current_company(branch.company)
                    set_current_tenant(branch.tenant)
                    request.branch = branch
                    request.company = branch.company
                    request.tenant = branch.tenant
                except (Branch.DoesNotExist, ValueError):
                    logger.debug("tenant/company/branch resolve miss", exc_info=False)
            return

        # Usuario normal: validar membresía
        memberships = UserMembership.objects.filter(
            user=user, is_active=True
        ).select_related("tenant", "company", "role")

        if not memberships.exists():
            return

        tenant = None
        company = None
        branch = None

        if tenant_id:
            membership = memberships.filter(tenant_id=tenant_id).first()
            if membership:
                tenant = membership.tenant
        if not tenant:
            # Tomar el primer tenant disponible
            membership = memberships.first()
            tenant = membership.tenant if membership else None

        if tenant:
            set_current_tenant(tenant)
            request.tenant = tenant

            if company_id:
                membership = memberships.filter(
                    tenant=tenant, company_id=company_id
                ).first()
                # También permitir membresía a nivel tenant (company=null)
                if not membership:
                    tenant_level = memberships.filter(tenant=tenant, company__isnull=True).exists()
                    if tenant_level:
                        try:
                            company = Company.objects.get(
                                pk=company_id, tenant=tenant, is_active=True
                            )
                        except (Company.DoesNotExist, ValueError):
                            company = None
                else:
                    company = membership.company

            if company:
                set_current_company(company)
                request.company = company

                if branch_id:
                    try:
                        branch = Branch.objects.get(
                            pk=branch_id, company=company, is_active=True
                        )
                        set_current_branch(branch)
                        request.branch = branch
                    except (Branch.DoesNotExist, ValueError):
                        logger.debug("tenant/company/branch resolve miss", exc_info=False)

def apply_rls_db_context(company_id=None, bypass=False):
    """
    Propaga company_id a PostgreSQL para políticas RLS opcionales.
    No falla si el backend no es Postgres o RLS no está activo.
    """
    from django.db import connection
    if not getattr(settings, "SIGE_ENABLE_RLS", False):
        return
    if connection.vendor != "postgresql":
        return
    try:
        with connection.cursor() as cursor:
            if bypass:
                cursor.execute("SELECT set_config('app.bypass_rls', '1', true)")
            else:
                cursor.execute("SELECT set_config('app.bypass_rls', '0', true)")
            cursor.execute(
                "SELECT set_config('app.current_company_id', %s, true)",
                [str(company_id) if company_id else ""],
            )
    except Exception:
        logger.debug("RLS context not applied", exc_info=True)
