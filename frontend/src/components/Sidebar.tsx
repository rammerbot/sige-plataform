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
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import clsx from "clsx";

const nav = [
  { href: "/sales/new", label: "Punto de venta", icon: ShoppingCart },
  { href: "/sales", label: "Historial ventas", icon: ShoppingCart },
  { href: "/sales/returns", label: "Devoluciones", icon: ShoppingCart },
  { href: "/catalog/products", label: "Catálogo", icon: Package },
  { href: "/customers", label: "Clientes", icon: Users },
  { href: "/inventory", label: "Inventario", icon: Warehouse },
  { href: "/purchasing", label: "Compras", icon: Truck },
  { href: "/suppliers", label: "Proveedores", icon: Truck },
  { href: "/purchasing/payables", label: "Cuentas por pagar", icon: Wallet },
  { href: "/cash", label: "Caja", icon: Wallet },
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/reports", label: "Reportes", icon: BarChart3 },
];

export function Sidebar() {
  const pathname = usePathname();
  const { logout, user } = useAuth();

  return (
    <aside className="w-56 shrink-0 bg-[#20272B] text-white flex flex-col min-h-screen">
      <div className="px-4 py-5 border-b border-white/10">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-[#EF7522] flex items-center justify-center font-bold text-sm">
            SG
          </div>
          <div>
            <div className="font-semibold tracking-tight text-sm">SIGE</div>
            <div className="text-[10px] text-white/50">RammerBot</div>
          </div>
        </div>
      </div>
      <nav className="flex-1 px-2 py-3 space-y-0.5 overflow-y-auto">
        {nav.map((item) => {
          const active =
            pathname === item.href ||
            (item.href !== "/sales/new" && pathname.startsWith(item.href + "/")) ||
            (item.href === "/sales/new" && pathname === "/sales/new");
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={clsx(
                "flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition",
                active
                  ? "bg-[#EF7522] text-white"
                  : "text-white/70 hover:bg-white/10 hover:text-white"
              )}
            >
              <Icon size={16} />
              {item.label}
            </Link>
          );
        })}
      </nav>
      <div className="px-3 py-3 border-t border-white/10">
        <div className="text-[11px] text-white/50 truncate mb-2">{user?.email as string}</div>
        <button
          onClick={logout}
          className="flex items-center gap-2 text-sm text-white/70 hover:text-white transition"
        >
          <LogOut size={14} />
          Cerrar sesión
        </button>
      </div>
    </aside>
  );
}
