"""
Sub-servicio de movimientos de stock.
Extraído de inventory/services.py.
"""
from decimal import Decimal
from django.db import transaction
from rest_framework.exceptions import ValidationError


class StockMovementService:
    """Entradas, salidas y transferencias de stock."""

    @staticmethod
    def allow_negative(company) -> bool:
        from apps.companies.models import CompanySettings
        try:
            settings = CompanySettings.objects.get(company=company)
            return getattr(settings, "allow_negative_stock", False)
        except Exception:
            return False

    @classmethod
    @transaction.atomic
    def apply_in(cls, *, company, warehouse, product, quantity, unit_cost, document, user=None, variant=None):
        """Aplica una entrada de stock y actualiza el costo promedio."""
        from apps.inventory.models import StockBalance, StockMovement

        qty = Decimal(str(quantity))
        cost = Decimal(str(unit_cost or 0))

        balance, _ = StockBalance.objects.select_for_update().get_or_create(
            company=company, warehouse=warehouse, product=product, variant=variant,
            defaults={"quantity": 0, "average_cost": 0},
        )
        old_qty = Decimal(str(balance.quantity or 0))
        old_cost = Decimal(str(balance.average_cost or 0))
        new_qty = old_qty + qty
        if new_qty > 0:
            balance.average_cost = ((old_qty * old_cost) + (qty * cost)) / new_qty
        balance.quantity = new_qty
        balance.save(update_fields=["quantity", "average_cost", "updated_at"])

        StockMovement.objects.create(
            company=company, tenant=company.tenant,
            warehouse=warehouse, product=product, variant=variant,
            document=document, movement_type="in",
            quantity=qty, unit_cost=cost, balance_after=new_qty,
            created_by=user,
        )
        return balance

    @classmethod
    @transaction.atomic
    def apply_out(cls, *, company, warehouse, product, quantity, document, user=None, variant=None):
        """Aplica una salida de stock. Respeta allow_negative."""
        from apps.inventory.models import StockBalance, StockMovement

        qty = Decimal(str(quantity))
        balance = StockBalance.objects.select_for_update().filter(
            company=company, warehouse=warehouse, product=product, variant=variant
        ).first()
        if not balance:
            if not cls.allow_negative(company):
                raise ValidationError("No hay stock disponible.")
            balance = StockBalance.objects.create(
                company=company, warehouse=warehouse, product=product, variant=variant,
                quantity=0, average_cost=0,
            )

        current = Decimal(str(balance.quantity or 0))
        if current < qty and not cls.allow_negative(company):
            raise ValidationError(f"Stock insuficiente: disponible {current}, requerido {qty}.")

        balance.quantity = current - qty
        balance.save(update_fields=["quantity", "updated_at"])

        StockMovement.objects.create(
            company=company, tenant=company.tenant,
            warehouse=warehouse, product=product, variant=variant,
            document=document, movement_type="out",
            quantity=qty, unit_cost=balance.average_cost, balance_after=balance.quantity,
            created_by=user,
        )
        return balance
