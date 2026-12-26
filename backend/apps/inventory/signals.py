"""
Señales de auditoría para movimientos de inventario.
"""
from django.db.models.signals import post_save
from django.dispatch import receiver

try:
    from apps.inventory.models import StockDocument
except Exception:
    StockDocument = None

if StockDocument:
    @receiver(post_save, sender=StockDocument)
    def audit_stock_document(sender, instance, created, **kwargs):
        if not created:
            return
        try:
            from apps.audit.services import AuditService
            AuditService.log_critical(
                instance.company,
                getattr(instance, "created_by", None),
                f"inventory.{instance.document_type}",
                instance,
                f"{instance.document_type} {instance.number}",
                {"number": instance.number, "status": instance.status},
            )
        except Exception:
            pass
