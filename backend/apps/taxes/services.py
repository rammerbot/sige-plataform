"""Cálculo de impuestos según reglas vigentes (sin hardcode de alícuotas)."""
from decimal import Decimal
from django.db.models import Q
from django.utils import timezone
from .models import TaxRate


class TaxEngine:
    @staticmethod
    def get_applicable_rate(company, tax_rate_id=None, tax_code=None, on_date=None):
        on_date = on_date or timezone.localdate()
        qs = TaxRate.objects.filter(
            company=company, is_active=True, valid_from__lte=on_date
        ).filter(Q(valid_to__isnull=True) | Q(valid_to__gte=on_date))
        if tax_rate_id:
            return qs.filter(pk=tax_rate_id).first()
        if tax_code:
            return qs.filter(code=tax_code).order_by("-valid_from").first()
        return qs.filter(is_default=True).order_by("-valid_from").first()

    @staticmethod
    def compute_line(quantity, unit_price, discount_percent, tax_rate_percent):
        qty = Decimal(quantity)
        price = Decimal(unit_price)
        disc = Decimal(discount_percent or 0)
        rate = Decimal(tax_rate_percent or 0)
        gross = qty * price
        discount = (gross * disc / Decimal("100")).quantize(Decimal("0.0001"))
        taxable_base = gross - discount
        tax_amount = (taxable_base * rate / Decimal("100")).quantize(Decimal("0.0001"))
        total = taxable_base + tax_amount
        return {
            "gross": gross,
            "discount": discount,
            "taxable_base": taxable_base,
            "tax_amount": tax_amount,
            "total": total,
            "rate_percent": rate,
        }
