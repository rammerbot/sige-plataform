from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone


class Command(BaseCommand):
    help = "Seed políticas de aprobación y gasto recurrente (Fase 1)"

    def handle(self, *args, **options):
        from apps.companies.models import Company
        from apps.expenses.models import ExpenseCategory, ExpenseApprovalPolicy, RecurringExpense

        for company in Company.objects.filter(is_active=True):
            cat, _ = ExpenseCategory.objects.get_or_create(
                company=company,
                code="OP",
                defaults={"tenant": company.tenant, "name": "Gastos operativos"},
            )
            ExpenseApprovalPolicy.objects.get_or_create(
                company=company,
                name="Aprobación media (≥100 USD)",
                defaults={
                    "tenant": company.tenant,
                    "min_amount": Decimal("100"),
                    "currency": "USD",
                    "required_permission": "expenses.approve",
                    "priority": 50,
                    "is_enabled": True,
                },
            )
            ExpenseApprovalPolicy.objects.get_or_create(
                company=company,
                name="Aprobación alta (≥1000 USD)",
                defaults={
                    "tenant": company.tenant,
                    "min_amount": Decimal("1000"),
                    "currency": "USD",
                    "required_permission": "expenses.approve",
                    "priority": 10,
                    "is_enabled": True,
                },
            )
            branch = company.branch_set.filter(is_active=True).first()
            if branch:
                RecurringExpense.objects.get_or_create(
                    company=company,
                    code="RENT-HQ",
                    defaults={
                        "tenant": company.tenant,
                        "name": "Alquiler sede",
                        "category": cat,
                        "branch": branch,
                        "description": "Alquiler mensual sede principal",
                        "amount": Decimal("500.00"),
                        "currency": "USD",
                        "frequency": "monthly",
                        "day_of_month": 1,
                        "next_run": timezone.localdate(),
                        "auto_submit": True,
                        "is_enabled": True,
                    },
                )
            self.stdout.write(self.style.SUCCESS(f"OK company={company}"))
