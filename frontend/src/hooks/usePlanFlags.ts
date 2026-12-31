"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { fetchMe } from "@/lib/api";

export type PlanFlags = {
  fiscal_invoicing: boolean;
  non_fiscal_ticket: boolean;
  credit_debit_notes: boolean;
  digital_emission: boolean;
  pos: boolean;
  api: boolean;
  multi_company: boolean;
  production: boolean;
  advanced_reports: boolean;
};

export type PlanLimits = {
  max_companies?: number;
  max_branches?: number;
  max_warehouses?: number;
  max_users?: number;
  max_cash_registers?: number;
  max_fiscal_docs_month?: number;
};

export type PlanState = {
  code: string | null;
  name: string | null;
  flags: PlanFlags;
  limits: PlanLimits;
  loading: boolean;
  refresh: () => void;
  /** true si el flag del plan está activo */
  hasFlag: (flag: keyof PlanFlags) => boolean;
};

const DEFAULT_FLAGS: PlanFlags = {
  fiscal_invoicing: false,
  non_fiscal_ticket: true,
  credit_debit_notes: false,
  digital_emission: false,
  pos: true,
  api: false,
  multi_company: false,
  production: false,
  advanced_reports: false,
};

/**
 * Flags y límites del plan SaaS desde GET /auth/me/ (headers de empresa/tenant).
 */
export function usePlanFlags(): PlanState {
  const { companyId, tenantId } = useAuth();
  const [code, setCode] = useState<string | null>(null);
  const [name, setName] = useState<string | null>(null);
  const [flags, setFlags] = useState<PlanFlags>(DEFAULT_FLAGS);
  const [limits, setLimits] = useState<PlanLimits>({});
  const [loading, setLoading] = useState(false);
  const [tick, setTick] = useState(0);

  const refresh = useCallback(() => setTick((t) => t + 1), []);

  useEffect(() => {
    if (!companyId) return;
    let cancelled = false;
    setLoading(true);
    fetchMe()
      .then((me: Record<string, unknown>) => {
        if (cancelled) return;
        const plan = (me.plan || {}) as Record<string, unknown>;
        const f = (plan.flags || {}) as Record<string, boolean>;
        setCode((plan.code as string) || null);
        setName((plan.name as string) || null);
        setFlags({
          fiscal_invoicing: Boolean(f.fiscal_invoicing),
          non_fiscal_ticket: f.non_fiscal_ticket !== false,
          digital_emission: Boolean(f.digital_emission),
          credit_debit_notes: Boolean(f.credit_debit_notes),
          pos: f.pos !== false,
          api: Boolean(f.api),
          multi_company: Boolean(f.multi_company),
          production: Boolean(f.production),
          advanced_reports: Boolean(f.advanced_reports),
        });
        setLimits((plan.limits as PlanLimits) || {});
      })
      .catch(() => {
        if (!cancelled) setFlags(DEFAULT_FLAGS);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [companyId, tenantId, tick]);

  const hasFlag = useCallback(
    (flag: keyof PlanFlags) => Boolean(flags[flag]),
    [flags]
  );

  return { code, name, flags, limits, loading, refresh, hasFlag };
}
