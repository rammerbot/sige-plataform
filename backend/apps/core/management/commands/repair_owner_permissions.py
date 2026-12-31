from django.core.management.base import BaseCommand
from apps.permissions.models import Permission, Role, RolePermission, UserMembership
from apps.permissions.enforcement import PERMISSION_CATALOG


class Command(BaseCommand):
    help = "Asegura rol owner + todos los permisos para membresías is_owner=True"

    def handle(self, *args, **options):
        for code, name in PERMISSION_CATALOG:
            module = code.split(".")[0] if "." in code else "core"
            Permission.objects.get_or_create(code=code, defaults={"name": name, "module": module})

        fixed = 0
        for m in UserMembership.objects.filter(is_owner=True, is_active=True).select_related("company", "tenant"):
            company = m.company
            tenant = m.tenant
            role, _ = Role.objects.get_or_create(
                tenant=tenant,
                company=company,
                code="owner",
                defaults={"name": "Propietario", "description": "Acceso total"},
            )
            for perm in Permission.objects.all():
                RolePermission.objects.get_or_create(role=role, permission=perm)
            if m.role_id != role.id:
                m.role = role
                m.save(update_fields=["role", "updated_at"])
                fixed += 1
            else:
                fixed += 1
        self.stdout.write(self.style.SUCCESS(f"Membresías owner reparadas: {fixed}"))
