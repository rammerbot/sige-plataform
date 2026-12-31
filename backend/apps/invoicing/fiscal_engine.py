"""
Módulo residual — NO usar.

Toda la lógica fiscal vive en:
  apps.invoicing.services.InvoicingService
  apps.invoicing.models.DocumentSeries

Este archivo solo existe para fallar de forma explícita si queda un import antiguo.
"""
from __future__ import annotations

import warnings

warnings.warn(
    "apps.invoicing.fiscal_engine está aislado/retirado. "
    "Use apps.invoicing.services.InvoicingService.",
    DeprecationWarning,
    stacklevel=2,
)


class FiscalEngine:  # pragma: no cover
    """Eliminado. No invocar."""

    def __init__(self, *args, **kwargs):
        raise RuntimeError(
            "FiscalEngine fue retirado. Use apps.invoicing.services.InvoicingService."
        )

    def __getattr__(self, name):
        raise RuntimeError(
            f"FiscalEngine.{name} no existe. Use InvoicingService."
        )


def __getattr__(name):  # pragma: no cover
    raise AttributeError(
        f"module fiscal_engine has no attribute {name!r}; "
        "use apps.invoicing.services.InvoicingService"
    )
