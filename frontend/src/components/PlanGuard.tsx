"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { usePlanFlags } from "@/hooks/usePlanFlags";
import { requiredPlanFlagFor } from "@/lib/routePlanFlags";

/**
 * Bloquea rutas que el plan SaaS no incluye (p. ej. series fiscales en Básico).
 * Los platform admin no se restringen.
 */
export function PlanGuard({ children }: { children: React.ReactNode }) {
  const { user, loading: authLoading } = useAuth();
  const { flags, name: planName, loading: planLoading } = usePlanFlags();
  const pathname = usePathname() || "/";
  const router = useRouter();

  const isPlatform = Boolean(user?.is_platform_admin || user?.is_superuser);
  const required = isPlatform ? null : requiredPlanFlagFor(pathname);
  const allowed = !required || Boolean(flags[required.flag]);

  useEffect(() => {
    if (authLoading || planLoading || !user || isPlatform) return;
    if (required && !flags[required.flag]) {
      router.replace("/dashboard?plan=1");
    }
  }, [authLoading, planLoading, user, isPlatform, required, flags, router, pathname]);

  if (authLoading || planLoading) return <>{children}</>;
  if (required && !allowed && !isPlatform) {
    return (
      <div className="flex-1 flex items-center justify-center p-10">
        <div className="sige-card p-8 text-center max-w-md">
          <div className="text-4xl mb-3">📦</div>
          <h2 className="font-bold text-lg mb-1">No incluido en su plan</h2>
          <p className="text-sm text-gray-500 font-medium mb-2">
            Plan actual: <strong>{planName || "Básico / sin plan"}</strong>
          </p>
          <p className="text-sm text-gray-500">
            {required.upgradeHint ||
              "Esta función requiere un plan superior. Contacte al administrador de la plataforma."}
          </p>
          <button
            type="button"
            onClick={() => router.push("/dashboard")}
            className="sige-btn-primary mt-4"
          >
            Ir al dashboard
          </button>
          <button
            type="button"
            onClick={() => router.push("/settings/company")}
            className="sige-btn-ghost mt-2 w-full"
          >
            Ver datos de empresa / plan
          </button>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
