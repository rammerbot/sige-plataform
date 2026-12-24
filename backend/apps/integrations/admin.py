from django.contrib import admin
from .models import IntegrationConnector, WebhookDelivery
admin.site.register(IntegrationConnector)
admin.site.register(WebhookDelivery)
