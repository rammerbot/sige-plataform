from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember
from apps.catalog.views import CompanyScopedMixin
from .models import IntegrationConnector, WebhookDelivery
from .serializers import IntegrationConnectorSerializer, WebhookDeliverySerializer
from .services import IntegrationService


class IntegrationConnectorViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = IntegrationConnectorSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_queryset(self):
        return self.get_company_queryset(IntegrationConnector.objects.all())

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant, status="configured")

    @action(detail=True, methods=["post"])
    def test(self, request, pk=None):
        ok, err = IntegrationService.test_connector(self.get_object())
        return Response({"ok": ok, "error": err})

    @action(detail=True, methods=["post"])
    def send_event(self, request, pk=None):
        connector = self.get_object()
        delivery = IntegrationService.deliver_webhook(
            connector, request.data.get("event", "manual"), request.data.get("payload", {})
        )
        return Response(WebhookDeliverySerializer(delivery).data)


class WebhookDeliveryViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = WebhookDeliverySerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_queryset(self):
        return self.get_company_queryset(WebhookDelivery.objects.select_related("connector"))
