"""
Carga datos de demostración del núcleo empresarial.
Uso: python manage.py seed_demo
"""
from django.core.management.base import BaseCommand
from django.utils import timezone as dj_timezone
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
        from django.conf import settings
        if not getattr(settings, "DEBUG", False) and not getattr(settings, "SIGE_ALLOW_SEED", False):
            self.stderr.write(self.style.ERROR(
                "seed_demo bloqueado: DEBUG=False y SIGE_ALLOW_SEED no está activo."
            ))
            return

        from django.db import connection
        tables = connection.introspection.table_names()
        required = ["permissions_permission", "accounts_user", "tenants_tenant"]
        missing = [t for t in required if t not in tables]
        if missing:
            self.stderr.write(self.style.ERROR(
                "Faltan tablas: %s. Ejecuta primero: python manage.py migrate" % missing
            ))
            raise SystemExit(1)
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
            ("max_warehouses", "1", "Almacenes máximos"),
            ("max_cash_registers", "2", "Cajas máximas"),
            ("feature_pos", "true", "Punto de venta"),
            ("feature_api", "false", "API de integración"),
            ("feature_fiscal_invoicing", "false", "Facturación fiscal (FACT / control)"),
            ("feature_non_fiscal_ticket", "true", "Comprobantes no fiscales (TICKET)"),
            ("feature_credit_debit_notes", "false", "Notas de crédito y débito"),
            ("feature_digital_emission", "false", "Emisión digital / proveedor fiscal"),
            ("max_fiscal_docs_month", "0", "Tope mensual docs fiscales (0=sin uso fiscal)"),
        ]:
            PlanFeature.objects.update_or_create(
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
            ("max_cash_registers", "20", "Cajas máximas"),
            ("feature_fiscal_invoicing", "true", "Facturación fiscal (FACT / control)"),
            ("feature_non_fiscal_ticket", "true", "Comprobantes no fiscales (TICKET)"),
            ("feature_credit_debit_notes", "true", "Notas de crédito y débito"),
            ("feature_digital_emission", "true", "Emisión digital / proveedor fiscal"),
            ("max_fiscal_docs_month", "2000", "Tope mensual docs fiscales"),
        ]:
            PlanFeature.objects.update_or_create(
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
            ("max_cash_registers", "200", "Cajas máximas"),
            ("feature_pos", "true", "Punto de venta"),
            ("feature_api", "true", "API de integración"),
            ("feature_production", "true", "Módulo de producción"),
            ("feature_fiscal_invoicing", "true", "Facturación fiscal (FACT / control)"),
            ("feature_non_fiscal_ticket", "true", "Comprobantes no fiscales (TICKET)"),
            ("feature_credit_debit_notes", "true", "Notas de crédito y débito"),
            ("feature_digital_emission", "true", "Emisión digital / proveedor fiscal"),
            ("max_fiscal_docs_month", "0", "Tope mensual docs fiscales (0=ilimitado)"),
        ]:
            PlanFeature.objects.update_or_create(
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
        # Garantizar exactamente una suscripción activa al plan profesional (demo)
        from django.utils import timezone as _tz
        Subscription.objects.filter(tenant=tenant).exclude(
            status=Subscription.STATUS_CANCELLED
        ).update(
            status=Subscription.STATUS_CANCELLED,
            is_active=False,
            cancelled_at=_tz.now(),
        )
        Subscription.objects.create(
            tenant=tenant,
            plan=plan_pro,
            status=Subscription.STATUS_ACTIVE,
            billing_cycle=Subscription.BILLING_MONTHLY,
            starts_at=_tz.now(),
            is_active=True,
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
        CompanySettings.objects.get_or_create(
            company=company,
            defaults={
                "require_customer_on_sale": True,
                "require_cash_session_on_sale": False,
                "max_line_discount_percent": 20,
                "allow_negative_stock": False,
            },
        )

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
                "is_active": True,
            },
        )
        user.is_active = True
        user.set_password("Demo1234!")
        user.save()

        UserMembership.objects.get_or_create(
            user=user,
            tenant=tenant,
            company=company,
            defaults={"role": role, "is_owner": True},
        )
        # Rol cajero: ventas/caja sin gestionar catálogo
        cashier_role, _ = Role.objects.get_or_create(
            tenant=tenant,
            company=company,
            code="cashier",
            defaults={"name": "Cajero", "description": "POS y ventas sin gestión de catálogo"},
        )
        cashier_codes = {
            "sales.view", "sales.create", "pos.access", "customers.view",
            "inventory.view", "catalog.view", "cash.open", "cash.close",
        }
        for perm in Permission.objects.filter(code__in=cashier_codes):
            RolePermission.objects.get_or_create(role=cashier_role, permission=perm)


        # Platform admin
        admin, created = User.objects.get_or_create(
            email="admin@rammerbot.com",
            defaults={
                "first_name": "Admin",
                "last_name": "RammerBot",
                "is_staff": True,
                "is_superuser": True,
                "is_platform_admin": True,
                "is_active": True,
            },
        )
        admin.is_active = True
        admin.is_staff = True
        admin.is_superuser = True
        admin.is_platform_admin = True
        admin.set_password("Admin1234!")
        admin.save()

        
        # --- Fase 3: catálogo e inventario demo ---
        self.stdout.write("Creando catálogo demo...")
        from decimal import Decimal
        from apps.catalog.models import Category, Brand, UnitOfMeasure, Product, SalesChannel, PriceList
        from apps.inventory.services import InventoryService

        unit, _ = UnitOfMeasure.objects.get_or_create(
            company=company, code="UND",
            defaults={"tenant": tenant, "name": "Unidad", "is_base": True},
        )
        UnitOfMeasure.objects.get_or_create(
            company=company, code="CAJ",
            defaults={"tenant": tenant, "name": "Caja", "symbol": "cj"},
        )
        cat, _ = Category.objects.get_or_create(
            company=company, code="AUTO",
            defaults={"tenant": tenant, "name": "Automotriz"},
        )
        brand, _ = Brand.objects.get_or_create(
            company=company, name="Genérico",
            defaults={"tenant": tenant},
        )
        SalesChannel.objects.get_or_create(
            company=company, code="POS",
            defaults={"tenant": tenant, "name": "Punto de venta"},
        )
        PriceList.objects.get_or_create(
            company=company, code="GENERAL",
            defaults={"tenant": tenant, "name": "Lista general", "currency": "VES", "is_default": True},
        )

        products_data = [
            ("ACE-20W50", "Aceite 20W50 1L", Decimal("12.50"), Decimal("22.00"), Decimal("10")),
            ("FIL-ACE", "Filtro de aceite", Decimal("5.00"), Decimal("12.00"), Decimal("15")),
            ("BUJ-STD", "Bujía estándar", Decimal("3.00"), Decimal("8.50"), Decimal("20")),
        ]
        warehouse = Warehouse.objects.filter(company=company).first()
        for sku, name, cost, price, qty in products_data:
            prod, created = Product.objects.get_or_create(
                company=company, sku=sku,
                defaults={
                    "tenant": tenant,
                    "name": name,
                    "category": cat,
                    "brand": brand,
                    "unit": unit,
                    "cost": cost,
                    "sale_price": price,
                    "min_stock": Decimal("5"),
                    "track_inventory": True,
                    "product_type": Product.TYPE_PHYSICAL,
                },
            )
            if created and warehouse:
                InventoryService.create_initial_stock(
                    company=company,
                    warehouse=warehouse,
                    product=prod,
                    quantity=qty,
                    unit_cost=cost,
                )


        
        self.stdout.write("Creando proveedor demo...")
        from apps.suppliers.models import Supplier, SupplierContact
        from datetime import date as date_cls
        from apps.purchasing.models import PurchaseOrder, PurchaseOrderLine
        supplier, _ = Supplier.objects.get_or_create(
            company=company, code="PROV-DEMO",
            defaults={
                "tenant": tenant,
                "legal_name": "Proveedor Demo CA",
                "trade_name": "ProvDemo",
                "tax_id": "J-22222222-2",
                "currency": "USD",
                "credit_days": 15,
                "email": "compras@provdemo.com",
            },
        )
        SupplierContact.objects.get_or_create(
            company=company, supplier=supplier, name="Contacto Compras",
            defaults={"tenant": tenant, "email": "contacto@provdemo.com", "is_primary": True},
        )



        self.stdout.write("Creando cliente y canal de ventas demo...")
        from apps.customers.models import Customer, CustomerContact
        from apps.sales.models import PaymentMethod, CommissionRule
        from apps.catalog.models import SalesChannel as CatChannel

        customer, _ = Customer.objects.get_or_create(
            company=company, code="CLI-DEMO",
            defaults={
                "tenant": tenant,
                "person_type": Customer.PersonType.LEGAL,
                "legal_name": "Cliente Demo CA",
                "trade_name": "CliDemo",
                "tax_id": "J-33333333-3",
                "email": "cliente@demo.com",
                "credit_limit": Decimal("5000.00"),
                "credit_days": 30,
                "classification": Customer.Classification.WHOLESALE,
            },
        )
        CustomerContact.objects.get_or_create(
            company=company, customer=customer, name="Compras Cliente",
            defaults={"tenant": tenant, "email": "compras@cliente.com", "is_primary": True},
        )
        Customer.objects.get_or_create(
            company=company, code="WALK-IN",
            defaults={
                "tenant": tenant,
                "person_type": Customer.PersonType.NATURAL,
                "full_name": "Cliente ocasional",
                "tax_id": "V-00000000",
                "classification": Customer.Classification.OCCASIONAL,
                "credit_limit": 0,
                "credit_days": 0,
            },
        )
        PaymentMethod.objects.get_or_create(
            company=company, code="CASH-USD",
            defaults={
                "tenant": tenant, "name": "Efectivo USD",
                "method_type": PaymentMethod.MethodType.CASH, "currency": "USD",
            },
        )
        PaymentMethod.objects.get_or_create(
            company=company, code="CASH-VES",
            defaults={
                "tenant": tenant, "name": "Efectivo Bs",
                "method_type": PaymentMethod.MethodType.CASH, "currency": "VES",
            },
        )
        PaymentMethod.objects.get_or_create(
            company=company, code="TRANSFER-VES",
            defaults={
                "tenant": tenant, "name": "Transferencia Bs",
                "method_type": PaymentMethod.MethodType.TRANSFER,
                "currency": "VES", "requires_reference": True,
            },
        )
        PaymentMethod.objects.get_or_create(
            company=company, code="TRANSFER-USD",
            defaults={
                "tenant": tenant, "name": "Transferencia USD",
                "method_type": PaymentMethod.MethodType.TRANSFER,
                "currency": "USD", "requires_reference": True,
            },
        )
        PaymentMethod.objects.get_or_create(
            company=company, code="CREDIT",
            defaults={
                "tenant": tenant, "name": "Crédito cliente",
                "method_type": PaymentMethod.MethodType.CREDIT, "currency": "USD",
            },
        )
        # Desactivar códigos genéricos antiguos que duplican CASH-USD / TRANSFER-*
        PaymentMethod.objects.filter(
            company=company, code__in=["CASH", "TRANSFER"]
        ).update(is_active=False)
        CommissionRule.objects.get_or_create(
            company=company, name="General 2%",
            defaults={"tenant": tenant, "percent": Decimal("2.00")},
        )


        self.stdout.write("Creando finanzas demo...")
        from apps.currencies.models import Currency, ExchangeRate
        from apps.cash_registers.models import CashRegister
        from apps.treasury.models import FinancialAccount
        from apps.expenses.models import ExpenseCategory

        Currency.objects.get_or_create(code="VES", defaults={"name": "Bolívar", "symbol": "Bs"})
        Currency.objects.get_or_create(code="USD", defaults={"name": "Dólar", "symbol": "$"})
        # Puede haber varias tasas el mismo día (seed_block_a / corridas previas)
        rate_qs = ExchangeRate.objects.filter(
            company=company,
            base_currency="USD",
            quote_currency="VES",
            effective_date=dj_timezone.localdate(),
            is_active=True,
        )
        if not rate_qs.exists():
            ExchangeRate.objects.create(
                company=company,
                tenant=tenant,
                base_currency="USD",
                quote_currency="VES",
                effective_date=dj_timezone.localdate(),
                rate=Decimal("36.50"),
                source="manual",
            )
        CashRegister.objects.get_or_create(
            company=company, code="CAJA-1",
            defaults={"tenant": tenant, "name": "Caja principal", "branch": branch, "currency": "VES"},
        )
        FinancialAccount.objects.get_or_create(
            company=company, code="BANCO-VES",
            defaults={"tenant": tenant, "name": "Banco VES", "account_type": "bank", "currency": "VES", "branch": branch},
        )
        FinancialAccount.objects.get_or_create(
            company=company, code="BANCO-USD",
            defaults={"tenant": tenant, "name": "Banco USD", "account_type": "bank", "currency": "USD", "branch": branch},
        )
        ExpenseCategory.objects.get_or_create(
            company=company, code="OPS",
            defaults={"tenant": tenant, "name": "Gastos operativos"},
        )


        self.stdout.write("Creando fiscalidad demo...")
        from apps.taxes.models import Tax, TaxRate
        from apps.invoicing.models import DocumentSeries, EmissionProvider, DocumentTemplate
        tax, _ = Tax.objects.get_or_create(
            company=company, code="IVA",
            defaults={"tenant": tenant, "name": "Impuesto al valor agregado", "tax_type": Tax.TaxType.VAT},
        )
        TaxRate.objects.get_or_create(
            company=company, code="IVA16",
            defaults={
                "tenant": tenant, "tax": tax, "name": "IVA 16%", "rate_percent": Decimal("16.00"),
                "valid_from": dj_timezone.localdate(), "is_default": True,
            },
        )
        TaxRate.objects.get_or_create(
            company=company, code="IVA0",
            defaults={
                "tenant": tenant, "tax": tax, "name": "IVA 0% / Exento", "rate_percent": Decimal("0"),
                "valid_from": dj_timezone.localdate(),
            },
        )
        DocumentSeries.objects.get_or_create(
            company=company, code="FAC-A",
            defaults={
                "tenant": tenant, "name": "Facturas serie A", "document_type": "invoice",
                "prefix": "A-", "next_number": 1, "padding": 8, "is_fiscal": True,
                "control_number_next": 1, "branch": branch,
            },
        )
        DocumentSeries.objects.get_or_create(
            company=company, code="NC-A",
            defaults={
                "tenant": tenant, "name": "Notas de crédito A", "document_type": "credit_note",
                "prefix": "NC-", "next_number": 1, "padding": 8, "is_fiscal": True, "branch": branch,
            },
        )
        DocumentSeries.objects.get_or_create(
            company=company, code="ND-A",
            defaults={
                "tenant": tenant, "name": "Notas de débito A", "document_type": "debit_note",
                "prefix": "ND-", "next_number": 1, "padding": 8, "is_fiscal": True, "branch": branch,
            },
        )
        EmissionProvider.objects.get_or_create(
            company=company, code="MANUAL",
            defaults={
                "tenant": tenant, "name": "Emisión manual", "provider_type": "manual", "is_default": True,
            },
        )
        DocumentTemplate.objects.get_or_create(
            company=company, code="FAC-DEFAULT",
            defaults={
                "tenant": tenant, "name": "Plantilla factura", "document_type": "invoice",
                "body_html": "<h1>Factura {{number}}</h1>", "is_default": True,
            },
        )

        try:
            from apps.notifications.models import Notification
            Notification.objects.get_or_create(
                company=company, user=user, title="Bienvenido a SIGE",
                defaults={
                    "tenant": tenant,
                    "channel": "in_app",
                    "level": "info",
                    "body": "Sistema listo. Revisa notificaciones, auditoría y producción en el menú Especializados.",
                },
            )
        except Exception:
            pass

        self.stdout.write(self.style.SUCCESS("Demo listo."))
        self.stdout.write(self.style.WARNING(
            "⚠ SOLO DESARROLLO: estas credenciales NO deben usarse en producción ni publicarse."
        ))
        self.stdout.write("  Usuario demo: demo@sige.rammerbot.com / Demo1234!")
        self.stdout.write("  Admin plataforma: admin@rammerbot.com / Admin1234!")
        self.stdout.write(f"  Tenant: {tenant.slug} ({tenant.id})")
        self.stdout.write(f"  Empresa: {company.code} ({company.id})")
        self.stdout.write(f"  Sucursal: {branch.code} ({branch.id})")
