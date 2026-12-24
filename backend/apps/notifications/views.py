from rest_framework import viewsets, serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember
from apps.catalog.views import CompanyScopedMixin
from .models import Notification
from .services import NotificationService


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id", "channel", "level", "title", "body", "is_read", "read_at",
            "link", "meta", "created_at",
        ]


class NotificationViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_queryset(self):
        qs = self.get_company_queryset(Notification.objects.filter(user=self.request.user))
        return qs

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        n = NotificationService.mark_read(self.get_object())
        return Response(NotificationSerializer(n).data)

    @action(detail=False, methods=["post"])
    def read_all(self, request):
        qs = self.get_queryset().filter(is_read=False)
        for n in qs:
            NotificationService.mark_read(n)
        return Response({"marked": qs.count()})
