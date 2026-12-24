from django.utils import timezone


class NotificationService:
    @staticmethod
    def notify(company, user, title, body="", level="info", channel="in_app", link="", meta=None):
        from apps.notifications.models import Notification
        return Notification.objects.create(
            tenant=company.tenant, company=company, user=user,
            title=title, body=body, level=level, channel=channel,
            link=link or "", meta=meta or {},
        )

    @staticmethod
    def mark_read(notification):
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at", "updated_at"])
        return notification
