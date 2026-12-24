"""Cálculo y liquidación de comisiones sobre ventas confirmadas."""
from decimal import Decimal
from django.db import transaction
from django.db.models import Sum, Count, Q


class CommissionService:
    @classmethod
    @transaction.atomic
    def calculate_for_sale(cls, sale):
        from apps.sales.models import CommissionRule, CommissionEntry

        if not sale.seller_id:
            return []
        rules = (
            CommissionRule.objects.filter(company=sale.company, is_active=True)
            .filter(Q(channel=sale.channel) | Q(channel__isnull=True))
            .filter(Q(seller=sale.seller) | Q(seller__isnull=True))
            .order_by("-channel_id", "-seller_id")
        )
        entries = []
        base = sale.total or Decimal("0")
        for rule in rules:
            rate = rule.percent or Decimal("0")
            amount = (base * rate / Decimal("100")).quantize(Decimal("0.01"))
            if amount <= 0:
                continue
            entry, created = CommissionEntry.objects.get_or_create(
                company=sale.company,
                tenant=sale.tenant,
                sale=sale,
                seller=sale.seller,
                rule=rule,
                defaults={"amount": amount, "base_amount": base, "percent": rate},
            )
            if not created and entry.amount != amount:
                entry.amount = amount
                entry.base_amount = base
                entry.percent = rate
                entry.save(update_fields=["amount", "base_amount", "percent"])
            entries.append(entry)
            break  # most specific rule only
        return entries

    @classmethod
    def summary_by_seller(cls, company, date_from=None, date_to=None):
        from apps.sales.models import CommissionEntry
        qs = CommissionEntry.objects.filter(company=company)
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)
        rows = qs.values("seller_id", "seller__email").annotate(
            total=Sum("amount"), count=Count("id")
        )
        return [
            {
                "seller_id": str(r["seller_id"]),
                "email": r["seller__email"],
                "total": str(r["total"] or 0),
                "count": r["count"],
            }
            for r in rows
        ]
