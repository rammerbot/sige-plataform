"""
Contexto de request: tenant / company / branch activos.
Se propaga vía contextvars y middleware.
"""
from contextvars import ContextVar
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from apps.tenants.models import Tenant
    from apps.companies.models import Company
    from apps.branches.models import Branch
    from apps.accounts.models import User

_current_tenant: ContextVar[Optional["Tenant"]] = ContextVar("current_tenant", default=None)
_current_company: ContextVar[Optional["Company"]] = ContextVar("current_company", default=None)
_current_branch: ContextVar[Optional["Branch"]] = ContextVar("current_branch", default=None)
_current_user: ContextVar[Optional["User"]] = ContextVar("current_user", default=None)


def get_current_tenant():
    return _current_tenant.get()


def set_current_tenant(tenant):
    return _current_tenant.set(tenant)


def get_current_company():
    return _current_company.get()


def set_current_company(company):
    return _current_company.set(company)


def get_current_branch():
    return _current_branch.get()


def set_current_branch(branch):
    return _current_branch.set(branch)


def get_current_user():
    return _current_user.get()


def set_current_user(user):
    return _current_user.set(user)


def clear_context():
    _current_tenant.set(None)
    _current_company.set(None)
    _current_branch.set(None)
    _current_user.set(None)
