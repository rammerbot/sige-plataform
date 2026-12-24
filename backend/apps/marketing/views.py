from decimal import Decimal
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from apps.core.permissions import IsAuthenticatedAndActive, IsTenantMember
from apps.catalog.views import CompanyScopedMixin
from .models import Campaign, Coupon, Promotion
from .serializers import CampaignSerializer, CouponSerializer, PromotionSerializer
from .services import CouponService


class CampaignViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = CampaignSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_queryset(self):
        return self.get_company_queryset(Campaign.objects.all())

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant)


class CouponViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = CouponSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_queryset(self):
        return self.get_company_queryset(Coupon.objects.all())

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant)

    @action(detail=False, methods=["post"])
    def validate_code(self, request):
        company = getattr(request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        try:
            coupon = CouponService.validate(
                company, request.data.get("code", ""),
                Decimal(str(request.data.get("order_amount", "0"))),
            )
            discount = CouponService.apply_discount(
                coupon, Decimal(str(request.data.get("order_amount", "0")))
            )
        except Exception as e:
            raise ValidationError(str(e))
        return Response({"code": coupon.code, "discount": str(discount), "coupon_id": str(coupon.id)})


class PromotionViewSet(CompanyScopedMixin, viewsets.ModelViewSet):
    serializer_class = PromotionSerializer
    permission_classes = [IsAuthenticatedAndActive, IsTenantMember]

    def get_queryset(self):
        return self.get_company_queryset(Promotion.objects.all())

    def perform_create(self, serializer):
        company = getattr(self.request, "company", None)
        if not company:
            raise ValidationError({"company": "Se requiere X-Company-ID."})
        serializer.save(company=company, tenant=company.tenant)
