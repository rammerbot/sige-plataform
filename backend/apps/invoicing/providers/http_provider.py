import logging
import requests
from django.utils import timezone
from .base import BaseProvider

logger = logging.getLogger(__name__)


class HttpProvider(BaseProvider):
    """
    Adaptador HTTP genérico para proveedores digitales.
    Config esperada en EmissionProvider.config:
      {
        "endpoint": "https://api.proveedor.com/invoices",
        "api_key": "...",
        "auth_header": "Authorization",
        "timeout": 30
      }
    """

    def send_document(self, fiscal_document) -> dict:
        endpoint = self.config.get("endpoint")
        if not endpoint:
            return {"success": False, "error": "No hay endpoint configurado"}

        payload = self._build_payload(fiscal_document)
        headers = {"Content-Type": "application/json"}
        auth_header = self.config.get("auth_header", "Authorization")
        api_key = self.config.get("api_key")
        if api_key:
            headers[auth_header] = f"Bearer {api_key}" if "Bearer" not in api_key else api_key

        timeout = int(self.config.get("timeout", 30))
        try:
            resp = requests.post(endpoint, json=payload, headers=headers, timeout=timeout)
            resp.raise_for_status()
            data = resp.json() if resp.content else {}
            return {
                "success": True,
                "external_id": data.get("id") or data.get("external_id") or data.get("control"),
                "raw": data,
            }
        except Exception as exc:
            logger.exception("Error enviando documento fiscal a proveedor")
            return {"success": False, "error": str(exc)}

    def _build_payload(self, doc):
        return {
            "control_number": doc.control_number,
            "document_type": doc.document_type,
            "number": doc.number,
            "issue_date": str(doc.issue_date or timezone.localdate()),
            "customer": {
                "tax_id": getattr(doc.customer, "tax_id", None) if doc.customer else None,
                "name": str(doc.customer) if doc.customer else None,
            },
            "currency": doc.currency,
            "exchange_rate": str(doc.exchange_rate or 1),
            "subtotal": str(doc.subtotal or 0),
            "tax_total": str(doc.tax_total or 0),
            "total": str(doc.total or 0),
            "lines": [
                {
                    "description": line.description,
                    "quantity": str(line.quantity),
                    "unit_price": str(line.unit_price),
                    "tax_rate": str(line.tax_rate or 0),
                    "line_total": str(line.line_total or 0),
                }
                for line in doc.lines.all()
            ],
        }
