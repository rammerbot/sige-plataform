"use client";

import { useEffect, useMemo, useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { fetchCompanies, fetchBranches, fetchMe } from "@/lib/api";

type Company = {
  id: string;
  code?: string;
  legal_name?: string;
  trade_name?: string;
  tax_id?: string;
  name?: string;
};

type Branch = { id: string; code?: string; name?: string };

type PlanInfo = {
  code?: string | null;
  name?: string | null;
  flags?: Record<string, boolean>;
  limits?: {
    max_companies?: number;
    max_branches?: number;
    max_warehouses?: number;
    max_users?: number;
  };
};

function companyLabel(c: Company): string {
  const trade = (c.trade_name || "").trim();
  const legal = (c.legal_name || c.name || "").trim();
  return trade || legal || c.code || c.id;
}

function planBadgeClass(code?: string | null): string {
  const c = (code || "").toLowerCase();
  if (c === "enterprise" || c === "empresarial") {
    return "bg-violet-50 text-violet-700 border-violet-200";
  }
  if (c === "professional" || c === "profesional") {
    return "bg-sky-50 text-sky-700 border-sky-200";
  }
  return "bg-slate-100 text-slate-700 border-slate-200";
}

export function TopBar({ title, subtitle, adminMode = false }: { title: string; subtitle?: string; adminMode?: boolean }) {
  const {
    companyId,
    setCompanyId,
    tenantId,
    setTenantId,
    branchId,
    setBranchId,
    memberships,
    user,
  } = useAuth();

  const [companies, setCompanies] = useState<Company[]>([]);
  const [branches, setBranches] = useState<Branch[]>([]);
  const [plan, setPlan] = useState<PlanInfo | null>(null);
  const [displayName, setDisplayName] = useState<string>("");
  const [taxId, setTaxId] = useState<string>("");

  // Empresas
  useEffect(() => {
    if (adminMode) return;
    fetchCompanies()
      .then((list) => {
        const arr = (Array.isArray(list) ? list : []) as Company[];
        setCompanies(arr);
        if (!companyId && arr[0]?.id) setCompanyId(String(arr[0].id));
      })
      .catch(() => setCompanies([]));
  }, [adminMode, companyId, setCompanyId]);

  // Sucursales
  useEffect(() => {
    if (adminMode) return;
    if (!companyId) {
      setBranches([]);
      return;
    }
    fetchBranches(companyId)
      .then((list) => {
        const arr = (Array.isArray(list) ? list : []) as Branch[];
        setBranches(arr);
        const stillValid = Boolean(branchId && arr.some((b) => String(b.id) === String(branchId)));
        if (!stillValid) {
          setBranchId(arr[0]?.id ? String(arr[0].id) : null);
        }
      })
      .catch(() => {
        setBranches([]);
        setBranchId(null);
      });
  }, [adminMode, companyId, branchId, setBranchId]);

  // Tenant desde membership
  useEffect(() => {
    if (!companyId || !memberships?.length) return;
    const m = memberships.find((x) => String(x.company) === String(companyId));
    if (m?.tenant && String(m.tenant) !== tenantId) setTenantId(String(m.tenant));
  }, [companyId, memberships, tenantId, setTenantId]);

  // Contexto de sesión: plan + nombre comercial / RIF (auth/me con headers de empresa)
  useEffect(() => {
    if (adminMode || !companyId) {
      setPlan(null);
      return;
    }
    let cancelled = false;
    fetchMe()
      .then((me: Record<string, unknown>) => {
        if (cancelled) return;
        const p = (me.plan || null) as PlanInfo | null;
        setPlan(p);
        const cd = me.company_display as
          | {
              display_name?: string;
              trade_name?: string;
              legal_name?: string;
              tax_id?: string;
            }
          | null
          | undefined;
        if (cd) {
          setDisplayName(cd.display_name || cd.trade_name || cd.legal_name || "");
          setTaxId(cd.tax_id || "");
        } else {
          const c = companies.find((x) => String(x.id) === String(companyId));
          if (c) {
            setDisplayName(companyLabel(c));
            setTaxId(c.tax_id || "");
          }
        }
      })
      .catch(() => {
        const c = companies.find((x) => String(x.id) === String(companyId));
        if (c) {
          setDisplayName(companyLabel(c));
          setTaxId(c.tax_id || "");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [adminMode, companyId, tenantId, branchId, companies]);

  const maxCompanies = plan?.limits?.max_companies ?? 1;
  const maxBranches = plan?.limits?.max_branches ?? 1;
  const showCompanySelect = companies.length > 1 || maxCompanies > 1;
  const showBranchSelect = branches.length > 1 || maxBranches > 1;

  const currentBranchName = useMemo(() => {
    const b = branches.find((x) => String(x.id) === String(branchId));
    return b ? b.name || b.code || "" : "";
  }, [branches, branchId]);

  const userLabel =
    (user as { full_name?: string; first_name?: string; email?: string } | null)?.full_name ||
    (user as { first_name?: string } | null)?.first_name ||
    (user as { email?: string } | null)?.email ||
    "";

  return (
    <header className="min-h-16 border-b border-gray-200/80 bg-white/95 backdrop-blur-md shadow-md shadow-gray-200/40 flex flex-wrap items-center justify-between px-4 sm:px-6 py-2 gap-3 sticky top-0 z-20">
      <div className="flex flex-col min-w-0">
        <h1 className="text-lg font-bold tracking-tight text-[#20272B] truncate">{title}</h1>
        {subtitle ? (
          <p className="text-xs font-medium text-slate-500 truncate max-w-[320px] sm:max-w-lg">{subtitle}</p>
        ) : null}
        {!adminMode && displayName && (
          <p className="text-[11px] text-slate-500 truncate max-w-[280px] sm:max-w-md">
            <span className="font-semibold text-slate-700">{displayName}</span>
            {taxId ? <span className="ml-1.5">· RIF {taxId}</span> : null}
            {currentBranchName ? (
              <span className="ml-1.5 text-slate-400">· {currentBranchName}</span>
            ) : null}
          </p>
        )}
      </div>

      {adminMode ? (
        <span className="text-xs font-bold text-[#EF7522] bg-orange-50 px-3 py-1.5 rounded-full border border-orange-200">
          Panel administrativo
        </span>
      ) : (
        <div className="flex flex-wrap items-center gap-2 justify-end">
          {plan?.name || plan?.code ? (
            <span
              className={`text-[11px] font-bold px-2.5 py-1 rounded-full border ${planBadgeClass(
                plan?.code
              )}`}
              title={
                plan?.flags
                  ? `Fiscal: ${plan.flags.fiscal_invoicing ? "sí" : "no"} · Digital: ${
                      plan.flags.digital_emission ? "sí" : "no"
                    }`
                  : undefined
              }
            >
              {plan.name || plan.code}
            </span>
          ) : null}

          {showCompanySelect ? (
            <select
              className="text-sm font-semibold border border-gray-200 rounded-xl px-3 py-2 bg-white shadow-md shadow-gray-200/50 text-[#20272B] hover:border-orange-200 focus:outline-none focus:ring-2 focus:ring-[#EF7522]/25 max-w-[180px]"
              value={companyId || ""}
              onChange={(e) => {
                setCompanyId(e.target.value || null);
                setBranchId(null);
              }}
              title="Empresa activa"
            >
              <option value="">Empresa</option>
              {companies.map((c) => (
                <option key={c.id} value={c.id}>
                  {companyLabel(c)}
                </option>
              ))}
            </select>
          ) : (
            companies[0] && (
              <span className="hidden sm:inline text-xs font-semibold text-slate-600 px-2 py-1 rounded-lg bg-slate-50 border border-slate-100 max-w-[160px] truncate">
                {companyLabel(companies.find((c) => String(c.id) === String(companyId)) || companies[0])}
              </span>
            )
          )}

          {showBranchSelect ? (
            <select
              className="text-sm font-semibold border border-gray-200 rounded-xl px-3 py-2 bg-white shadow-md shadow-gray-200/50 text-[#20272B] hover:border-orange-200 focus:outline-none focus:ring-2 focus:ring-[#EF7522]/25 max-w-[160px]"
              value={branchId || ""}
              onChange={(e) => setBranchId(e.target.value || null)}
              title="Sucursal activa"
            >
              <option value="">Sucursal</option>
              {branches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name || b.code || b.id}
                </option>
              ))}
            </select>
          ) : (
            currentBranchName && (
              <span className="hidden md:inline text-xs font-semibold text-slate-600 px-2 py-1 rounded-lg bg-slate-50 border border-slate-100 max-w-[140px] truncate">
                {currentBranchName}
              </span>
            )
          )}

          {userLabel ? (
            <span className="text-[11px] text-slate-500 font-medium max-w-[120px] truncate hidden lg:inline" title={userLabel}>
              {userLabel}
            </span>
          ) : null}
        </div>
      )}
    </header>
  );
}
