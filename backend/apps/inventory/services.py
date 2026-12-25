"""
Servicios de dominio de inventario.
Toda modificación de stock pasa por aquí (RB-002, RB-005, RB-006, RB-008, RB-012).
Nunca usar float; siempre Decimal.
"""
import uuid
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError

from apps.inventory.models import (
    StockBalance,
    StockDocument,
    StockDocumentLine,
    StockMovement,
    StockTransfer,
    StockTransferLine,
    StockAdjustment,
    StockAlert,
)
from apps.companies.models import CompanySettings


class InsufficientStockError(ValidationError):
    pass


class InventoryService:
    """Operaciones atómicas sobre existencias y kardex."""

    @staticmethod
    def _get_or_create_balance(company, warehouse, product, variant=None):
        balance, _ = StockBalance.objects.select_for_update(of=("self",)).get_or_create(
            company=company,
            tenant=company.tenant,
            warehouse=warehouse,
            product=product,
            variant=variant,
            defaults={
                "quantity_on_hand": Decimal("0"),
                "avg_cost": product.cost or Decimal("0"),
            },
        )
        return balance

    @staticmethod
    def _allow_negative(company):
        try:
            return bool(company.settings.allow_negative_stock)
        except CompanySettings.DoesNotExist:
            return False

    @classmethod
    @transaction.atomic
    def apply_document(cls, document: StockDocument, user=None):
        """
        Confirma un documento de inventario y genera movimientos de kardex.
        Idempotente respecto al status: solo procesa si está en draft.
        """
        if document.status == StockDocument.STATUS_CONFIRMED:
            return document
        if document.status == StockDocument.STATUS_CANCELLED:
            raise ValidationError("No se puede confirmar un documento anulado.")

        document = StockDocument.objects.select_for_update(of=("self",)).get(pk=document.pk)
        lines = list(document.lines.select_related("product", "variant"))
        if not lines:
            raise ValidationError("El documento no tiene líneas.")

        company = document.company
        now = timezone.now()

        for line in lines:
            product = line.product
            if not product.is_inventoriable:
                continue  # servicios / no inventariables no mueven stock

            qty = Decimal(line.quantity)
            unit_cost = Decimal(line.unit_cost)

            if document.document_type in (
                StockDocument.TYPE_TRANSFER,
            ) and document.warehouse_id and document.warehouse_dest_id:
                # Transferencia: salida origen + entrada destino (RB-012)
                cls._move_out(
                    company=company,
                    warehouse=document.warehouse,
                    product=product,
                    variant=line.variant,
                    quantity=qty,
                    unit_cost=unit_cost,
                    document=document,
                    document_line=line,
                    reason=document.reason or "Transferencia salida",
                    movement_date=now,
                    user=user,
                )
                cls._move_in(
                    company=company,
                    warehouse=document.warehouse_dest,
                    product=product,
                    variant=line.variant,
                    quantity=qty,
                    unit_cost=unit_cost,
                    document=document,
                    document_line=line,
                    reason=document.reason or "Transferencia entrada",
                    movement_date=now,
                    user=user,
                )
            elif document.document_type in (
                StockDocument.TYPE_SALE,
                StockDocument.TYPE_RETURN_SUPPLIER,
                StockDocument.TYPE_CONSUMPTION,
                StockDocument.TYPE_DAMAGE,
                StockDocument.TYPE_EXPIRY,
            ):
                cls._move_out(
                    company=company,
                    warehouse=document.warehouse,
                    product=product,
                    variant=line.variant,
                    quantity=qty,
                    unit_cost=unit_cost,
                    document=document,
                    document_line=line,
                    reason=document.reason,
                    movement_date=now,
                    user=user,
                )
            else:
                # Entradas: initial, adjustment positivo, purchase, return_customer, production, count
                # Ajustes: la cantidad en línea se interpreta como delta (puede ser salida vía tipo)
                if document.document_type == StockDocument.TYPE_ADJUSTMENT:
                    # Convención: quantity siempre positiva; el signo lo define un campo notes o se usa movimiento según balance
                    # Para simplicidad: adjustment siempre aplica delta = quantity con dirección según unit_cost sign? 
                    # Mejor: quantity positiva = entrada de ajuste; para salida usar document_type damage/consumption
                    cls._move_in(
                        company=company,
                        warehouse=document.warehouse,
                        product=product,
                        variant=line.variant,
                        quantity=qty,
                        unit_cost=unit_cost,
                        document=document,
                        document_line=line,
                        reason=document.reason or "Ajuste",
                        movement_date=now,
                        user=user,
                    )
                else:
                    cls._move_in(
                        company=company,
                        warehouse=document.warehouse,
                        product=product,
                        variant=line.variant,
                        quantity=qty,
                        unit_cost=unit_cost,
                        document=document,
                        document_line=line,
                        reason=document.reason,
                        movement_date=now,
                        user=user,
                    )

        document.status = StockDocument.STATUS_CONFIRMED
        document.confirmed_at = now
        if user:
            document.confirmed_by = user
        document.save(update_fields=["status", "confirmed_at", "confirmed_by", "updated_at"])
        return document

    @classmethod
    def _move_in(
        cls, *, company, warehouse, product, variant, quantity, unit_cost,
        document, document_line, reason, movement_date, user=None
    ):
        quantity = Decimal(quantity)
        unit_cost = Decimal(unit_cost)
        balance = cls._get_or_create_balance(company, warehouse, product, variant)
        before = balance.quantity_on_hand
        after = before + quantity

        # Promedio ponderado
        if after > 0:
            total_value = (before * balance.avg_cost) + (quantity * unit_cost)
            balance.avg_cost = (total_value / after).quantize(Decimal("0.000001"))
        balance.quantity_on_hand = after
        balance.save(update_fields=["quantity_on_hand", "avg_cost", "updated_at"])

        StockMovement.objects.create(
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
            total_cost=quantity * unit_cost,
            balance_before=before,
            balance_after=after,
            reason=reason or "",
            movement_date=movement_date,
            created_by=user,
        )
        cls._refresh_alerts(company, warehouse, product, variant, balance)

    @classmethod
    def _move_out(
        cls, *, company, warehouse, product, variant, quantity, unit_cost,
        document, document_line, reason, movement_date, user=None
    ):
        quantity = Decimal(quantity)
        balance = cls._get_or_create_balance(company, warehouse, product, variant)
        before = balance.quantity_on_hand
        after = before - quantity

        if after < 0 and not cls._allow_negative(company):
            raise InsufficientStockError(
                f"Stock insuficiente para {product.sku} en {warehouse.code}. "
                f"Disponible: {before}, solicitado: {quantity}."
            )

        # Costo de salida: promedio actual (histórico queda en el movimiento)
        cost = Decimal(unit_cost) if unit_cost else balance.avg_cost
        balance.quantity_on_hand = after
        balance.save(update_fields=["quantity_on_hand", "updated_at"])

        StockMovement.objects.create(
            tenant=company.tenant,
            company=company,
            document=document,
            document_line=document_line,
            product=product,
            variant=variant,
            warehouse=warehouse,
            direction=StockMovement.DIRECTION_OUT,
            quantity=quantity,
            unit_cost=cost,
            total_cost=quantity * cost,
            balance_before=before,
            balance_after=after,
            reason=reason or "",
            movement_date=movement_date,
            created_by=user,
        )
        cls._refresh_alerts(company, warehouse, product, variant, balance)

    @classmethod
    def _refresh_alerts(cls, company, warehouse, product, variant, balance):
        """Genera/resuelve alertas de stock mínimo y agotado (spec 9.7)."""
        available = balance.quantity_available
        # Resolver alertas previas no resueltas del mismo tipo
        qs = StockAlert.objects.filter(
            company=company, product=product, variant=variant,
            warehouse=warehouse, is_resolved=False,
        )
        if available > 0:
            qs.filter(alert_type=StockAlert.TYPE_OUT_OF_STOCK).update(
                is_resolved=True, resolved_at=timezone.now()
            )
        if available >= product.min_stock:
            qs.filter(alert_type=StockAlert.TYPE_MIN_STOCK).update(
                is_resolved=True, resolved_at=timezone.now()
            )

        if available <= 0:
            StockAlert.objects.get_or_create(
                company=company,
                tenant=company.tenant,
                product=product,
                variant=variant,
                warehouse=warehouse,
                alert_type=StockAlert.TYPE_OUT_OF_STOCK,
                is_resolved=False,
                defaults={"message": f"{product.sku} agotado en {warehouse.code}"},
            )
        elif available < product.min_stock:
            StockAlert.objects.get_or_create(
                company=company,
                tenant=company.tenant,
                product=product,
                variant=variant,
                warehouse=warehouse,
                alert_type=StockAlert.TYPE_MIN_STOCK,
                is_resolved=False,
                defaults={
                    "message": (
                        f"{product.sku} bajo mínimo en {warehouse.code}: "
                        f"{available} < {product.min_stock}"
                    )
                },
            )
        if available < 0:
            StockAlert.objects.get_or_create(
                company=company,
                tenant=company.tenant,
                product=product,
                variant=variant,
                warehouse=warehouse,
                alert_type=StockAlert.TYPE_NEGATIVE,
                is_resolved=False,
                defaults={"message": f"{product.sku} con stock negativo en {warehouse.code}"},
            )

    @classmethod
    @transaction.atomic
    def create_initial_stock(cls, *, company, warehouse, product, quantity, unit_cost, user=None, variant=None):
        """Inventario inicial (entrada con documento)."""
        from datetime import date

        doc = StockDocument.objects.create(
            tenant=company.tenant,
            company=company,
            document_type=StockDocument.TYPE_INITIAL,
            number=f"INI-{uuid.uuid4().hex[:16]}",  # max 20 chars, unique
            status=StockDocument.STATUS_DRAFT,
            branch=warehouse.branch,
            warehouse=warehouse,
            document_date=date.today(),
            reason="Inventario inicial",
            created_by=user,
        )
        StockDocumentLine.objects.create(
            tenant=company.tenant,
            company=company,
            document=doc,
            product=product,
            variant=variant,
            quantity=Decimal(quantity),
            unit_cost=Decimal(unit_cost),
        )
        return cls.apply_document(doc, user=user)

    @classmethod
    @transaction.atomic
    def confirm_transfer(cls, transfer: StockTransfer, user=None):
        """
        Envía transferencia: descuenta origen, marca en tránsito / recibe destino.
        RB-012: no es compra ni venta.
        """
        from datetime import date

        transfer = StockTransfer.objects.select_for_update(of=("self",)).get(pk=transfer.pk)
        if transfer.status not in (StockTransfer.STATUS_DRAFT,):
            raise ValidationError("Solo se pueden confirmar transferencias en borrador.")

        lines = list(transfer.lines.select_related("product", "variant"))
        if not lines:
            raise ValidationError("La transferencia no tiene líneas.")

        company = transfer.company
        doc = StockDocument.objects.create(
            tenant=company.tenant,
            company=company,
            document_type=StockDocument.TYPE_TRANSFER,
            number=f"TR-{transfer.number}",
            status=StockDocument.STATUS_DRAFT,
            branch=transfer.warehouse_from.branch,
            warehouse=transfer.warehouse_from,
            warehouse_dest=transfer.warehouse_to,
            document_date=transfer.transfer_date or date.today(),
            reason=f"Transferencia {transfer.number}",
            created_by=user,
        )
        for line in lines:
            StockDocumentLine.objects.create(
                tenant=company.tenant,
                company=company,
                document=doc,
                product=line.product,
                variant=line.variant,
                quantity=line.quantity,
                unit_cost=line.unit_cost,
            )
        cls.apply_document(doc, user=user)
        transfer.stock_document_out = doc
        transfer.status = StockTransfer.STATUS_RECEIVED  # simplificado: salida+entrada atómicas
        transfer.save(update_fields=["stock_document_out", "status", "updated_at"])
        return transfer


# ---------------------------------------------------------------------------
# Bloque A – Inventario físico, lotes, series, alertas
# ---------------------------------------------------------------------------

class PhysicalCountService:
    """Spec 9.6 – sesión de inventario físico."""

    @staticmethod
    def _next_number(company):
        from apps.inventory.models import StockCount
        n = StockCount.objects.filter(company=company).count() + 1
        return f"CNT-{n:06d}"

    @classmethod
    @transaction.atomic
    def open_session(cls, company, warehouse, count_date, user, notes="", product_ids=None):
        from apps.inventory.models import StockCount, StockCountLine, StockBalance
        session = StockCount.objects.create(
            tenant=company.tenant,
            company=company,
            number=cls._next_number(company),
            warehouse=warehouse,
            count_date=count_date,
            notes=notes or "",
            status=StockCount.STATUS_OPEN,
        )
        balances = StockBalance.objects.filter(company=company, warehouse=warehouse)
        if product_ids:
            balances = balances.filter(product_id__in=product_ids)
        for bal in balances.select_related("product"):
            StockCountLine.objects.create(
                tenant=company.tenant,
                company=company,
                stock_count=session,
                product=bal.product,
                variant=bal.variant,
                system_quantity=bal.quantity_on_hand,
            )
        return session

    @classmethod
    def record_count(cls, line, counted_quantity):
        from decimal import Decimal
        qty = Decimal(str(counted_quantity))
        line.counted_quantity = qty
        line.difference = qty - line.system_quantity
        line.save(update_fields=["counted_quantity", "difference", "updated_at"])
        if line.stock_count.status == line.stock_count.STATUS_OPEN:
            line.stock_count.status = line.stock_count.STATUS_COUNTING
            line.stock_count.save(update_fields=["status", "updated_at"])
        return line

    @classmethod
    def submit_for_review(cls, session):
        session.status = session.STATUS_REVIEW
        session.save(update_fields=["status", "updated_at"])
        return session

    @classmethod
    @transaction.atomic
    def approve_and_adjust(cls, session, user):
        """Genera documento de ajuste TYPE_COUNT por diferencias y confirma."""
        from apps.inventory.models import StockDocument, StockDocumentLine, StockCount
        from django.utils import timezone

        if session.status not in (session.STATUS_REVIEW, session.STATUS_COUNTING):
            raise ValueError("La sesión debe estar en conteo o revisión.")
        lines = list(session.lines.exclude(counted_quantity__isnull=True))
        diffs = [l for l in lines if l.difference and l.difference != 0]
        if diffs:
            branch = session.warehouse.branch
            overs = [l for l in diffs if l.difference > 0]
            shorts = [l for l in diffs if l.difference < 0]
            if overs:
                doc = StockDocument.objects.create(
                    tenant=session.tenant, company=session.company,
                    document_type=StockDocument.TYPE_ADJUSTMENT,
                    number=f"ADJ-O-{session.number}", status=StockDocument.STATUS_DRAFT,
                    branch=branch, warehouse=session.warehouse, document_date=session.count_date,
                    notes=f"Sobrante inventario físico {session.number}", created_by=user,
                )
                for line in overs:
                    StockDocumentLine.objects.create(
                        tenant=session.tenant, company=session.company, document=doc,
                        product=line.product, variant=line.variant,
                        quantity=abs(line.difference), unit_cost=Decimal("0"),
                        notes=f"Sist={line.system_quantity} Cont={line.counted_quantity}",
                    )
                InventoryService.apply_document(doc, user=user)
            if shorts:
                doc = StockDocument.objects.create(
                    tenant=session.tenant, company=session.company,
                    document_type=StockDocument.TYPE_DAMAGE,
                    number=f"ADJ-S-{session.number}", status=StockDocument.STATUS_DRAFT,
                    branch=branch, warehouse=session.warehouse, document_date=session.count_date,
                    notes=f"Faltante inventario físico {session.number}", created_by=user,
                )
                for line in shorts:
                    StockDocumentLine.objects.create(
                        tenant=session.tenant, company=session.company, document=doc,
                        product=line.product, variant=line.variant,
                        quantity=abs(line.difference), unit_cost=Decimal("0"),
                        notes=f"Sist={line.system_quantity} Cont={line.counted_quantity}",
                    )
                InventoryService.apply_document(doc, user=user)
        session.status = session.STATUS_APPROVED
        session.approved_at = timezone.now()
        session.approved_by = user
        session.save(update_fields=["status", "approved_at", "approved_by", "updated_at"])
        return session




class AlertService:
    """Spec 9.7 – generación de alertas de inventario."""

    @classmethod
    def refresh_for_company(cls, company, warehouse=None):
        from apps.inventory.models import StockBalance, StockAlert, ProductLot
        from django.utils import timezone
        from datetime import timedelta

        created = []
        qs = StockBalance.objects.filter(company=company).select_related("product", "warehouse")
        if warehouse:
            qs = qs.filter(warehouse=warehouse)

        for bal in qs:
            product = bal.product
            if not product:
                continue
            min_stock = getattr(product, "min_stock", None) or Decimal("0")
            qty = bal.quantity_on_hand

            def _ensure(alert_type, message):
                exists = StockAlert.objects.filter(
                    company=company, product=product, warehouse=bal.warehouse,
                    alert_type=alert_type, is_resolved=False, is_active=True,
                ).exists()
                if not exists:
                    obj = StockAlert.objects.create(
                        tenant=company.tenant,
                        company=company,
                        product=product,
                        warehouse=bal.warehouse,
                        alert_type=alert_type,
                        message=message,
                    )
                    created.append(obj)

            if qty <= 0 and getattr(product, "track_inventory", True):
                _ensure(StockAlert.TYPE_OUT_OF_STOCK, f"{product.sku} agotado en {bal.warehouse.code}")
            elif min_stock > 0 and qty <= min_stock:
                _ensure(StockAlert.TYPE_MIN_STOCK, f"{product.sku} bajo mínimo ({qty}/{min_stock})")

        soon = timezone.localdate() + timedelta(days=30)
        today = timezone.localdate()
        lots = ProductLot.objects.filter(
            company=company, is_active=True, expires_at__isnull=False
        )
        if warehouse:
            lots = lots.filter(warehouse=warehouse)
        for lot in lots:
            if lot.expires_at < today:
                atype, msg = StockAlert.TYPE_EXPIRED, f"Lote {lot.lot_number} vencido ({lot.expires_at})"
            elif lot.expires_at <= soon:
                atype, msg = StockAlert.TYPE_EXPIRING, f"Lote {lot.lot_number} vence {lot.expires_at}"
            else:
                continue
            exists = StockAlert.objects.filter(
                company=company, product=lot.product, warehouse=lot.warehouse,
                alert_type=atype, is_resolved=False, is_active=True,
            ).exists()
            if not exists:
                created.append(StockAlert.objects.create(
                    tenant=company.tenant, company=company, product=lot.product,
                    warehouse=lot.warehouse, alert_type=atype, message=msg,
                ))
        return created

    @classmethod
    def resolve(cls, alert, user=None):
        from django.utils import timezone
        alert.is_resolved = True
        alert.resolved_at = timezone.now()
        alert.save(update_fields=["is_resolved", "resolved_at", "updated_at"])
        return alert
