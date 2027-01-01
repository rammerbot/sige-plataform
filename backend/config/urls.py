from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/v1/", include("apps.core.urls")),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/tenants/", include("apps.tenants.urls")),
    path("api/v1/platform/", include("apps.platform.urls")),
    path("api/v1/companies/", include("apps.companies.urls")),
    path("api/v1/branches/", include("apps.branches.urls")),
    path("api/v1/warehouses/", include("apps.warehouses.urls")),
    path("api/v1/catalog/", include("apps.catalog.urls")),
    path("api/v1/inventory/", include("apps.inventory.urls")),
    path("api/v1/", include("apps.suppliers.urls")),
    path("api/v1/purchasing/", include("apps.purchasing.urls")),
    path("api/v1/", include("apps.customers.urls")),
    path("api/v1/sales/", include("apps.sales.urls")),
    path("api/v1/currencies/", include("apps.currencies.urls")),
    path("api/v1/cash/", include("apps.cash_registers.urls")),
    path("api/v1/treasury/", include("apps.treasury.urls")),
    path("api/v1/", include("apps.receivables.urls")),
    path("api/v1/", include("apps.payables.urls")),
    path("api/v1/expenses/", include("apps.expenses.urls")),
    path("api/v1/taxes/", include("apps.taxes.urls")),
    path("api/v1/invoicing/", include("apps.invoicing.urls")),
    path("api/v1/reports/", include("apps.reports.urls")),

    path("api/v1/pos/", include("apps.pos.urls")),

    path("api/v1/commissions/", include("apps.commissions.urls")),

    path("api/v1/permissions/", include("apps.permissions.urls")),

    path("api/v1/audit/", include("apps.audit.urls")),

    path("api/v1/production/", include("apps.production.urls")),

    path("api/v1/marketing/", include("apps.marketing.urls")),

    path("api/v1/imports/", include("apps.imports.urls")),

    path("api/v1/integrations/", include("apps.integrations.urls")),

    path("api/v1/notifications/", include("apps.notifications.urls")),
]

# Admin de Django solo disponible en modo DEBUG (desarrollo)
if settings.DEBUG:
    urlpatterns += [
        path("admin/", admin.site.urls),
    ]
