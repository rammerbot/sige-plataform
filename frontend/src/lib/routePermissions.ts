/**
 * Mapa de rutas → permisos requeridos.
 * Si la ruta no está listada, es accesible para cualquier usuario autenticado.
 * Soporta prefijos (startsWith).
 */
export const ROUTE_PERMISSIONS: { prefix: string; permission: string | string[] }[] = [
  // Administración
  { prefix: "/settings/roles", permission: "permissions.manage" },
  { prefix: "/settings/users", permission: "permissions.manage" },
  { prefix: "/settings/company", permission: "settings.manage" },
  { prefix: "/settings/branches", permission: "settings.manage" },
  { prefix: "/settings/payment-methods", permission: "settings.manage" },

  // Fiscal
  { prefix: "/fiscal", permission: "fiscal.view" },

  // Auditoría / integraciones
  { prefix: "/audit", permission: "audit.view" },
  { prefix: "/integrations", permission: "integrations.manage" },

  // Finanzas sensibles
  { prefix: "/treasury/reconciliations", permission: "treasury.reconcile" },
  { prefix: "/treasury/accounts", permission: "treasury.view" },
  { prefix: "/treasury", permission: "treasury.view" },
  { prefix: "/commissions", permission: "commissions.view" },

  // Catálogo
  { prefix: "/catalog/products", permission: "catalog.manage" },
  { prefix: "/catalog/categories", permission: "catalog.manage" },
  { prefix: "/catalog/units", permission: "catalog.manage" },
  { prefix: "/catalog", permission: "catalog.view" },

  // Compras
  { prefix: "/purchasing", permission: "purchasing.view" },
  { prefix: "/suppliers", permission: "purchasing.view" },

  { prefix: "/cash/registers", permission: "cash.open" },

  // Inventario avanzado
  { prefix: "/inventory/counts", permission: "inventory.count" },
  { prefix: "/inventory/transfers", permission: "inventory.transfer" },

  { prefix: "/expenses/categories", permission: "expenses.view" },

  // Reportes
  { prefix: "/reports", permission: "reports.view" },

  // Especializados
  { prefix: "/production", permission: "production.view" },
  { prefix: "/marketing", permission: "marketing.view" },
  { prefix: "/imports", permission: "imports.manage" },
];

export function requiredPermissionFor(pathname: string): string | string[] | null {
  // Ordenar por prefijo más largo primero
  const sorted = [...ROUTE_PERMISSIONS].sort((a, b) => b.prefix.length - a.prefix.length);
  for (const rule of sorted) {
    if (pathname === rule.prefix || pathname.startsWith(rule.prefix + "/")) {
      return rule.permission;
    }
  }
  return null;
}

// Nota: hasPermission() en AuthContext devuelve true si el usuario no tiene
// códigos cargados (modo demo / platform admin). Cuando el rol tiene códigos,
// el PermissionGuard bloquea rutas no autorizadas y redirige a /dashboard?forbidden=1.

