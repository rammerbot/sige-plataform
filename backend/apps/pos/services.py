"""Servicios POS – ticket rápido, cobro mixto, integración ventas/inventario/caja."""
from decimal import Decimal
from django.db import transaction
from django.utils import timezone


class POSService:
    @staticmethod
    def _ticket_number(company):
        from apps.pos.models import POSTicket
        n = POSTicket.objects.filter(company=company).count() + 1
        return f"POS-{n:08d}"

    @classmethod
    @transaction.atomic
    def open_session(cls, terminal, cashier, opening_float=Decimal("0")):
        from apps.pos.models import POSSession
        if POSSession.objects.filter(terminal=terminal, status=POSSession.Status.OPEN, is_active=True).exists():
            raise ValueError("Ya existe una sesión abierta en este terminal.")
        session = POSSession.objects.create(
            tenant=terminal.tenant,
            company=terminal.company,
            terminal=terminal,
            cashier=cashier,
            opening_float=opening_float,
        )
        terminal.is_open = True
        terminal.save(update_fields=["is_open", "updated_at"])
        return session

    @classmethod
    @transaction.atomic
    def close_session(cls, session, closing_amount, notes=""):
        from apps.pos.models import POSTicket
        paid = POSTicket.objects.filter(
            session=session, status=POSTicket.Status.PAID, is_active=True
        ).aggregate_total if False else None
        from django.db.models import Sum
        total_sales = POSTicket.objects.filter(
            session=session, status=POSTicket.Status.PAID, is_active=True
        ).aggregate(t=Sum("total"))["t"] or Decimal("0")
        expected = session.opening_float + total_sales
        session.closing_amount = Decimal(str(closing_amount))
        session.expected_amount = expected
        session.difference = session.closing_amount - expected
        session.status = session.Status.CLOSED
        session.closed_at = timezone.now()
        session.notes = notes or session.notes
        session.save()
        session.terminal.is_open = False
        session.terminal.save(update_fields=["is_open", "updated_at"])
        return session

    @classmethod
    @transaction.atomic
    def create_ticket(cls, session, lines, customer=None, user=None):
        """lines: [{product_id, quantity, unit_price?}]"""
        from apps.pos.models import POSTicket, POSTicketLine
        from apps.catalog.models import Product

        company = session.company
        ticket = POSTicket.objects.create(
            tenant=company.tenant,
            company=company,
            session=session,
            number=cls._ticket_number(company),
            customer=customer,
        )
        subtotal = Decimal("0")
        for item in lines:
            product = Product.objects.get(id=item["product_id"], company=company)
            qty = Decimal(str(item["quantity"]))
            price = Decimal(str(item.get("unit_price", product.sale_price or 0)))
            cost = Decimal(str(getattr(product, "cost", 0) or 0))
            line_total = (qty * price).quantize(Decimal("0.0001"))
            POSTicketLine.objects.create(
                tenant=company.tenant,
                company=company,
                ticket=ticket,
                product=product,
                quantity=qty,
                unit_price=price,
                unit_cost=cost,
                line_total=line_total,
            )
            subtotal += line_total
        ticket.subtotal = subtotal
        ticket.tax_total = Decimal("0")
        ticket.total = subtotal
        ticket.save()
        return ticket

    @classmethod
    @transaction.atomic
    def pay_ticket(cls, ticket, payments, user=None):
        """
        payments: [{payment_method_id, amount}]
        Crea Sale + confirma + pagos + descuenta inventario.
        """
        from apps.pos.models import POSTicket
        from apps.sales.models import Sale, SaleLine, PaymentMethod
        from apps.sales.services import SalesService

        if ticket.status != POSTicket.Status.OPEN:
            raise ValueError("El ticket no está abierto.")
        session = ticket.session
        terminal = session.terminal
        company = ticket.company

        sale = Sale.objects.create(
            tenant=company.tenant,
            company=company,
            branch=terminal.branch,
            warehouse=terminal.warehouse,
            customer=ticket.customer,
            number=f"VT-{ticket.number}",
            seller=session.cashier,
            currency="VES",
            notes=f"POS {terminal.code}",
        )
        for line in ticket.lines.all():
            SaleLine.objects.create(
                tenant=company.tenant,
                company=company,
                sale=sale,
                product=line.product,
                quantity=line.quantity,
                unit_price=line.unit_price,
                unit_cost=line.unit_cost,
            )
        SalesService.confirm_sale(sale, user=user or session.cashier)
        for pay in payments:
            pm = PaymentMethod.objects.get(id=pay["payment_method_id"], company=company)
            SalesService.register_payment(sale, pm, Decimal(str(pay["amount"])), user=user or session.cashier)

        ticket.sale = sale
        ticket.status = POSTicket.Status.PAID
        ticket.save(update_fields=["sale", "status", "updated_at"])
        return ticket

    @classmethod
    @transaction.atomic
    def void_ticket(cls, ticket, user=None):
        if ticket.status == POSTicket.Status.PAID and ticket.sale_id:
            from apps.sales.services import SalesService
            SalesService.void_sale(ticket.sale, user=user)
        ticket.status = ticket.Status.VOID
        ticket.save(update_fields=["status", "updated_at"])
        return ticket
