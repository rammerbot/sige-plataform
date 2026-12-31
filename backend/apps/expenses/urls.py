from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    ExpenseCategoryViewSet,
    ExpenseViewSet,
    ExpenseApprovalPolicyViewSet,
    RecurringExpenseViewSet,
)

router = DefaultRouter()
router.register("categories", ExpenseCategoryViewSet, basename="expense-categories")
router.register("policies", ExpenseApprovalPolicyViewSet, basename="expense-policies")
router.register("recurring", RecurringExpenseViewSet, basename="expense-recurring")
router.register("expenses", ExpenseViewSet, basename="expenses")

urlpatterns = [path("", include(router.urls))]
