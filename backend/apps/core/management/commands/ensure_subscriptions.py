"""
Asegura suscripción activa por tenant.
Uso: python manage.py ensure_subscriptions
     python manage.py ensure_subscriptions --plan professional
     python manage.py ensure_subscriptions --tenant-slug demo
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.tenants.models import Tenant
from apps.subscriptions.models import Plan, Subscription


class Command(BaseCommand):
    help = "Crea/reactiva suscripción activa para tenants sin plan"

    def add_arguments(self, parser):
        parser.add_argument("--plan", default="professional", help="Código de plan por defecto")
        parser.add_argument("--tenant-slug", default="", help="Solo este tenant (slug)")
        parser.add_argument("--force-plan", action="store_true", help="Reasigna el plan aunque ya tenga sub")

    def handle(self, *args, **options):
        plan_code = options["plan"]
        plan = Plan.objects.filter(code=plan_code).first()
        if not plan:
            self.stderr.write(self.style.ERROR(f"Plan {plan_code} no existe. Ejecute seed_demo."))
            return
        qs = Tenant.objects.filter(is_active=True)
        if options["tenant_slug"]:
            qs = qs.filter(slug=options["tenant_slug"])
        fixed = 0
        for tenant in qs:
            active = (
                Subscription.objects.filter(
                    tenant=tenant, is_active=True, status__in=["active", "trial", "past_due"]
                )
                .order_by("-starts_at")
                .first()
            )
            if active and not options["force_plan"]:
                self.stdout.write(f"OK  {tenant.slug}: {active.plan.code}")
                continue
            if active and options["force_plan"]:
                Subscription.objects.filter(tenant=tenant).exclude(
                    status=Subscription.STATUS_CANCELLED
                ).update(
                    status=Subscription.STATUS_CANCELLED,
                    is_active=False,
                    cancelled_at=timezone.now(),
                )
            elif not active:
                # cancelar residuales no cancelados
                Subscription.objects.filter(tenant=tenant).exclude(
                    status=Subscription.STATUS_CANCELLED
                ).update(
                    status=Subscription.STATUS_CANCELLED,
                    is_active=False,
                    cancelled_at=timezone.now(),
                )
            sub = Subscription.objects.create(
                tenant=tenant,
                plan=plan,
                status=Subscription.STATUS_ACTIVE,
                billing_cycle=Subscription.BILLING_MONTHLY,
                starts_at=timezone.now(),
                is_active=True,
            )
            fixed += 1
            self.stdout.write(self.style.SUCCESS(f"FIX {tenant.slug} → {plan.code} ({sub.id})"))
        self.stdout.write(self.style.SUCCESS(f"Listo. Corregidos: {fixed}"))
