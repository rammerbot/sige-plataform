"""Integraciones reales mínimas: webhook HTTP y registro de prueba. Spec §27."""
import json
from django.utils import timezone


class IntegrationService:
    @classmethod
    def test_connector(cls, connector):
        from apps.integrations.models import IntegrationConnector
        if connector.provider == IntegrationConnector.Provider.WEBHOOK:
            url = (connector.config or {}).get("url")
            if not url:
                connector.status = IntegrationConnector.Status.ERROR
                connector.last_error = "Falta config.url"
                connector.last_test_at = timezone.now()
                connector.last_test_ok = False
                connector.save()
                return False, connector.last_error
            try:
                import urllib.request
                req = urllib.request.Request(
                    url, data=json.dumps({"event": "ping", "source": "sige"}).encode(),
                    headers={"Content-Type": "application/json"}, method="POST",
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    ok = 200 <= resp.status < 300
                connector.last_test_ok = ok
                connector.last_test_at = timezone.now()
                connector.last_error = "" if ok else f"HTTP {resp.status}"
                connector.status = (
                    IntegrationConnector.Status.ACTIVE if ok else IntegrationConnector.Status.ERROR
                )
                connector.save()
                return ok, connector.last_error
            except Exception as e:
                connector.last_test_ok = False
                connector.last_test_at = timezone.now()
                connector.last_error = str(e)[:500]
                connector.status = IntegrationConnector.Status.ERROR
                connector.save()
                return False, connector.last_error
        if connector.provider == IntegrationConnector.Provider.EMAIL:
            # Validación de config sin envío forzado
            cfg = connector.config or {}
            missing = [k for k in ("host", "port", "username", "from_email") if not cfg.get(k)]
            if missing:
                connector.last_test_ok = False
                connector.last_error = f"Faltan: {', '.join(missing)}"
                connector.status = IntegrationConnector.Status.ERROR
            else:
                connector.last_test_ok = True
                connector.last_error = ""
                connector.status = IntegrationConnector.Status.CONFIGURED
            connector.last_test_at = timezone.now()
            connector.save()
            return connector.last_test_ok, connector.last_error
        connector.last_test_ok = False
        connector.last_error = "Prueba no implementada para este proveedor"
        connector.last_test_at = timezone.now()
        connector.save()
        return False, connector.last_error

    @classmethod
    def deliver_webhook(cls, connector, event, payload):
        from apps.integrations.models import WebhookDelivery, IntegrationConnector
        import urllib.request
        url = (connector.config or {}).get("url")
        delivery = WebhookDelivery.objects.create(
            tenant=connector.tenant, company=connector.company,
            connector=connector, event=event, payload=payload,
        )
        if not url:
            delivery.error_message = "Sin URL"
            delivery.save()
            return delivery
        try:
            req = urllib.request.Request(
                url, data=json.dumps({"event": event, "data": payload}).encode(),
                headers={"Content-Type": "application/json"}, method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                delivery.response_status = resp.status
                delivery.success = 200 <= resp.status < 300
        except Exception as e:
            delivery.error_message = str(e)[:500]
            delivery.success = False
        delivery.save()
        return delivery
