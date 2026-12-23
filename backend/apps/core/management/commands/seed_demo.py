"""
Carga datos de demostración del núcleo empresarial.
Uso: python manage.py seed_demo
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import transaction

from apps.accounts.models import User
from apps.tenants.models import Tenant
from apps.subscriptions.models import Plan, PlanFeature, Subscription
from apps.companies.models import Company, CompanySettings
from apps.branches.models import Branch
from apps.warehouses.models import Warehouse
from apps.permissions.models import Permission, Role, RolePermission, UserMembership


DEFAULT_PERMISSIONS = [
    ("tenants.view", "Ver tenants", "tenants"),
    ("companies.view", "Ver empresas", "companies"),
    ("companies.manage", "Administrar empresas", "companies"),
    ("branches.view", "Ver sucursales", "branches"),
    ("branches.manage", "Administrar sucursales", "branches"),
    ("warehouses.view", "Ver almacenes", "warehouses"),
    ("warehouses.manage", "Administrar almacenes", "warehouses"),
    ("users.view", "Ver usuarios", "users"),
    ("users.manage", "Administrar usuarios", "users"),
    ("sales.create", "Registrar ventas", "sales"),
    ("sales.view", "Ver ventas", "sales"),
    ("inventory.view", "Ver inventario", "inventory"),
    ("inventory.adjust", "Ajustar inventario", "inventory"),
    ("reports.view", "Ver reportes", "reports"),
    ("reports.view_costs", "Ver costos", "reports"),
]


class Command(BaseCommand):
    help = "Crea datos de demostración del núcleo empresarial SIGE"

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("Creando permisos base...")
        for code, name, module in DEFAULT_PERMISSIONS:
            Permission.objects.get_or_create(
                code=code, defaults={"name": name, "module": module}
            )

        self.stdout.write("Creando planes...")
        plan_basic, _ = Plan.objects.get_or_create(
            code="basic",
            defaults={
                "name": "Plan Básico",
                "description": "Una empresa, una sucursal, usuarios limitados",
                "price_monthly": 29,
                "price_yearly": 290,
                "currency": "USD",
                "sort_order": 1,
            },
        )
        for key, value, desc in [
            ("max_companies", "1", "Empresas máximas"),
            ("max_branches", "1", "Sucursales máximas"),
            ("max_users", "5", "Usuarios máximos"),
            ("max_warehouses", "2", "Almacenes máximos"),
            ("feature_pos", "false", "Punto de venta"),
            ("feature_api", "false", "API de integración"),
        ]:
            PlanFeature.objects.get_or_create(
                plan=plan_basic, key=key, defaults={"value": value, "description": desc}
            )

        plan_pro, _ = Plan.objects.get_or_create(
            code="professional",
            defaults={
                "name": "Plan Profesional",
                "description": "Varias sucursales, POS, CxC/CxP, reportes",
                "price_monthly": 79,
                "price_yearly": 790,
                "currency": "USD",
                "sort_order": 2,
            },
        )
        for key, value, desc in [
            ("max_companies", "1", "Empresas máximas"),
            ("max_branches", "10", "Sucursales máximas"),
            ("max_users", "25", "Usuarios máximos"),
            ("max_warehouses", "20", "Almacenes máximos"),
            ("feature_pos", "true", "Punto de venta"),
            ("feature_api", "false", "API de integración"),
        ]:
            PlanFeature.objects.get_or_create(
                plan=plan_pro, key=key, defaults={"value": value, "description": desc}
            )

        plan_ent, _ = Plan.objects.get_or_create(
            code="enterprise",
            defaults={
                "name": "Plan Empresarial",
                "description": "Varias empresas, API, auditoría avanzada",
                "price_monthly": 199,
                "price_yearly": 1990,
                "currency": "USD",
                "sort_order": 3,
            },
        )
        for key, value, desc in [
            ("max_companies", "10", "Empresas máximas"),
            ("max_branches", "100", "Sucursales máximas"),
            ("max_users", "200", "Usuarios máximos"),
            ("max_warehouses", "200", "Almacenes máximos"),
            ("feature_pos", "true", "Punto de venta"),
            ("feature_api", "true", "API de integración"),
            ("feature_production", "true", "Módulo de producción"),
        ]:
            PlanFeature.objects.get_or_create(
                plan=plan_ent, key=key, defaults={"value": value, "description": desc}
            )

        self.stdout.write("Creando tenant demo...")
        tenant, created = Tenant.objects.get_or_create(
            slug="demo",
            defaults={
                "name": "Demo RammerBot",
                "legal_name": "Demo Comercial CA",
                "tax_id": "J-00000000-0",
                "email": "demo@sige.rammerbot.com",
                "status": Tenant.STATUS_ACTIVE,
                "default_currency": "VES",
            },
        )
        if created:
            Subscription.objects.create(
                tenant=tenant,
                plan=plan_pro,
                status=Subscription.STATUS_ACTIVE,
                billing_cycle=Subscription.BILLING_MONTHLY,
                starts_at=timezone.now(),
            )

        company, _ = Company.objects.get_or_create(
            tenant=tenant,
            code="DEMO",
            defaults={
                "legal_name": "Demo Comercial CA",
                "trade_name": "Demo Store",
                "tax_id": "J-00000000-0",
                "functional_currency": "VES",
                "city": "Caracas",
                "state": "Distrito Capital",
            },
        )
        CompanySettings.objects.get_or_create(company=company)

        branch, _ = Branch.objects.get_or_create(
            company=company,
            code="PRINCIPAL",
            defaults={
                "tenant": tenant,
                "name": "Sucursal Principal",
                "is_main": True,
                "city": "Caracas",
            },
        )

        Warehouse.objects.get_or_create(
            branch=branch,
            code="GENERAL",
            defaults={
                "tenant": tenant,
                "company": company,
                "name": "Almacén General",
                "is_default": True,
                "warehouse_type": Warehouse.TYPE_GENERAL,
            },
        )

        role, _ = Role.objects.get_or_create(
            tenant=tenant,
            company=company,
            code="owner",
            defaults={"name": "Propietario", "description": "Acceso total a la empresa"},
        )
        for perm in Permission.objects.all():
            RolePermission.objects.get_or_create(role=role, permission=perm)

        self.stdout.write("Creando usuario demo...")
        user, created = User.objects.get_or_create(
            email="demo@sige.rammerbot.com",
            defaults={
                "first_name": "Usuario",
                "last_name": "Demo",
                "is_staff": False,
            },
        )
        if created:
            user.set_password("Demo1234!")
            user.save()

        UserMembership.objects.get_or_create(
            user=user,
            tenant=tenant,
            company=company,
            defaults={"role": role, "is_owner": True},
        )

        # Platform admin
        admin, created = User.objects.get_or_create(
            email="admin@rammerbot.com",
            defaults={
                "first_name": "Admin",
                "last_name": "RammerBot",
                "is_staff": True,
                "is_superuser": True,
                "is_platform_admin": True,
            },
        )
        if created:
            admin.set_password("Admin1234!")
            admin.save()

        self.stdout.write(self.style.SUCCESS("Demo listo."))
        self.stdout.write("  Usuario demo: demo@sige.rammerbot.com / Demo1234!")
        self.stdout.write("  Admin plataforma: admin@rammerbot.com / Admin1234!")
        self.stdout.write(f"  Tenant: {tenant.slug} ({tenant.id})")
        self.stdout.write(f"  Empresa: {company.code} ({company.id})")
        self.stdout.write(f"  Sucursal: {branch.code} ({branch.id})")
