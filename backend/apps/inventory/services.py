from __future__ import annotations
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
    ProductLot,
    SerialNumber,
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
        document, document_line, reason, movement_date, user=None, lot=None,
        serial_codes=None,
    ):
        quantity = Decimal(quantity)
        unit_cost = Decimal(unit_cost)
        if lot is None and document_line is not None:
            lot = getattr(document_line, "lot", None)

        balance = cls._get_or_create_balance(company, warehouse, product, variant)
        before = balance.quantity_on_hand
        after = before + quantity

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
            lot=lot,
            reason=reason or "",
            movement_date=movement_date,
            created_by=user,
        )

        if lot is not None:
            ProductLot.objects.filter(pk=lot.pk).update(
                quantity=(Decimal(str(lot.quantity or 0)) + quantity),
                warehouse=warehouse,
            )
            lot.refresh_from_db(fields=["quantity", "warehouse"])

        codes = list(serial_codes or [])
        if not codes and document_line is not None:
            notes = (getattr(document_line, "notes", None) or "").strip()
            if notes.lower().startswith("serials:"):
                codes = [c.strip() for c in notes[8:].split(",") if c.strip()]
        if codes:
            LotSerialService.register_serials_in(
                company=company,
                product=product,
                variant=variant,
                warehouse=warehouse,
                lot=lot,
                serial_codes=codes,
            )

        cls._refresh_alerts(company, warehouse, product, variant, balance)

    @classmethod
    def _move_out(
        cls, *, company, warehouse, product, variant, quantity, unit_cost,
        document, document_line, reason, movement_date, user=None, lot=None,
        serial_codes=None,
    ):
        """
        Salida de stock. Si el producto controla lotes y no se indica lote,
        aplica FEFO (First Expired, First Out) repartiendo la cantidad.
        """
        quantity = Decimal(quantity)
        balance = cls._get_or_create_balance(company, warehouse, product, variant)
        before = balance.quantity_on_hand
        after = before - quantity

        if after < 0 and not cls._allow_negative(company):
            raise InsufficientStockError(
                f"Stock insuficiente para {product.sku} en {warehouse.code}. "
                f"Disponible: {before}, solicitado: {quantity}."
            )

        cost = Decimal(unit_cost) if unit_cost else balance.avg_cost
        track_lots = bool(getattr(product, "track_lots", False))
        track_serials = bool(getattr(product, "track_serials", False))

        # Lote explícito en línea
        if lot is None and document_line is not None:
            lot = getattr(document_line, "lot", None)

        allocations = []  # (lot|None, qty, serials)
        if track_lots and lot is None:
            allocations = LotSerialService.allocate_fefo(
                company=company,
                warehouse=warehouse,
                product=product,
                variant=variant,
                quantity=quantity,
            )
        elif lot is not None:
            allocations = [(lot, quantity, list(serial_codes or []))]
        else:
            allocations = [(None, quantity, list(serial_codes or []))]

        # Si hay series en notes
        if track_serials and document_line is not None and not any(a[2] for a in allocations):
            notes = (getattr(document_line, "notes", None) or "").strip()
            if notes.lower().startswith("serials:"):
                codes = [c.strip() for c in notes[8:].split(",") if c.strip()]
                if codes and len(allocations) == 1:
                    allocations = [(allocations[0][0], allocations[0][1], codes)]

        remaining_balance_before = before
        for alloc_lot, alloc_qty, alloc_serials in allocations:
            alloc_qty = Decimal(str(alloc_qty))
            line_after = remaining_balance_before - alloc_qty
            StockMovement.objects.create(
                tenant=company.tenant,
                company=company,
                document=document,
                document_line=document_line,
                product=product,
                variant=variant,
                warehouse=warehouse,
                direction=StockMovement.DIRECTION_OUT,
                quantity=alloc_qty,
                unit_cost=cost,
                total_cost=alloc_qty * cost,
                balance_before=remaining_balance_before,
                balance_after=line_after,
                lot=alloc_lot,
                reason=reason or "",
                movement_date=movement_date,
                created_by=user,
            )
            remaining_balance_before = line_after

            if alloc_lot is not None:
                # decrementar lote con lock
                locked = ProductLot.objects.select_for_update(of=("self",)).get(pk=alloc_lot.pk)
                new_q = Decimal(str(locked.quantity or 0)) - alloc_qty
                if new_q < 0 and not cls._allow_negative(company):
                    raise InsufficientStockError(
                        f"Lote {locked.lot_number} sin cantidad suficiente "
                        f"(disp={locked.quantity}, req={alloc_qty})."
                    )
                locked.quantity = max(new_q, Decimal("0"))
                locked.save(update_fields=["quantity", "updated_at"])

            if alloc_serials:
                LotSerialService.consume_serials(
                    company=company,
                    product=product,
                    serial_codes=alloc_serials,
                    warehouse=warehouse,
                )
            elif track_serials and alloc_qty > 0 and not alloc_serials:
                # Auto-consume N series en stock (orden por serial)
                LotSerialService.consume_serials_auto(
                    company=company,
                    product=product,
                    variant=variant,
                    warehouse=warehouse,
                    quantity=int(alloc_qty),
                    lot=alloc_lot,
                )

        balance.quantity_on_hand = after
        balance.save(update_fields=["quantity_on_hand", "updated_at"])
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
        # Audit will be logged after document creation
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
    """
    Spec 9.6 – Inventario físico con aprobación y generación de ajustes.
    Flujo: open → counting → review → approved (ajustes kardex) | cancelled
    """

    @staticmethod
    def _next_number(company):
        from apps.inventory.models import StockCount
        n = StockCount.objects.filter(company=company).count() + 1
        return f"CNT-{n:06d}"

    @classmethod
    @transaction.atomic
    def open_session(cls, company, warehouse, count_date, user, notes="", product_ids=None):
        from apps.inventory.models import StockCount, StockCountLine, StockBalance
        from datetime import date as date_cls

        if isinstance(count_date, str):
            count_date = date_cls.fromisoformat(count_date)

        # Evitar dos sesiones abiertas en el mismo almacén
        open_statuses = (
            StockCount.STATUS_OPEN,
            StockCount.STATUS_COUNTING,
            StockCount.STATUS_REVIEW,
        )
        existing = StockCount.objects.filter(
            company=company,
            warehouse=warehouse,
            status__in=open_statuses,
            is_active=True,
        ).first()
        if existing:
            raise ValidationError(
                f"Ya existe un inventario físico abierto en este almacén: {existing.number} "
                f"(estado={existing.status}). Ciérrelo o anúlelo antes de abrir otro."
            )

        session = StockCount.objects.create(
            tenant=company.tenant,
            company=company,
            number=cls._next_number(company),
            warehouse=warehouse,
            count_date=count_date,
            notes=notes or "",
            status=StockCount.STATUS_OPEN,
        )
        balances = StockBalance.objects.filter(
            company=company, warehouse=warehouse
        ).select_related("product", "variant")
        if product_ids:
            balances = balances.filter(product_id__in=product_ids)

        lines_created = 0
        for bal in balances:
            product = bal.product
            if product and not getattr(product, "is_inventoriable", True):
                continue
            StockCountLine.objects.create(
                tenant=company.tenant,
                company=company,
                stock_count=session,
                product=product,
                variant=bal.variant,
                system_quantity=Decimal(str(bal.quantity_on_hand or 0)),
            )
            lines_created += 1

        if lines_created == 0:
            # Permitir sesión vacía pero avisar vía notes
            session.notes = (session.notes + " | Sin saldos en almacén al abrir").strip(" |")
            session.save(update_fields=["notes", "updated_at"])
        return session

    @classmethod
    @transaction.atomic
    def record_count(cls, line, counted_quantity):
        session = line.stock_count
        if session.status not in (
            session.STATUS_OPEN,
            session.STATUS_COUNTING,
        ):
            raise ValidationError(
                f"No se puede registrar conteo en estado '{session.status}'."
            )
        qty = Decimal(str(counted_quantity))
        if qty < 0:
            raise ValidationError("La cantidad contada no puede ser negativa.")
        line.counted_quantity = qty
        line.difference = (qty - Decimal(str(line.system_quantity or 0))).quantize(
            Decimal("0.000001")
        )
        line.save(update_fields=["counted_quantity", "difference", "updated_at"])
        if session.status == session.STATUS_OPEN:
            session.status = session.STATUS_COUNTING
            session.save(update_fields=["status", "updated_at"])
        return line

    @classmethod
    @transaction.atomic
    def record_counts_bulk(cls, session, items):
        """
        items: lista de {line_id|product_id, counted_quantity}
        """
        if session.status not in (session.STATUS_OPEN, session.STATUS_COUNTING):
            raise ValidationError(
                f"No se puede registrar conteo en estado '{session.status}'."
            )
        lines_by_id = {str(l.id): l for l in session.lines.all()}
        lines_by_product = {}
        for l in session.lines.all():
            lines_by_product.setdefault(str(l.product_id), []).append(l)

        updated = []
        for item in items:
            qty = item.get("counted_quantity")
            if qty is None:
                continue
            line = None
            if item.get("line_id"):
                line = lines_by_id.get(str(item["line_id"]))
            elif item.get("product_id"):
                cands = lines_by_product.get(str(item["product_id"])) or []
                line = cands[0] if cands else None
            if not line:
                continue
            updated.append(cls.record_count(line, qty))
        return updated

    @classmethod
    @transaction.atomic
    def submit_for_review(cls, session, require_all_counted=True):
        if session.status not in (session.STATUS_OPEN, session.STATUS_COUNTING):
            raise ValidationError(
                f"Solo se envía a revisión desde abierto/conteo (actual={session.status})."
            )
        lines = list(session.lines.all())
        if not lines:
            raise ValidationError("La sesión no tiene líneas de conteo.")
        pending = [l for l in lines if l.counted_quantity is None]
        if require_all_counted and pending:
            raise ValidationError(
                f"Faltan {len(pending)} línea(s) sin contar. "
                "Complete el conteo o envíe con require_all_counted=false."
            )
        # Recalcular diferencias vs system_quantity actual (opcional refresh)
        for line in lines:
            if line.counted_quantity is not None:
                line.difference = (
                    Decimal(str(line.counted_quantity))
                    - Decimal(str(line.system_quantity or 0))
                ).quantize(Decimal("0.000001"))
                line.save(update_fields=["difference", "updated_at"])
        session.status = session.STATUS_REVIEW
        session.save(update_fields=["status", "updated_at"])
        return session

    @classmethod
    @transaction.atomic
    def approve_and_adjust(cls, session, user, refresh_system_qty=False):
        """
        Aprueba inventario físico y genera documentos de ajuste:
        - Sobrante (diff > 0) → TYPE_COUNT (entrada)
        - Faltante (diff < 0) → TYPE_DAMAGE (salida)
        Idempotente si ya está approved.
        """
        session = type(session).objects.select_for_update(of=("self",)).get(pk=session.pk)
        if session.status == session.STATUS_APPROVED:
            return session
        if session.status != session.STATUS_REVIEW:
            raise ValidationError(
                f"Solo se aprueba desde revisión (actual={session.status})."
            )

        from apps.inventory.models import StockDocument, StockDocumentLine, StockBalance

        lines = list(session.lines.select_related("product", "variant"))
        if refresh_system_qty:
            for line in lines:
                bal = StockBalance.objects.filter(
                    company=session.company,
                    warehouse=session.warehouse,
                    product=line.product,
                    variant=line.variant,
                ).first()
                sys_q = Decimal(str(bal.quantity_on_hand if bal else 0))
                line.system_quantity = sys_q
                if line.counted_quantity is not None:
                    line.difference = (
                        Decimal(str(line.counted_quantity)) - sys_q
                    ).quantize(Decimal("0.000001"))
                line.save(update_fields=["system_quantity", "difference", "updated_at"])

        surpluses = []
        shortages = []
        for line in lines:
            if line.counted_quantity is None:
                continue
            diff = Decimal(str(line.difference or 0))
            if diff > 0:
                surpluses.append(line)
            elif diff < 0:
                shortages.append(line)

        branch = getattr(session.warehouse, "branch", None)
        docs_created = []

        if surpluses:
            doc = StockDocument.objects.create(
                tenant=session.tenant,
                company=session.company,
                document_type=StockDocument.TYPE_COUNT,
                number=f"ADJ-P-{session.number}"[:40],
                status=StockDocument.STATUS_DRAFT,
                branch=branch,
                warehouse=session.warehouse,
                document_date=session.count_date,
                reason=f"Sobrante inventario físico {session.number}",
                notes=f"count_id={session.id}",
                reference=str(session.id),
                created_by=user,
            )
            for line in surpluses:
                # Costo: promedio actual del balance
                bal = StockBalance.objects.filter(
                    company=session.company,
                    warehouse=session.warehouse,
                    product=line.product,
                    variant=line.variant,
                ).first()
                unit_cost = Decimal(str(bal.avg_cost if bal else 0))
                StockDocumentLine.objects.create(
                    tenant=session.tenant,
                    company=session.company,
                    document=doc,
                    product=line.product,
                    variant=line.variant,
                    quantity=abs(Decimal(str(line.difference))),
                    unit_cost=unit_cost,
                    notes=f"Sist={line.system_quantity} Cont={line.counted_quantity}",
                )
            InventoryService.apply_document(doc, user=user)
            docs_created.append(doc)

        if shortages:
            doc = StockDocument.objects.create(
                tenant=session.tenant,
                company=session.company,
                document_type=StockDocument.TYPE_DAMAGE,
                number=f"ADJ-S-{session.number}"[:40],
                status=StockDocument.STATUS_DRAFT,
                branch=branch,
                warehouse=session.warehouse,
                document_date=session.count_date,
                reason=f"Faltante inventario físico {session.number}",
                notes=f"count_id={session.id}",
                reference=str(session.id),
                created_by=user,
            )
            for line in shortages:
                bal = StockBalance.objects.filter(
                    company=session.company,
                    warehouse=session.warehouse,
                    product=line.product,
                    variant=line.variant,
                ).first()
                unit_cost = Decimal(str(bal.avg_cost if bal else 0))
                StockDocumentLine.objects.create(
                    tenant=session.tenant,
                    company=session.company,
                    document=doc,
                    product=line.product,
                    variant=line.variant,
                    quantity=abs(Decimal(str(line.difference))),
                    unit_cost=unit_cost,
                    notes=f"Sist={line.system_quantity} Cont={line.counted_quantity}",
                )
            InventoryService.apply_document(doc, user=user)
            docs_created.append(doc)

        session.status = session.STATUS_APPROVED
        session.approved_at = timezone.now()
        session.approved_by = user
        extra_note = ""
        if docs_created:
            extra_note = " | ajustes=" + ",".join(d.number for d in docs_created)
        session.notes = ((session.notes or "") + extra_note).strip()
        session.save(
            update_fields=["status", "approved_at", "approved_by", "notes", "updated_at"]
        )
        return session

    @classmethod
    @transaction.atomic
    def cancel(cls, session, user=None, reason=""):
        if session.status == session.STATUS_APPROVED:
            raise ValidationError(
                "No se puede anular un inventario ya aprobado (use un nuevo conteo)."
            )
        if session.status == session.STATUS_CANCELLED:
            return session
        session.status = session.STATUS_CANCELLED
        if reason:
            session.notes = ((session.notes or "") + f" | Anulado: {reason}").strip(" |")
        session.save(update_fields=["status", "notes", "updated_at"])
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



class LotSerialService:
    """
    Lotes, series, FEFO y trazabilidad (spec 9.8 / 9.9 – Bloque A punto 11).
    """

    @classmethod
    def ensure_lot(
        cls, *, company, product, lot_number, warehouse=None, variant=None,
        expires_at=None, manufactured_at=None, supplier_ref="", quantity=0,
    ):
        lot, created = ProductLot.objects.get_or_create(
            company=company,
            product=product,
            lot_number=str(lot_number).strip(),
            defaults={
                "tenant": company.tenant,
                "variant": variant,
                "warehouse": warehouse,
                "expires_at": expires_at,
                "manufactured_at": manufactured_at,
                "supplier_ref": supplier_ref or "",
                "quantity": Decimal(str(quantity or 0)),
            },
        )
        if not created:
            updates = []
            if expires_at and not lot.expires_at:
                lot.expires_at = expires_at
                updates.append("expires_at")
            if manufactured_at and not lot.manufactured_at:
                lot.manufactured_at = manufactured_at
                updates.append("manufactured_at")
            if warehouse and lot.warehouse_id is None:
                lot.warehouse = warehouse
                updates.append("warehouse")
            if updates:
                lot.save(update_fields=updates + ["updated_at"])
        return lot

    @classmethod
    def allocate_fefo(cls, *, company, warehouse, product, variant, quantity):
        """
        First Expired, First Out.
        Retorna lista de (ProductLot, qty, serials[]).
        Lotes sin vencimiento se consumen al final.
        """
        quantity = Decimal(str(quantity))
        if quantity <= 0:
            return []

        qs = (
            ProductLot.objects.select_for_update(of=("self",))
            .filter(
                company=company,
                product=product,
                is_active=True,
                quantity__gt=0,
            )
        )
        if warehouse is not None:
            from django.db.models import Q
            qs = qs.filter(Q(warehouse=warehouse) | Q(warehouse__isnull=True))
        if variant is not None:
            qs = qs.filter(variant=variant)
        else:
            qs = qs.filter(variant__isnull=True)

        # FEFO: expires_at ASC NULLS LAST
        from django.db.models import F
        qs = qs.order_by(F("expires_at").asc(nulls_last=True), "lot_number")

        remaining = quantity
        allocations = []
        for lot in qs:
            if remaining <= 0:
                break
            available = Decimal(str(lot.quantity or 0))
            if available <= 0:
                continue
            take = min(available, remaining)
            allocations.append((lot, take, []))
            remaining -= take

        if remaining > 0:
            # Permitir salida sin lote residual solo si la empresa acepta negativo
            # o si aún hay stock de balance no loteado — se registra sin lote
            allocations.append((None, remaining, []))

        return allocations

    @classmethod
    def register_serials_in(
        cls, *, company, product, warehouse, serial_codes, variant=None, lot=None,
    ):
        created = []
        for code in serial_codes:
            code = str(code).strip()
            if not code:
                continue
            sn, was_created = SerialNumber.objects.get_or_create(
                company=company,
                product=product,
                serial=code,
                defaults={
                    "tenant": company.tenant,
                    "variant": variant,
                    "warehouse": warehouse,
                    "lot": lot,
                    "status": SerialNumber.STATUS_IN_STOCK,
                },
            )
            if not was_created:
                if sn.status == SerialNumber.STATUS_SOLD:
                    raise ValidationError(
                        f"La serie {code} ya fue vendida y no puede reingresar sin devolución."
                    )
                sn.status = SerialNumber.STATUS_IN_STOCK
                sn.warehouse = warehouse
                sn.lot = lot or sn.lot
                sn.save(update_fields=["status", "warehouse", "lot", "updated_at"])
            created.append(sn)
        return created

    @classmethod
    def consume_serials(cls, *, company, product, serial_codes, warehouse=None):
        for code in serial_codes:
            code = str(code).strip()
            if not code:
                continue
            try:
                sn = SerialNumber.objects.select_for_update(of=("self",)).get(
                    company=company, product=product, serial=code,
                )
            except SerialNumber.DoesNotExist:
                raise ValidationError(f"Serie no encontrada: {code}")
            if sn.status not in (
                SerialNumber.STATUS_IN_STOCK,
                SerialNumber.STATUS_RESERVED,
                SerialNumber.STATUS_RETURNED,
            ):
                raise ValidationError(
                    f"Serie {code} no disponible (estado={sn.status})."
                )
            sn.status = SerialNumber.STATUS_SOLD
            sn.save(update_fields=["status", "updated_at"])

    @classmethod
    def consume_serials_auto(
        cls, *, company, product, quantity, warehouse=None, variant=None, lot=None,
    ):
        if quantity <= 0:
            return []
        qs = SerialNumber.objects.select_for_update(of=("self",)).filter(
            company=company,
            product=product,
            status=SerialNumber.STATUS_IN_STOCK,
            is_active=True,
        )
        if warehouse is not None:
            qs = qs.filter(warehouse=warehouse)
        if variant is not None:
            qs = qs.filter(variant=variant)
        if lot is not None:
            qs = qs.filter(lot=lot)
        qs = qs.order_by("serial")[:quantity]
        serials = list(qs)
        if len(serials) < quantity:
            raise ValidationError(
                f"Series insuficientes para {product.sku}: "
                f"requeridas={quantity}, disponibles={len(serials)}."
            )
        for sn in serials:
            sn.status = SerialNumber.STATUS_SOLD
            sn.save(update_fields=["status", "updated_at"])
        return serials

    @classmethod
    def trace_lot(cls, lot: ProductLot):
        """Kardex + series asociadas a un lote."""
        movements = (
            StockMovement.objects.filter(company=lot.company, lot=lot)
            .select_related("warehouse", "document", "product")
            .order_by("movement_date", "created_at")
        )
        serials = SerialNumber.objects.filter(company=lot.company, lot=lot).order_by("serial")
        return {
            "lot": lot,
            "movements": list(movements),
            "serials": list(serials),
        }

    @classmethod
    def trace_serial(cls, company, serial_code, product=None):
        qs = SerialNumber.objects.filter(company=company, serial=str(serial_code).strip())
        if product is not None:
            qs = qs.filter(product=product)
        sn = qs.select_related("product", "warehouse", "lot").first()
        if not sn:
            raise ValidationError(f"Serie no encontrada: {serial_code}")
        movements = []
        if sn.lot_id:
            movements = list(
                StockMovement.objects.filter(company=company, lot_id=sn.lot_id)
                .select_related("document", "warehouse")
                .order_by("movement_date")
            )
        return {"serial": sn, "movements": movements}


def models_Q_warehouse(warehouse):
    """Filtro lote: mismo almacén o sin almacén asignado aún."""
    from django.db.models import Q
    return Q(warehouse=warehouse) | Q(warehouse__isnull=True)
