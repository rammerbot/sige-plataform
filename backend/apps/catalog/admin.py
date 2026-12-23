from django.contrib import admin
from apps.catalog.models import (
    Category, Brand, UnitOfMeasure, UnitConversion, Product, ProductVariant,
    ProductBarcode, SalesChannel, PriceList, ProductPrice,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "company", "parent", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "code")
    raw_id_fields = ("tenant", "company", "parent")


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "is_active")
    search_fields = ("name",)
    raw_id_fields = ("tenant", "company")


@admin.register(UnitOfMeasure)
class UnitAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "company", "is_base")
    raw_id_fields = ("tenant", "company")


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 0
    fields = ("sku", "name", "barcode", "cost", "sale_price", "is_active")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("sku", "name", "product_type", "company", "sale_price", "is_active")
    list_filter = ("product_type", "is_active", "track_inventory")
    search_fields = ("sku", "name", "barcode")
    raw_id_fields = ("tenant", "company", "category", "brand", "unit")
    inlines = [ProductVariantInline]


@admin.register(SalesChannel)
class SalesChannelAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "company", "is_active")
    raw_id_fields = ("tenant", "company")


@admin.register(PriceList)
class PriceListAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "company", "currency", "is_default")
    raw_id_fields = ("tenant", "company")
