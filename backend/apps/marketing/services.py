from decimal import Decimal
from django.utils import timezone
from django.core.exceptions import ValidationError


class CouponService:
    @classmethod
    def validate(cls, company, code, order_amount=Decimal("0")):
        from apps.marketing.models import Coupon
        try:
            coupon = Coupon.objects.get(company=company, code__iexact=code, is_active=True)
        except Coupon.DoesNotExist:
            raise ValidationError("Cupón no válido.")
        today = timezone.localdate()
        if coupon.valid_from and today < coupon.valid_from:
            raise ValidationError("Cupón aún no vigente.")
        if coupon.valid_to and today > coupon.valid_to:
            raise ValidationError("Cupón vencido.")
        if coupon.max_uses is not None and coupon.used_count >= coupon.max_uses:
            raise ValidationError("Cupón agotado.")
        if order_amount < coupon.min_order_amount:
            raise ValidationError(f"Monto mínimo {coupon.min_order_amount}.")
        return coupon

    @classmethod
    def apply_discount(cls, coupon, amount):
        amount = Decimal(str(amount))
        if coupon.discount_type == coupon.DiscountType.PERCENT:
            return (amount * coupon.value / Decimal("100")).quantize(Decimal("0.01"))
        return min(coupon.value, amount)

    @classmethod
    def redeem(cls, coupon):
        coupon.used_count += 1
        coupon.save(update_fields=["used_count", "updated_at"])
        return coupon
