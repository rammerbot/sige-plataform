import logging
logger = logging.getLogger(__name__)

"""
Resuelve tenant/company/branch desde cabeceras tras autenticación DRF.
El middleware de Django corre ANTES de JWT/force_authenticate; por eso
las vistas API deben re-resolver el contexto aquí.
"""
from apps.core.context import (
    set_current_tenant,
    set_current_company,
    set_current_branch,
    set_current_user,
)


def resolve_tenant_context(request):
    """
    Adjunta request.tenant / request.company / request.branch si faltan.
    Idempotente: no pisa valores ya resueltos.
    """
    user = getattr(request, "user", None)
    if not user or not getattr(user, "is_authenticated", False):
        return

    set_current_user(user)

    if getattr(request, "tenant", None) and (
        not request.headers.get("X-Company-ID")
        and not request.META.get("HTTP_X_COMPANY_ID")
    ):
        return

    from apps.tenants.models import Tenant
    from apps.companies.models import Company
    from apps.branches.models import Branch
    from apps.permissions.models import UserMembership

    tenant_id = request.headers.get("X-Tenant-ID") or request.META.get("HTTP_X_TENANT_ID")
    company_id = request.headers.get("X-Company-ID") or request.META.get("HTTP_X_COMPANY_ID")
    branch_id = request.headers.get("X-Branch-ID") or request.META.get("HTTP_X_BRANCH_ID")

    if getattr(user, "is_platform_admin", False):
        if tenant_id and not getattr(request, "tenant", None):
            try:
                tenant = Tenant.objects.get(pk=tenant_id, is_active=True)
                request.tenant = tenant
                set_current_tenant(tenant)
            except (Tenant.DoesNotExist, ValueError, TypeError):
                logger.debug("tenant_resolve skip", exc_info=False)
        if company_id:
            try:
                company = Company.objects.select_related("tenant").get(
                    pk=company_id, is_active=True
                )
                request.company = company
                request.tenant = company.tenant
                set_current_company(company)
                set_current_tenant(company.tenant)
            except (Company.DoesNotExist, ValueError, TypeError):
                logger.debug("tenant_resolve skip", exc_info=False)
        if branch_id:
            try:
                branch = Branch.objects.select_related("company", "tenant").get(
                    pk=branch_id, is_active=True
                )
                request.branch = branch
                request.company = branch.company
                request.tenant = branch.tenant
                set_current_branch(branch)
                set_current_company(branch.company)
                set_current_tenant(branch.tenant)
            except (Branch.DoesNotExist, ValueError, TypeError):
                logger.debug("tenant_resolve skip", exc_info=False)
        return

    memberships = UserMembership.objects.filter(
        user=user, is_active=True
    ).select_related("tenant", "company", "role")

    if not memberships.exists():
        return

    tenant = getattr(request, "tenant", None)
    if not tenant:
        if tenant_id:
            m = memberships.filter(tenant_id=tenant_id).first()
            if m:
                tenant = m.tenant
        if not tenant:
            m = memberships.first()
            tenant = m.tenant if m else None
        if tenant:
            request.tenant = tenant
            set_current_tenant(tenant)

    if not tenant:
        return

    company = getattr(request, "company", None)
    if not company and company_id:
        m = memberships.filter(tenant=tenant, company_id=company_id).first()
        if m and m.company_id:
            company = m.company
        else:
            # Membresía a nivel tenant (company null) permite cualquier empresa del tenant
            tenant_level = memberships.filter(tenant=tenant, company__isnull=True).exists()
            if tenant_level or memberships.filter(tenant=tenant).exists():
                try:
                    company = Company.objects.get(
                        pk=company_id, tenant=tenant, is_active=True
                    )
                except (Company.DoesNotExist, ValueError, TypeError):
                    company = None
                # También permitir si tiene membresía explícita a esa empresa
                if not company:
                    m2 = memberships.filter(company_id=company_id).first()
                    if m2:
                        company = m2.company
        if company:
            request.company = company
            set_current_company(company)

    if getattr(request, "company", None) and branch_id and not getattr(request, "branch", None):
        try:
            branch = Branch.objects.get(
                pk=branch_id, company=request.company, is_active=True
            )
            request.branch = branch
            set_current_branch(branch)
        except (Branch.DoesNotExist, ValueError, TypeError):
            logger.debug("tenant_resolve skip", exc_info=False)
