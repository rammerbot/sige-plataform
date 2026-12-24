class AuditService:
    @staticmethod
    def log(company, actor, action, entity_type="", entity_id="", message="", payload=None, request=None):
        from apps.audit.models import AuditLog
        ip = ua = ""
        if request is not None:
            ip = request.META.get("REMOTE_ADDR")
            ua = (request.META.get("HTTP_USER_AGENT") or "")[:300]
        return AuditLog.objects.create(
            tenant=getattr(company, "tenant", None) or company.tenant,
            company=company,
            actor=actor,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id else "",
            message=message or "",
            payload=payload or {},
            ip_address=ip or None,
            user_agent=ua,
        )
