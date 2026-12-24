from rest_framework import serializers
from .models import IntegrationConnector, WebhookDelivery


class IntegrationConnectorSerializer(serializers.ModelSerializer):
    class Meta:
        model = IntegrationConnector
        fields = [
            "id", "provider", "name", "status", "config",
            "last_test_at", "last_test_ok", "last_error", "is_active",
        ]
        read_only_fields = ["id", "status", "last_test_at", "last_test_ok", "last_error"]


class WebhookDeliverySerializer(serializers.ModelSerializer):
    class Meta:
        model = WebhookDelivery
        fields = ["id", "connector", "event", "payload", "response_status", "success", "error_message", "created_at"]
