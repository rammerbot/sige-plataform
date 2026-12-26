"""Adaptadores de proveedores fiscales."""
from .base import BaseProvider
from .http_provider import HttpProvider
from .seniat_stub import SeniatStubProvider

def get_provider(provider_model):
    """Devuelve el adaptador adecuado según el tipo y config del EmissionProvider."""
    if not provider_model:
        return None
    ptype = provider_model.provider_type
    cfg = provider_model.config or {}
    if ptype == "digital":
        if cfg.get("adapter") == "seniat":
            return SeniatStubProvider(provider_model)
        return HttpProvider(provider_model)
    if ptype == "contingency":
        return None  # se emite localmente
    return None
