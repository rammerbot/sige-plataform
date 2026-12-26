"""
Stub de integración SENIAT.
Preparado para cuando se disponga de credenciales y endpoint oficial.
Por ahora simula una respuesta exitosa y registra el intento.
"""
import logging
from .base import BaseProvider

logger = logging.getLogger(__name__)


class SeniatStubProvider(BaseProvider):
    def send_document(self, fiscal_document) -> dict:
        logger.info(
            "SENIAT stub: documento %s (%s) listo para envío",
            fiscal_document.control_number,
            fiscal_document.document_type,
        )
        # En producción aquí iría la llamada real al servicio SENIAT
        return {
            "success": True,
            "external_id": f"SENIAT-{fiscal_document.control_number}",
            "raw": {"status": "accepted", "stub": True},
        }
