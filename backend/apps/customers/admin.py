from django.contrib import admin
from .models import Customer, CustomerContact, CustomerTag, CustomerInteraction


class ContactInline(admin.TabularInline):
    model = CustomerContact
    extra = 0


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("code", "display_name", "tax_id", "classification", "credit_limit", "company", "is_active")
    list_filter = ("classification", "person_type", "is_active")
    search_fields = ("code", "full_name", "legal_name", "tax_id")
    inlines = [ContactInline]


@admin.register(CustomerTag)
class CustomerTagAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "color")


@admin.register(CustomerInteraction)
class CustomerInteractionAdmin(admin.ModelAdmin):
    list_display = ("subject", "customer", "interaction_type", "completed", "created_at")
    list_filter = ("interaction_type", "completed")
