"""
Servicio de movimientos de stock.
Extraído de InventoryService para aislar la lógica de entrada/salida y promedio ponderado.
"""
from decimal import Decimal
from django.db import transaction
from django.utils import timezone

from django.core.exceptions import ValidationError

from apps.inventory.models import (
    StockBalance,
    StockDocument,
    StockDocumentLine,
    StockMovement,
)



class InsufficientStockError(ValidationError):
    pass


class StockMovementService:
    """Aplicación atómica de movimientos de inventario."""

    @staticmethod
    def get_or_create_balance(company, warehouse, product, variant=None):
        balance, _ = StockBalance.objects.get_or_create(
            company=company,
            warehouse=warehouse,
            product=product,
            variant=variant,
            defaults={"tenant": company.tenant, "quantity_on_hand": Decimal("0"), "avg_cost": Decimal("0")},
        )
        return balance

    @classmethod
    @transaction.atomic
    def move_in(
        cls, *, company, warehouse, product, variant, quantity, unit_cost,
        document=None, document_line=None, reason="", movement_date=None, user=None, lot=None,
    ):
        quantity = Decimal(quantity)
        unit_cost = Decimal(unit_cost)
        balance = cls.get_or_create_balance(company, warehouse, product, variant)
        before = balance.quantity_on_hand
        after = before + quantity

        if after > 0:
            total_value = (before * balance.avg_cost) + (quantity * unit_cost)
            balance.avg_cost = (total_value / after).quantize(Decimal("0.000001"))
        balance.quantity_on_hand = after
        balance.save(update_fields=["quantity_on_hand", "avg_cost", "updated_at"])

        movement = StockMovement.objects.create(
            tenant=company.tenant,
            company=company,
            document=document,
            document_line=document_line,
            product=product,
            variant=variant,
            warehouse=warehouse,
            direction=StockMovement.DIRECTION_IN,
            quantity=quantity,
            unit_cost=unit_cost,
            balance_before=before,
            balance_after=after,
            reason=reason or "",
            movement_date=movement_date or timezone.now().date(),
            created_by=user,
            lot=lot,
        )
        return movement

    @classmethod
    @transaction.atomic
    def move_out(
        cls, *, company, warehouse, product, variant, quantity, unit_cost=None,
        document=None, document_line=None, reason="", movement_date=None, user=None, lot=None,
        allow_negative=False,
    ):
        quantity = Decimal(quantity)
        balance = cls.get_or_create_balance(company, warehouse, product, variant)
        before = balance.quantity_on_hand
        after = before - quantity

        if after < 0 and not allow_negative:
            raise InsufficientStockError(
                f"Stock insuficiente para {product}: disponible {before}, solicitado {quantity}."
            )

        cost = unit_cost if unit_cost is not None else balance.avg_cost
        balance.quantity_on_hand = after
        balance.save(update_fields=["quantity_on_hand", "updated_at"])

        movement = StockMovement.objects.create(
            tenant=company.tenant,
            company=company,
            document=document,
            document_line=document_line,
            product=product,
            variant=variant,
            warehouse=warehouse,
            direction=StockMovement.DIRECTION_OUT,
            quantity=quantity,
            unit_cost=Decimal(str(cost)),
            balance_before=before,
            balance_after=after,
            reason=reason or "",
            movement_date=movement_date or timezone.now().date(),
            created_by=user,
            lot=lot,
        )
        return movement
