from django.contrib import admin
from apps.branches.models import Branch


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "company", "is_main", "city", "is_active")
    list_filter = ("is_active", "is_main")
    search_fields = ("name", "code", "company__legal_name")
    raw_id_fields = ("tenant", "company")
