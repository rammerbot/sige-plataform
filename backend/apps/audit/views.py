from rest_framework import viewsets, serializers
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember
from apps.catalog.views import CompanyScopedMixin
from apps.audit.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source="actor.email", read_only=True)

    class Meta:
        model = AuditLog
        fields = [
            "id", "actor", "actor_email", "action", "entity_type", "entity_id",
            "message", "payload", "ip_address", "created_at",
        ]


class AuditLogViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]
    filterset_fields = ["action", "entity_type"]

    def get_queryset(self):
        return self.get_company_queryset(AuditLog.objects.select_related("actor"))
