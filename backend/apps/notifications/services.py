import logging
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

logger = logging.getLogger(__name__)


class NotificationService:
    @staticmethod
    def notify(company, user, title, body="", level="info", channel="in_app", link="", meta=None):
        from apps.notifications.models import Notification
        notif = Notification.objects.create(
            tenant=company.tenant, company=company, user=user,
            title=title, body=body, level=level, channel=channel,
            link=link or "", meta=meta or {},
        )
        # Si el canal es email, intentar envío real
        if channel == "email":
            NotificationService.send_email(user, title, body, link)
        return notif

    @staticmethod
    def send_email(user, subject, body, link=""):
        """Envía un correo real vía SMTP (o backend configurado)."""
        recipient = getattr(user, "email", None)
        if not recipient:
            logger.warning("Usuario sin email; no se envía notificación")
            return False
        message = body or ""
        if link:
            message += f"\n\nEnlace: {link}"
        try:
            send_mail(
                subject=subject,
                message=message,
                from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@sige.local"),
                recipient_list=[recipient],
                fail_silently=False,
            )
            logger.info("Email enviado a %s: %s", recipient, subject)
            return True
        except Exception as exc:
            logger.exception("Error enviando email a %s: %s", recipient, exc)
            return False

    @staticmethod
    def mark_read(notification):
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at", "updated_at"])
        return notification

    @staticmethod
    def send_bulk_email(company, users, title, body, link=""):
        """Envía email a varios usuarios y crea la notificación in-app/email."""
        results = []
        for user in users:
            ok = NotificationService.send_email(user, title, body, link)
            NotificationService.notify(
                company, user, title, body, channel="email", link=link
            )
            results.append({"user": str(user.id), "sent": ok})
        return results
