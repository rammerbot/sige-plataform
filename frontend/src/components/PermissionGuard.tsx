"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { requiredPermissionFor } from "@/lib/routePermissions";

export function PermissionGuard({ children }: { children: React.ReactNode }) {
  const { hasPermission, loading, user } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  const required = requiredPermissionFor(pathname || "/");
  const allowed = !required || hasPermission(required);

  useEffect(() => {
    if (loading || !user) return;
    if (required && !hasPermission(required)) {
      router.replace("/dashboard?forbidden=1");
    }
  }, [loading, user, required, hasPermission, router, pathname]);

  if (loading) return <>{children}</>;
  if (required && !allowed) {
    return (
      <div className="flex-1 flex items-center justify-center p-10">
        <div className="sige-card p-8 text-center max-w-md">
          <div className="text-4xl mb-3">🔒</div>
          <h2 className="font-bold text-lg mb-1">Acceso restringido</h2>
          <p className="text-sm text-gray-500 font-medium">
            No tienes permiso para acceder a esta sección.
          </p>
          <button
            type="button"
            onClick={() => router.push("/dashboard")}
            className="sige-btn-primary mt-4"
          >
            Ir al dashboard
          </button>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
