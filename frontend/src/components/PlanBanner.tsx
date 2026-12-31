"use client";

import { usePlanFlags } from "@/hooks/usePlanFlags";

/** Aviso compacto cuando el plan no incluye fiscal (páginas que aún se pueden ver). */
export function PlanBanner() {
  const { flags, name, loading } = usePlanFlags();
  if (loading || flags.fiscal_invoicing) return null;
  return (
    <div className="mx-4 mt-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-950">
      <strong>Plan {name || "Básico"}:</strong> facturación fiscal y emisión digital no
      incluidas. Puede emitir comprobantes (ticket). Actualice a{" "}
      <strong>Profesional</strong> para FACT y digital.
    </div>
  );
}
