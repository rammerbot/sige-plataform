"use client";

import Link from "next/link";
import { useState, useMemo, useEffect } from "react";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Package,
  Warehouse,
  ShoppingCart,
  Truck,
  BarChart3,
  Wallet,
  Users,
  LogOut,
  FileText,
  RotateCcw,
  Building2,
  ArrowLeftRight,
  ClipboardList,
  Bell,
  Landmark,
  Receipt,
  Shield,
  Factory,
  ScrollText,
  Megaphone,
  Upload,
  Plug,
  Percent,
  Settings,
  ChevronDown,
  ChevronRight,
  Search,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { usePlanFlags } from "@/hooks/usePlanFlags";
import type { PlanFlagKey } from "@/lib/routePlanFlags";
import { navItemVisible } from "@/lib/routePlanFlags";
import clsx from "clsx";

type NavItem = { href: string; label: string; icon: LucideIcon; permission?: string | string[]; planFlag?: PlanFlagKey };
type NavGroup = { id: string; label: string; items: NavItem[] };

const navGroups: NavGroup[] = [
  {
    id: "ops",
    label: "Operación",
    items: [
      { href: "/sales/new", label: "Punto de venta", icon: ShoppingCart },
      { href: "/sales", label: "Historial ventas", icon: Receipt },
      { href: "/sales/returns", label: "Devoluciones", icon: RotateCcw },
      { href: "/customers", label: "Clientes", icon: Users },
      { href: "/catalog/products", label: "Productos", icon: Package, permission: "catalog.manage" },
      { href: "/catalog/categories", label: "Categorías", icon: Package, permission: "catalog.manage" },
      { href: "/catalog/units", label: "Unidades", icon: Package, permission: "catalog.manage" },
    ],
  },
  {
    id: "supply",
    label: "Compras e inventario",
    items: [
      { href: "/purchasing", label: "Órdenes de compra", icon: Truck, permission: "purchasing.view" },
      { href: "/purchasing/invoices", label: "Facturas de compra", icon: FileText, permission: "purchasing.view" },
      { href: "/suppliers", label: "Proveedores", icon: Building2 },
      { href: "/inventory", label: "Existencias", icon: Warehouse },
      { href: "/inventory/transfers", label: "Transferencias", icon: ArrowLeftRight },
      { href: "/inventory/counts", label: "Conteo físico", icon: ClipboardList },
      { href: "/inventory/alerts", label: "Alertas stock", icon: Bell },
    ],
  },
  {
    id: "finance",
    label: "Finanzas",
    items: [
      { href: "/cash", label: "Caja / sesiones", icon: Wallet },
      { href: "/cash/registers", label: "Cajas (config)", icon: Wallet },
      { href: "/receivables", label: "Cuentas por cobrar", icon: Wallet },
      { href: "/purchasing/payables", label: "Cuentas por pagar", icon: Wallet },
      { href: "/expenses/categories", label: "Cat. de gastos", icon: Wallet, permission: "expenses.view" },
      { href: "/expenses", label: "Gastos", icon: Receipt },
      { href: "/treasury", label: "Tesorería", icon: Landmark, permission: "treasury.view" },
      { href: "/treasury/accounts", label: "Cuentas tesorería", icon: Landmark, permission: "treasury.view" },
      { href: "/commissions", label: "Comisiones", icon: Percent, permission: "commissions.view" },
    ],
  },
  {
    id: "fiscal",
    label: "Fiscal y control",
    items: [
      { href: "/fiscal", label: "Documentos fiscales", icon: FileText },
      { href: "/fiscal/series", label: "Series", icon: FileText, planFlag: "fiscal_invoicing" },
      { href: "/fiscal/taxes", label: "Impuestos", icon: FileText },
    ],
  },
  {
    id: "analytics",
    label: "Análisis",
    items: [
      { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { href: "/reports", label: "Reportes", icon: BarChart3, permission: "reports.view", planFlag: "advanced_reports" },
    ],
  },
  {
    id: "specialized",
    label: "Especializados",
    items: [
      { href: "/production", label: "Producción", icon: Factory, permission: "production.view", planFlag: "production" },
      { href: "/marketing", label: "Marketing", icon: Megaphone, permission: "marketing.view" },
      { href: "/imports", label: "Importaciones", icon: Upload, permission: "imports.manage" },
      { href: "/integrations", label: "Integraciones", icon: Plug, permission: "integrations.manage", planFlag: "api" },
      { href: "/notifications", label: "Notificaciones", icon: Bell },
      { href: "/audit", label: "Auditoría", icon: ScrollText, permission: "audit.view" },
    ],
  },
  {
    id: "admin",
    label: "Administración",
    items: [
      { href: "/settings/company", label: "Empresa", icon: Settings },
      { href: "/settings/branches", label: "Sucursales", icon: Building2, permission: "settings.manage" },
      { href: "/settings/payment-methods", label: "Métodos de pago", icon: Wallet, permission: "settings.manage" },
      { href: "/settings/roles", label: "Roles y permisos", icon: Shield, permission: "permissions.manage" },
      { href: "/settings/users", label: "Usuarios / membresías", icon: Users, permission: "permissions.manage" },
    ],
  },
];

function isActive(pathname: string, href: string) {
  if (pathname === href) return true;
  if (href === "/sales/new") return pathname === "/sales/new";
  if (href === "/sales") {
    return (
      pathname === "/sales" ||
      (pathname.startsWith("/sales/") &&
        !pathname.startsWith("/sales/new") &&
        !pathname.startsWith("/sales/returns"))
    );
  }
  if (href === "/inventory") {
    return pathname === "/inventory" || pathname === "/inventory/kardex";
  }
  if (href === "/fiscal") {
    return (
      pathname === "/fiscal" ||
      (pathname.startsWith("/fiscal/") &&
        !pathname.startsWith("/fiscal/series") &&
        !pathname.startsWith("/fiscal/taxes"))
    );
  }
  if (href === "/purchasing/invoices") {
    return pathname.startsWith("/purchasing/invoices");
  }
  if (href === "/purchasing") {
    return (
      pathname === "/purchasing" ||
      pathname.startsWith("/purchasing/new") ||
      !!pathname.match(/^\/purchasing\/[^/]+$/)
    );
  }
  return pathname.startsWith(href + "/");
}

export function Sidebar() {
  const pathname = usePathname();
  const { logout, user, hasPermission } = useAuth();
  const { flags: planFlags } = usePlanFlags();
  const isPlatform = Boolean(user?.is_platform_admin || user?.is_superuser);
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>(() => {
    const initial: Record<string, boolean> = {};
    navGroups.forEach((g) => { initial[g.id] = true; });
    return initial;
  });
  const [query, setQuery] = useState("");


  // Expandir el grupo que contiene la ruta activa
  useEffect(() => {
    const activeGroup = navGroups.find((g) =>
      g.items.some((i) => pathname === i.href || pathname.startsWith(i.href + "/"))
    );
    if (activeGroup) {
      setCollapsed((prev) => ({ ...prev, [activeGroup.id]: false }));
    }
  }, [pathname]);

  const toggle = (id: string) => setCollapsed((prev) => ({ ...prev, [id]: !prev[id] }));

  const filteredGroups = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return navGroups;
    return navGroups
      .map((g) => ({
        ...g,
        items: g.items.filter((i) => i.label.toLowerCase().includes(q) || i.href.toLowerCase().includes(q)),
      }))
      .filter((g) => g.items.length > 0);
  }, [query]);

  return (
    <aside className="w-60 shrink-0 bg-[#20272B] text-white flex flex-col min-h-screen shadow-xl">
      <div className="px-4 py-5 border-b border-white/10">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-[#EF7522] flex items-center justify-center font-bold text-sm shadow-md shadow-orange-900/30">
            SG
          </div>
          <div>
            <div className="font-bold tracking-tight text-sm">SIGE</div>
            <div className="text-[10px] text-white/45 font-medium">RammerBot Platform</div>
          </div>
        </div>
      </div>

      <div className="px-3 py-2 border-b border-white/10">
        <div className="relative">
          <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-white/40" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Buscar menú…"
            className="w-full bg-white/10 border border-white/10 rounded-lg pl-8 pr-3 py-1.5 text-xs text-white placeholder:text-white/40 focus:outline-none focus:border-[#EF7522]"
          />
        </div>
      </div>

      <nav className="flex-1 px-2.5 py-3 overflow-y-auto space-y-4">
        {(user?.is_platform_admin || user?.is_superuser) ? (
          <div className="space-y-0.5">
            <Link href="/platform" className="flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] font-medium bg-[#EF7522] text-white">
              <Shield size={15} />
              <span>Panel de plataforma</span>
            </Link>
          </div>
        ) : (
        <>
        {filteredGroups.map((group) => (
          <div key={group.id}>
            <button
              type="button"
              onClick={() => toggle(group.id)}
              className="w-full flex items-center justify-between px-3 mb-1.5 text-[10px] font-bold uppercase tracking-wider text-white/35 hover:text-white/60"
            >
              <span>{group.label}</span>
              {collapsed[group.id] ? <ChevronRight size={12} /> : <ChevronDown size={12} />}
            </button>
            {!collapsed[group.id] && (
            <div className="space-y-0.5">
              {group.items
                .filter((item) => {
                  if (item.permission && !hasPermission(item.permission)) return false;
                  if (isPlatform) return true;
                  if (item.planFlag && !planFlags[item.planFlag]) return false;
                  if (!navItemVisible(item.href, planFlags, item.planFlag)) return false;
                  return true;
                })
                .map((item) => {
                const active = isActive(pathname, item.href);
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={clsx(
                      "flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] font-medium transition",
                      active
                        ? "bg-[#EF7522] text-white shadow-md shadow-orange-900/30 ring-1 ring-white/10"
                        : "text-white/65 hover:bg-white/10 hover:text-white"
                    )}
                  >
                    <Icon size={15} className="shrink-0 opacity-90" />
                    <span className="truncate">{item.label}</span>
                  </Link>
                );
              })}
            </div>
            )}
          </div>
        ))}
        </>
        )}
      </nav>

      <div className="px-3 py-3 border-t border-white/10 bg-black/20">
        <div className="text-[11px] text-white/45 truncate mb-2 font-medium">
          {user?.email as string}
        </div>
        <button
          type="button"
          onClick={logout}
          className="flex items-center gap-2 text-sm font-semibold text-white/65 hover:text-white transition"
        >
          <LogOut size={14} />
          Cerrar sesión
        </button>
      </div>
    </aside>
  );
}
