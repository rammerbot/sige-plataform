from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from rest_framework import viewsets
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember
from apps.catalog.views import CompanyScopedMixin
from apps.sales.models import CommissionRule, CommissionEntry
from rest_framework import serializers
from .services import CommissionService


class CommissionRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommissionRule
        fields = ["id", "name", "percent", "seller", "channel", "is_active", "created_at"]
        read_only_fields = ["id"]


class CommissionEntrySerializer(serializers.ModelSerializer):
    seller_email = serializers.CharField(source="seller.email", read_only=True)

    class Meta:
        model = CommissionEntry
        fields = ["id", "sale", "seller", "seller_email", "rule", "base_amount", "percent", "amount", "created_at"]
        read_only_fields = fields


class CommissionRuleViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = CommissionRuleSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_queryset(self):
        return self.get_company_queryset(CommissionRule.objects.all())

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant)


class CommissionEntryViewSet(CompanyScopedMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = CommissionEntrySerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_queryset(self):
        return self.get_company_queryset(CommissionEntry.objects.select_related("seller", "sale"))


class CommissionSummaryView(APIView):
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get(self, request):
        company = getattr(request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        return Response(CommissionService.summary_by_seller(
            company, request.query_params.get("date_from"), request.query_params.get("date_to")
        ))
