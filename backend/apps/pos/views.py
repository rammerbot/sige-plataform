from decimal import Decimal
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember
from apps.catalog.views import CompanyScopedMixin
from apps.pos.models import POSTerminal, POSSession, POSTicket
from apps.pos.serializers import POSTerminalSerializer, POSSessionSerializer, POSTicketSerializer
from apps.pos.services import POSService


class POSTerminalViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = POSTerminalSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_queryset(self):
        return self.get_company_queryset(POSTerminal.objects.select_related("branch", "warehouse"))

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant)


class POSSessionViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = POSSessionSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_queryset(self):
        return self.get_company_queryset(POSSession.objects.select_related("terminal", "cashier"))

    @action(detail=False, methods=["post"])
    def open(self, request):
        company = getattr(request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        terminal = POSTerminal.objects.get(id=request.data["terminal_id"], company=company)
        session = POSService.open_session(
            terminal, request.user, Decimal(str(request.data.get("opening_float", "0")))
        )
        return Response(POSSessionSerializer(session).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        session = self.get_object()
        session = POSService.close_session(
            session, request.data.get("closing_amount", 0), notes=request.data.get("notes", "")
        )
        return Response(POSSessionSerializer(session).data)


class POSTicketViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = POSTicketSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_queryset(self):
        return self.get_company_queryset(POSTicket.objects.prefetch_related("lines__product"))

    @action(detail=False, methods=["post"])
    def create_ticket(self, request):
        company = getattr(request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        session = POSSession.objects.get(id=request.data["session_id"], company=company)
        customer = None
        if request.data.get("customer_id"):
            from apps.customers.models import Customer
            customer = Customer.objects.get(id=request.data["customer_id"], company=company)
        ticket = POSService.create_ticket(session, request.data.get("lines", []), customer=customer, user=request.user)
        return Response(POSTicketSerializer(ticket).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        ticket = POSService.pay_ticket(self.get_object(), request.data.get("payments", []), user=request.user)
        return Response(POSTicketSerializer(ticket).data)

    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        ticket = POSService.void_ticket(self.get_object(), user=request.user)
        return Response(POSTicketSerializer(ticket).data)
