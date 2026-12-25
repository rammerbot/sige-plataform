"""
Activa Row Level Security opcional en PostgreSQL para tablas company-scoped.

Uso:
  SIGE_ENABLE_RLS=true python manage.py enable_rls
  python manage.py enable_rls --dry-run

Requisito: la sesión de BD debe definir app.current_company_id
(el middleware puede set_config en cada request – ver apply_rls_context).

Política típica:
  USING (company_id::text = current_setting('app.current_company_id', true))
"""
from django.core.management.base import BaseCommand
from django.db import connection


# Tablas operativas principales (ajustar si el nombre físico difiere)
TARGET_TABLES = [
    "sales_sale",
    "sales_saleline",
    "sales_salepayment",
    "inventory_stockbalance",
    "inventory_stockdocument",
    "inventory_stockmovement",
    "purchasing_purchaseorder",
    "purchasing_goodsreceipt",
    "purchasing_supplierinvoice",
    "cash_registers_cashsession",
    "cash_registers_cashmovement",
    "receivables_accountreceivable",
    "payables_accountpayable",
    "catalog_product",
    "customers_customer",
]


class Command(BaseCommand):
    help = "Habilita RLS opcional por company_id en PostgreSQL"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--disable", action="store_true", help="Desactiva RLS en las tablas")

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            self.stderr.write("RLS solo aplica a PostgreSQL.")
            return

        dry = options["dry_run"]
        disable = options["disable"]
        existing = set(connection.introspection.table_names())

        with connection.cursor() as cursor:
            for table in TARGET_TABLES:
                if table not in existing:
                    self.stdout.write(self.style.WARNING(f"skip (no existe): {table}"))
                    continue
                if disable:
                    sql = f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY;'
                else:
                    pol = f"{table}_company_isolation"
                    stmts = [
                        f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY;',
                        f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY;',
                        f'DROP POLICY IF EXISTS "{pol}" ON "{table}";',
                        f'''CREATE POLICY "{pol}" ON "{table}"
                            FOR ALL
                            USING (
                              company_id::text = current_setting('app.current_company_id', true)
                              OR current_setting('app.current_company_id', true) = ''
                              OR current_setting('app.bypass_rls', true) = '1'
                            )
                            WITH CHECK (
                              company_id::text = current_setting('app.current_company_id', true)
                              OR current_setting('app.bypass_rls', true) = '1'
                            );''',
                    ]
                    for sql in stmts:
                        self.stdout.write(sql if dry else f"OK {table}")
                        if not dry:
                            cursor.execute(sql)
                    continue
                self.stdout.write(sql if dry else f"OK disable {table}")
                if not dry:
                    cursor.execute(sql)

        self.stdout.write(self.style.SUCCESS(
            "RLS " + ("simulado" if dry else ("desactivado" if disable else "activado"))
        ))
