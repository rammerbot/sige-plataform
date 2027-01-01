/**
 * Rutas que requieren un flag de plan SaaS (además de permisos de rol).
 * Platform admin no se bloquea en el guard (ver PlanGuard).
 */
import type { PlanFlags } from "@/hooks/usePlanFlags";

export type PlanFlagKey = keyof PlanFlags;

type Rule = { prefix: string; flag: PlanFlagKey; upgradeHint?: string };

/** Más específico primero al resolver */
export const ROUTE_PLAN_FLAGS: Rule[] = [
  {
    prefix: "/fiscal/series",
    flag: "fiscal_invoicing",
    upgradeHint: "Las series fiscales FACT están incluidas desde el plan Profesional.",
  },
  {
    prefix: "/pos",
    flag: "pos",
    upgradeHint: "El POS nativo requiere feature_pos en el plan.",
  },
  {
    prefix: "/production",
    flag: "production",
    upgradeHint: "Producción está disponible en planes superiores.",
  },
  {
    prefix: "/integrations",
    flag: "api",
    upgradeHint: "Integraciones / API requieren plan Empresarial (o feature_api).",
  },
  {
    prefix: "/reports",
    flag: "advanced_reports",
    upgradeHint: "Reportes avanzados requieren el plan adecuado.",
  },
];

export function requiredPlanFlagFor(
  pathname: string
): { flag: PlanFlagKey; upgradeHint?: string } | null {
  const sorted = [...ROUTE_PLAN_FLAGS].sort((a, b) => b.prefix.length - a.prefix.length);
  for (const rule of sorted) {
    if (pathname === rule.prefix || pathname.startsWith(rule.prefix + "/")) {
      return { flag: rule.flag, upgradeHint: rule.upgradeHint };
    }
  }
  return null;
}

/** Ítems de menú: flag opcional para ocultar en sidebar */
export function navItemVisible(
  href: string,
  flags: PlanFlags,
  planFlag?: PlanFlagKey
): boolean {
  if (planFlag) return Boolean(flags[planFlag]);
  const req = requiredPlanFlagFor(href);
  if (!req) return true;
  return Boolean(flags[req.flag]);
}
