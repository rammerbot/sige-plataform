from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    DocumentSeriesViewSet, DocumentTemplateViewSet, EmissionProviderViewSet, FiscalDocumentViewSet,
)

router = DefaultRouter()
router.register("series", DocumentSeriesViewSet, basename="document-series")
router.register("templates", DocumentTemplateViewSet, basename="document-templates")
router.register("providers", EmissionProviderViewSet, basename="emission-providers")
router.register("documents", FiscalDocumentViewSet, basename="fiscal-documents")

urlpatterns = [path("", include(router.urls))]
