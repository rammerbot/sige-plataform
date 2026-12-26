from abc import ABC, abstractmethod


class BaseProvider(ABC):
    def __init__(self, provider_model):
        self.provider = provider_model
        self.config = provider_model.config or {}

    @abstractmethod
    def send_document(self, fiscal_document) -> dict:
        """Envía el documento y devuelve {"success": bool, "external_id": str, "raw": dict}."""
        raise NotImplementedError
