"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { fetchCompanies, fetchBranches } from "@/lib/api";

type Company = { id: string; code?: string; legal_name?: string; name?: string };
type Branch = { id: string; code?: string; name?: string };

export function TopBar({ title, adminMode = false }: { title: string; adminMode?: boolean }) {
  const {
    companyId,
    setCompanyId,
    tenantId,
    setTenantId,
    branchId,
    setBranchId,
    memberships,
  } = useAuth();
  const [companies, setCompanies] = useState<Company[]>([]);
  const [branches, setBranches] = useState<Branch[]>([]);

  useEffect(() => {
    fetchCompanies()
      .then((list) => {
        const arr = Array.isArray(list) ? list : [];
        setCompanies(arr);
        if (!companyId && arr[0]?.id) setCompanyId(arr[0].id);
      })
      .catch(() => setCompanies([]));
  }, [companyId, setCompanyId]);

  useEffect(() => {
    if (!companyId) {
      setBranches([]);
      return;
    }
    fetchBranches(companyId)
      .then((list) => {
        const arr = Array.isArray(list) ? list : [];
        setBranches(arr);
        if (!branchId && arr[0]?.id) setBranchId(arr[0].id);
      })
      .catch(() => setBranches([]));
  }, [companyId, branchId, setBranchId]);

  useEffect(() => {
    if (!companyId || !memberships?.length) return;
    const m = memberships.find((x) => String(x.company) === String(companyId));
    if (m?.tenant && String(m.tenant) !== tenantId) setTenantId(String(m.tenant));
  }, [companyId, memberships, tenantId, setTenantId]);

  return (
    <header className="h-16 border-b border-gray-200/80 bg-white/90 backdrop-blur shadow-sm flex items-center justify-between px-6 gap-4 sticky top-0 z-20">
      <h1 className="text-lg font-bold tracking-tight text-[#20272B]">{title}</h1>
      {adminMode ? (
        <span className="text-xs font-bold text-[#EF7522] bg-orange-50 px-3 py-1.5 rounded-full border border-orange-200">
          Panel administrativo
        </span>
      ) : (
        <div className="flex items-center gap-2">
          <select
            className="text-sm font-medium border border-gray-200 rounded-xl px-3 py-2 bg-white shadow-sm text-[#20272B]"
            value={companyId || ""}
            onChange={(e) => {
              setCompanyId(e.target.value || null);
              setBranchId(null);
            }}
          >
            <option value="">Empresa</option>
            {companies.map((c) => (
              <option key={c.id} value={c.id}>
                {c.code || c.legal_name || c.name || c.id}
              </option>
            ))}
          </select>
          <select
            className="text-sm font-medium border border-gray-200 rounded-xl px-3 py-2 bg-white shadow-sm text-[#20272B]"
            value={branchId || ""}
            onChange={(e) => setBranchId(e.target.value || null)}
          >
            <option value="">Sucursal</option>
            {branches.map((b) => (
              <option key={b.id} value={b.id}>
                {b.code || b.name || b.id}
              </option>
            ))}
          </select>
        </div>
      )}
    </header>
  );
}
