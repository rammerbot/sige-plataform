"use client";

import Link from "next/link";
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
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import clsx from "clsx";

type NavItem = { href: string; label: string; icon: LucideIcon; permission?: string | string[] };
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
      { href: "/catalog/products", label: "Catálogo", icon: Package },
    ],
  },
  {
    id: "supply",
    label: "Compras e inventario",
    items: [
      { href: "/purchasing", label: "Órdenes de compra", icon: Truck },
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
      { href: "/cash", label: "Caja", icon: Wallet },
      { href: "/receivables", label: "Cuentas por cobrar", icon: Wallet },
      { href: "/purchasing/payables", label: "Cuentas por pagar", icon: Wallet },
      { href: "/expenses", label: "Gastos", icon: Receipt },
      { href: "/treasury", label: "Tesorería", icon: Landmark },
      { href: "/commissions", label: "Comisiones", icon: Percent },
    ],
  },
  {
    id: "fiscal",
    label: "Fiscal y control",
    items: [
      { href: "/fiscal", label: "Documentos fiscales", icon: FileText },
      { href: "/fiscal/series", label: "Series", icon: FileText },
      { href: "/fiscal/taxes", label: "Impuestos", icon: FileText },
    ],
  },
  {
    id: "analytics",
    label: "Análisis",
    items: [
      { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { href: "/reports", label: "Reportes", icon: BarChart3 },
    ],
  },
  {
    id: "specialized",
    label: "Especializados",
    items: [
      { href: "/production", label: "Producción", icon: Factory },
      { href: "/marketing", label: "Marketing", icon: Megaphone },
      { href: "/imports", label: "Importaciones", icon: Upload },
      { href: "/integrations", label: "Integraciones", icon: Plug, permission: "integrations.manage" },
      { href: "/notifications", label: "Notificaciones", icon: Bell },
      { href: "/audit", label: "Auditoría", icon: ScrollText, permission: "audit.view" },
    ],
  },
  {
    id: "admin",
    label: "Administración",
    items: [
      { href: "/settings/company", label: "Empresa", icon: Settings },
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

      <nav className="flex-1 px-2.5 py-3 overflow-y-auto space-y-4">
        {navGroups.map((group) => (
          <div key={group.id}>
            <div className="px-3 mb-1.5 text-[10px] font-bold uppercase tracking-wider text-white/35">
              {group.label}
            </div>
            <div className="space-y-0.5">
              {group.items
                .filter((item) => !item.permission || hasPermission(item.permission))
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
                        ? "bg-[#EF7522] text-white shadow-sm shadow-orange-900/20"
                        : "text-white/65 hover:bg-white/10 hover:text-white"
                    )}
                  >
                    <Icon size={15} className="shrink-0 opacity-90" />
                    <span className="truncate">{item.label}</span>
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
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
