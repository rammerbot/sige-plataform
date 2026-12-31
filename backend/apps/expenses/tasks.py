"""Tareas Celery – generación de gastos recurrentes."""
from celery import shared_task
from django.utils import timezone


@shared_task(name="expenses.generate_recurring_due")
def generate_recurring_due():
    """Ejecutar diariamente vía Celery Beat."""
    from apps.expenses.services import RecurringExpenseService

    generated = RecurringExpenseService.generate_due(as_of=timezone.localdate())
    return {"generated": len(generated), "ids": [str(e.id) for e in generated]}
