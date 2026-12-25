"""Monedas y tasas – incluye consulta a tasa BCV (oficial)."""
import json
import urllib.request
from decimal import Decimal, InvalidOperation
from datetime import date

from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from apps.catalog.views import CompanyScopedMixin
from apps.core.tenant_resolve import resolve_tenant_context
from apps.core.permissions import IsAuthenticatedAndActive
from .models import Currency, ExchangeRate
from .serializers import CurrencySerializer, ExchangeRateSerializer


class CurrencyViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CurrencySerializer
    permission_classes = [IsAuthenticated]
    queryset = Currency.objects.filter(is_active=True)


class ExchangeRateViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = ExchangeRateSerializer
    search_fields = ["base_currency", "quote_currency"]

    def get_queryset(self):
        resolve_tenant_context(self.request)
        return self.get_company_queryset(ExchangeRate.objects.filter(is_active=True))


def _fetch_bcv_usd_ves() -> dict:
    """
    Consulta fuentes públicas de la tasa oficial USD/VES (estilo BCV).
    Devuelve { rate, source, fetched_at, raw? }.
    """
    sources = [
        # API comunitaria basada en BCV
        ("https://ve.dolarapi.com/v1/dolares/oficial", "dolarapi-oficial"),
        ("https://api.dolarito.ar/v1/venezuela/oficial", "dolarito"),
    ]
    last_err = None
    for url, source_name in sources:
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "SIGE-RammerBot/1.0", "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            rate = None
            # dolarapi: { "promedio": 36.5, ... } or promedio in nested
            if isinstance(payload, dict):
                for key in ("promedio", "rate", "valor", "price", "average"):
                    if key in payload and payload[key] is not None:
                        rate = payload[key]
                        break
                if rate is None and "monitors" in payload:
                    # alternative shapes
                    pass
            if rate is None and isinstance(payload, list) and payload:
                item = payload[0]
                if isinstance(item, dict):
                    for key in ("promedio", "rate", "valor", "price"):
                        if key in item:
                            rate = item[key]
                            break
            if rate is None:
                raise ValueError(f"No se pudo parsear tasa desde {source_name}")
            rate_d = Decimal(str(rate)).quantize(Decimal("0.0001"))
            if rate_d <= 0:
                raise ValueError("Tasa inválida")
            return {
                "rate": str(rate_d),
                "base_currency": "USD",
                "quote_currency": "VES",
                "source": f"bcv:{source_name}",
                "fetched_at": timezone.now().isoformat(),
                "effective_date": date.today().isoformat(),
            }
        except Exception as e:
            last_err = e
            continue
    raise ValidationError(f"No se pudo obtener tasa BCV: {last_err}")


@api_view(["GET"])
@permission_classes([IsAuthenticatedAndActive])
def bcv_rate(request):
    """
    GET /api/v1/currencies/bcv-rate/
    Tasa oficial USD → VES. Si falla la red, usa última tasa guardada en BD.
    Query: ?persist=1 para guardar en ExchangeRate de la empresa.
    """
    resolve_tenant_context(request)
    persist = request.query_params.get("persist") in ("1", "true", "yes")
    company = getattr(request, "company", None)

    try:
        data = _fetch_bcv_usd_ves()
        data["live"] = True
        if persist and company:
            ExchangeRate.objects.create(
                company=company,
                tenant=company.tenant,
                base_currency="USD",
                quote_currency="VES",
                rate=Decimal(data["rate"]),
                effective_date=date.today(),
                source=data["source"],
                fetched_at=timezone.now(),
                notes="Consulta automática BCV",
            )
        return Response(data)
    except Exception as e:
        # Fallback BD
        qs = ExchangeRate.objects.filter(
            base_currency="USD", quote_currency="VES", is_active=True
        )
        if company:
            qs = qs.filter(company=company)
        last = qs.order_by("-effective_date", "-created_at").first()
        if last:
            return Response(
                {
                    "rate": str(last.rate),
                    "base_currency": "USD",
                    "quote_currency": "VES",
                    "source": last.source or "db",
                    "fetched_at": (last.fetched_at or last.created_at).isoformat()
                    if (last.fetched_at or last.created_at)
                    else None,
                    "effective_date": last.effective_date.isoformat()
                    if last.effective_date
                    else None,
                    "live": False,
                    "warning": f"BCV no disponible ({e}); usando tasa almacenada.",
                }
            )
        return Response(
            {
                "detail": f"No hay tasa BCV ni registro local: {e}",
                "rate": None,
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
