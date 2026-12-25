"""
Servicios multimoneda – Spec §19 / CA-10.
- Tasas históricas (nunca se sobrescriben; solo se agregan registros).
- Conversión a moneda funcional de la empresa.
- Diferencial cambiario sobre saldos abiertos y operaciones.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from datetime import date, timedelta
from typing import Optional, Tuple

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django.core.exceptions import ValidationError

from .models import Currency, ExchangeRate, ExchangeRateService as _ModelRateHelper


class CurrencyService:
    """API de dominio para tasas y conversiones."""

    QUANT = Decimal("0.00000001")
    MONEY_QUANT = Decimal("0.0001")

    # ------------------------------------------------------------------
    # Tasas históricas
    # ------------------------------------------------------------------

    @classmethod
    def get_rate(
        cls,
        company,
        base: str,
        quote: str,
        on_date: Optional[date] = None,
        *,
        strict: bool = False,
    ) -> Decimal:
        """
        Tasa histórica: 1 base = rate quote, vigente en on_date.
        No modifica registros previos.
        """
        base = (base or "").upper()
        quote = (quote or "").upper()
        on_date = on_date or timezone.localdate()
        if base == quote:
            return Decimal("1")
        try:
            return Decimal(str(_ModelRateHelper.get_rate(company, base, quote, on_date)))
        except ValueError:
            if strict:
                raise ValidationError(
                    f"No hay tasa histórica {base}/{quote} para {on_date}."
                )
            return Decimal("0")

    @classmethod
    def get_rate_record(cls, company, base: str, quote: str, on_date: Optional[date] = None):
        """Devuelve el registro ExchangeRate usado (para auditoría)."""
        base = (base or "").upper()
        quote = (quote or "").upper()
        on_date = on_date or timezone.localdate()
        if base == quote:
            return None
        qs = ExchangeRate.objects.filter(
            company=company,
            base_currency=base,
            quote_currency=quote,
            is_active=True,
            effective_date__lte=on_date,
        ).order_by("-effective_date", "-created_at")
        rec = qs.first()
        if rec:
            return rec
        inv = ExchangeRate.objects.filter(
            company=company,
            base_currency=quote,
            quote_currency=base,
            is_active=True,
            effective_date__lte=on_date,
        ).order_by("-effective_date", "-created_at").first()
        return inv

    @classmethod
    @transaction.atomic
    def register_rate(
        cls,
        company,
        *,
        base: str,
        quote: str,
        rate,
        effective_date: Optional[date] = None,
        source: str = ExchangeRate.Source.MANUAL,
        notes: str = "",
        user=None,
        fetched_at=None,
    ) -> ExchangeRate:
        """
        Inserta una nueva tasa. Nunca actualiza una existente (Spec 19.3).
        """
        rate = Decimal(str(rate))
        if rate <= 0:
            raise ValidationError("La tasa debe ser mayor que cero.")
        base = base.upper()
        quote = quote.upper()
        if base == quote:
            raise ValidationError("Las monedas base y cotización deben ser distintas.")
        effective_date = effective_date or timezone.localdate()

        return ExchangeRate.objects.create(
            tenant=company.tenant,
            company=company,
            base_currency=base,
            quote_currency=quote,
            rate=rate,
            effective_date=effective_date,
            source=source,
            notes=notes or "",
            registered_by=user,
            fetched_at=fetched_at or timezone.now(),
            created_by=user,
        )

    # ------------------------------------------------------------------
    # Conversiones
    # ------------------------------------------------------------------

    @classmethod
    def convert(
        cls,
        amount,
        *,
        from_currency: str,
        to_currency: str,
        company,
        on_date: Optional[date] = None,
        rate: Optional[Decimal] = None,
    ) -> Tuple[Decimal, Decimal]:
        """
        Convierte amount de from_currency a to_currency.
        Retorna (converted_amount, rate_applied).
        rate_applied = unidades de to por 1 de from.
        """
        amount = Decimal(str(amount or 0))
        from_currency = (from_currency or "").upper()
        to_currency = (to_currency or "").upper()
        if from_currency == to_currency or amount == 0:
            return amount.quantize(cls.MONEY_QUANT), Decimal("1")

        if rate is not None and Decimal(str(rate)) > 0:
            applied = Decimal(str(rate))
        else:
            applied = cls.get_rate(company, from_currency, to_currency, on_date, strict=True)

        converted = (amount * applied).quantize(cls.MONEY_QUANT, rounding=ROUND_HALF_UP)
        return converted, applied

    @classmethod
    def to_functional(
        cls,
        amount,
        currency: str,
        company,
        on_date: Optional[date] = None,
        rate: Optional[Decimal] = None,
    ) -> Tuple[Decimal, Decimal, str]:
        """
        Convierte a moneda funcional de la empresa.
        Retorna (functional_amount, rate_applied, functional_currency).
        """
        functional = (
            getattr(company, "functional_currency", None)
            or getattr(getattr(company, "settings", None), "default_currency", None)
            or "VES"
        )
        functional = str(functional).upper()
        converted, applied = cls.convert(
            amount,
            from_currency=currency,
            to_currency=functional,
            company=company,
            on_date=on_date,
            rate=rate,
        )
        return converted, applied, functional

    @classmethod
    def snapshot_rate_for_sale(cls, sale) -> Decimal:
        """
        Obtiene/conserva la tasa de la venta hacia moneda funcional.
        Si ya tiene exchange_rate > 0, la respeta (no sobrescribe).
        """
        existing = Decimal(str(getattr(sale, "exchange_rate", 0) or 0))
        if existing > 0:
            return existing
        functional = (
            getattr(sale.company, "functional_currency", None) or "VES"
        ).upper()
        currency = (sale.currency or "USD").upper()
        on_date = None
        if sale.confirmed_at:
            on_date = sale.confirmed_at.date()
        try:
            rate = cls.get_rate(
                sale.company, currency, functional, on_date, strict=False
            )
            if rate > 0:
                return rate
            # Intento USD→functional si la venta está en otra moneda
            if currency != "USD":
                return cls.get_rate(
                    sale.company, "USD", functional, on_date, strict=False
                )
        except Exception:
            pass
        return Decimal("0")

    # ------------------------------------------------------------------
    # Diferencial cambiario
    # ------------------------------------------------------------------

    @classmethod
    def fx_differential(
        cls,
        amount_original,
        *,
        currency: str,
        company,
        original_rate: Decimal,
        as_of: Optional[date] = None,
    ) -> dict:
        """
        Calcula ganancia/pérdida cambiaria de un monto abierto.

        differential = amount * (rate_current - rate_original)
        en moneda funcional (quote de las tasas).

        Convención de tasas: 1 currency = rate functional.
        """
        amount_original = Decimal(str(amount_original or 0))
        original_rate = Decimal(str(original_rate or 0))
        as_of = as_of or timezone.localdate()
        functional = (getattr(company, "functional_currency", None) or "VES").upper()
        currency = (currency or "").upper()

        if amount_original == 0 or currency == functional:
            return {
                "currency": currency,
                "functional_currency": functional,
                "amount_original": str(amount_original),
                "original_rate": str(original_rate),
                "current_rate": str(original_rate or 1),
                "differential": "0",
                "direction": "none",
            }

        current = cls.get_rate(company, currency, functional, as_of, strict=False)
        if current <= 0:
            current = original_rate
        if original_rate <= 0:
            original_rate = current

        diff = (amount_original * (current - original_rate)).quantize(
            cls.MONEY_QUANT, rounding=ROUND_HALF_UP
        )
        if diff > 0:
            direction = "gain"  # la moneda extranjera vale más en funcional
        elif diff < 0:
            direction = "loss"
        else:
            direction = "none"

        return {
            "currency": currency,
            "functional_currency": functional,
            "amount_original": str(amount_original),
            "original_rate": str(original_rate),
            "current_rate": str(current),
            "differential": str(diff),
            "direction": direction,
            "as_of": as_of.isoformat(),
        }

    @classmethod
    def open_balances_fx_report(cls, company, as_of: Optional[date] = None) -> dict:
        """
        Diferencial cambiario sobre CxC y CxP abiertas no denominadas
        en moneda funcional.
        """
        as_of = as_of or timezone.localdate()
        functional = (getattr(company, "functional_currency", None) or "VES").upper()
        rows = []
        total_diff = Decimal("0")

        # Cuentas por cobrar
        try:
            from apps.receivables.models import AccountReceivable

            ar_qs = AccountReceivable.objects.filter(
                company=company,
                is_active=True,
            ).exclude(status__in=["paid", "written_off", "PAID", "WRITTEN_OFF", "cancelled"])
            for ar in ar_qs:
                cur = (ar.currency or functional).upper()
                bal = Decimal(str(ar.balance or 0))
                if bal <= 0 or cur == functional:
                    continue
                # tasa original: de la venta si existe
                orig = Decimal("0")
                sale = getattr(ar, "sale", None)
                if sale and Decimal(str(getattr(sale, "exchange_rate", 0) or 0)) > 0:
                    orig = Decimal(str(sale.exchange_rate))
                else:
                    issue = getattr(ar, "issue_date", None) or as_of
                    orig = cls.get_rate(company, cur, functional, issue, strict=False)
                fx = cls.fx_differential(
                    bal, currency=cur, company=company, original_rate=orig, as_of=as_of
                )
                fx["source"] = "receivable"
                fx["document"] = getattr(ar, "number", str(ar.id))
                rows.append(fx)
                total_diff += Decimal(fx["differential"])
        except Exception:
            pass

        # Cuentas por pagar
        try:
            from apps.payables.models import AccountPayable

            ap_qs = AccountPayable.objects.filter(
                company=company,
                is_active=True,
            ).exclude(status__in=["paid", "cancelled", "PAID", "CANCELLED"])
            for ap in ap_qs:
                cur = (ap.currency or functional).upper()
                bal = Decimal(str(ap.balance or 0))
                if bal <= 0 or cur == functional:
                    continue
                issue = getattr(ap, "issue_date", None) or as_of
                orig = cls.get_rate(company, cur, functional, issue, strict=False)
                fx = cls.fx_differential(
                    bal, currency=cur, company=company, original_rate=orig, as_of=as_of
                )
                # Para pasivos, subida de tasa = pérdida (más funcional a pagar)
                fx["differential"] = str(-Decimal(fx["differential"]))
                if Decimal(fx["differential"]) > 0:
                    fx["direction"] = "gain"
                elif Decimal(fx["differential"]) < 0:
                    fx["direction"] = "loss"
                else:
                    fx["direction"] = "none"
                fx["source"] = "payable"
                fx["document"] = getattr(ap, "number", str(ap.id))
                rows.append(fx)
                total_diff += Decimal(fx["differential"])
        except Exception:
            pass

        return {
            "as_of": as_of.isoformat(),
            "functional_currency": functional,
            "total_differential": str(total_diff.quantize(cls.MONEY_QUANT)),
            "items": rows,
            "items_count": len(rows),
        }

    @classmethod
    def sales_by_currency_report(
        cls, company, date_from=None, date_to=None, branch_id=None
    ) -> dict:
        """
        Resumen de ventas por moneda + equivalente en moneda funcional
        usando la tasa histórica de cada operación (exchange_rate snapshot).
        """
        from apps.sales.models import Sale

        today = timezone.localdate()
        if not date_to:
            date_to = today
        if not date_from:
            date_from = date_to - timedelta(days=30)

        functional = (getattr(company, "functional_currency", None) or "VES").upper()
        qs = Sale.objects.filter(
            company=company,
            is_active=True,
            status__in=["confirmed", "partial_return", "returned"],
            confirmed_at__date__gte=date_from,
            confirmed_at__date__lte=date_to,
        )
        if branch_id:
            qs = qs.filter(branch_id=branch_id)

        by_cur = {}
        functional_total = Decimal("0")
        ops = 0

        for sale in qs.iterator():
            cur = (sale.currency or functional).upper()
            total = Decimal(str(sale.total or 0))
            rate = Decimal(str(sale.exchange_rate or 0))
            if rate <= 0 and cur != functional:
                on_d = sale.confirmed_at.date() if sale.confirmed_at else date_to
                rate = cls.get_rate(company, cur, functional, on_d, strict=False)
            if cur == functional:
                rate = Decimal("1")
                func_amt = total
            else:
                func_amt = (total * rate).quantize(cls.MONEY_QUANT) if rate > 0 else Decimal("0")

            bucket = by_cur.setdefault(
                cur,
                {
                    "currency": cur,
                    "operations": 0,
                    "total_original": Decimal("0"),
                    "total_functional": Decimal("0"),
                    "total_paid": Decimal("0"),
                    "total_due": Decimal("0"),
                },
            )
            bucket["operations"] += 1
            bucket["total_original"] += total
            bucket["total_functional"] += func_amt
            bucket["total_paid"] += Decimal(str(sale.amount_paid or 0))
            bucket["total_due"] += Decimal(str(sale.amount_due or 0))
            functional_total += func_amt
            ops += 1

        currencies = []
        for cur, b in sorted(by_cur.items()):
            currencies.append(
                {
                    "currency": cur,
                    "operations": b["operations"],
                    "total_original": str(b["total_original"].quantize(cls.MONEY_QUANT)),
                    "total_functional": str(b["total_functional"].quantize(cls.MONEY_QUANT)),
                    "total_paid": str(b["total_paid"].quantize(cls.MONEY_QUANT)),
                    "total_due": str(b["total_due"].quantize(cls.MONEY_QUANT)),
                }
            )

        return {
            "date_from": date_from.isoformat(),
            "date_to": date_to.isoformat(),
            "functional_currency": functional,
            "operations": ops,
            "total_functional": str(functional_total.quantize(cls.MONEY_QUANT)),
            "by_currency": currencies,
            "basis": "historical_rate_per_sale",
        }

    @classmethod
    def rate_history(
        cls, company, base: str = "USD", quote: str = "VES", limit: int = 90
    ) -> list:
        """Historial de tasas (más reciente primero)."""
        qs = ExchangeRate.objects.filter(
            company=company,
            base_currency=base.upper(),
            quote_currency=quote.upper(),
            is_active=True,
        ).order_by("-effective_date", "-created_at")[:limit]
        return [
            {
                "id": str(r.id),
                "base_currency": r.base_currency,
                "quote_currency": r.quote_currency,
                "rate": str(r.rate),
                "effective_date": r.effective_date.isoformat() if r.effective_date else None,
                "source": r.source,
                "notes": r.notes,
            }
            for r in qs
        ]
