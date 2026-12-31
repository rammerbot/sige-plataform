"use client";

import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { fetchMe, login as apiLogin } from "@/lib/api";

type Membership = {
  id: string;
  tenant?: string;
  tenant_name?: string;
  company?: string | null;
  company_name?: string | null;
  role?: string | null;
  role_name?: string | null;
  role_code?: string | null;
  permission_codes?: string[];
  is_owner?: boolean;
  is_active?: boolean;
};

type User = {
  id?: string;
  email?: string;
  first_name?: string;
  last_name?: string;
  full_name?: string;
  is_platform_admin?: boolean;
  [key: string]: unknown;
};

type AuthState = {
  user: User | null;
  memberships: Membership[];
  permissionCodes: string[];
  loading: boolean;
  companyId: string | null;
  tenantId: string | null;
  branchId: string | null;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  setCompanyId: (id: string | null) => void;
  setTenantId: (id: string | null) => void;
  setBranchId: (id: string | null) => void;
  refreshUser: () => Promise<void>;
  hasPermission: (code: string | string[]) => boolean;
};

const AuthContext = createContext<AuthState | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [memberships, setMemberships] = useState<Membership[]>([]);
  const [permissionCodes, setPermissionCodes] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [companyId, setCompanyIdState] = useState<string | null>(null);
  const [tenantId, setTenantIdState] = useState<string | null>(null);
  const [branchId, setBranchIdState] = useState<string | null>(null);

  const setCompanyId = useCallback((id: string | null) => {
    setCompanyIdState(id);
    if (typeof window !== "undefined") {
      if (id) localStorage.setItem("sige_company_id", id);
      else localStorage.removeItem("sige_company_id");
    }
  }, []);

  const setTenantId = useCallback((id: string | null) => {
    setTenantIdState(id);
    if (typeof window !== "undefined") {
      if (id) localStorage.setItem("sige_tenant_id", id);
      else localStorage.removeItem("sige_tenant_id");
    }
  }, []);

  const setBranchId = useCallback((id: string | null) => {
    setBranchIdState(id);
    if (typeof window !== "undefined") {
      if (id) localStorage.setItem("sige_branch_id", id);
      else localStorage.removeItem("sige_branch_id");
    }
  }, []);

  const applyMembershipDefaults = useCallback(
    (ms: Membership[]) => {
      const active = ms.filter((m) => m.is_active !== false);
      const first = active[0];
      if (!localStorage.getItem("sige_tenant_id") && first?.tenant) {
        setTenantId(String(first.tenant));
      }
      if (!localStorage.getItem("sige_company_id") && first?.company) {
        setCompanyId(String(first.company));
      }
    },
    [setCompanyId, setTenantId]
  );

  const resolveCodes = useCallback(
    (me: Record<string, unknown>, ms: Membership[], company: string | null) => {
      if (Array.isArray(me.permission_codes) && me.permission_codes.length) {
        return me.permission_codes as string[];
      }
      if (company) {
        const m = ms.find((x) => String(x.company) === String(company));
        if (m?.permission_codes?.length) return m.permission_codes;
      }
      const all = new Set<string>();
      ms.forEach((m) => (m.permission_codes || []).forEach((c) => all.add(c)));
      return Array.from(all);
    },
    []
  );

  const refreshUser = useCallback(async () => {
    const me = (await fetchMe()) as Record<string, unknown>;
    const u = (me.user || me) as User;
    const ms: Membership[] = (me.memberships as Membership[]) || [];
    setUser(u);
    setMemberships(ms);
    applyMembershipDefaults(ms);
    const cid =
      (typeof window !== "undefined" && localStorage.getItem("sige_company_id")) ||
      (me.context as { company_id?: string } | undefined)?.company_id ||
      null;
    setPermissionCodes(resolveCodes(me, ms, cid));
  }, [applyMembershipDefaults, resolveCodes]);

  // Recalcular permisos al cambiar empresa
  useEffect(() => {
    if (!memberships.length) return;
    const m = memberships.find((x) => String(x.company) === String(companyId));
    if (m?.permission_codes) {
      setPermissionCodes(m.permission_codes);
    }
  }, [companyId, memberships]);

  useEffect(() => {
    const token = typeof window !== "undefined" ? localStorage.getItem("sige_access") : null;
    setCompanyIdState(localStorage.getItem("sige_company_id"));
    setTenantIdState(localStorage.getItem("sige_tenant_id"));
    setBranchIdState(localStorage.getItem("sige_branch_id"));
    if (token) {
      refreshUser()
        .catch(() => {
          setUser(null);
          setMemberships([]);
          setPermissionCodes([]);
        })
        .finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, [refreshUser]);

  const login = async (email: string, password: string) => {
    const data = await apiLogin(email, password);
    if (!data?.access) {
      throw new Error("El servidor no devolvió token de acceso.");
    }
    localStorage.setItem("sige_access", data.access as string);
    localStorage.setItem("sige_refresh", data.refresh as string);
    if (Array.isArray((data as { memberships?: Membership[] }).memberships)) {
      const ms = (data as { memberships: Membership[] }).memberships;
      setMemberships(ms);
      applyMembershipDefaults(ms);
    }
    if ((data as { user?: User }).user) {
      setUser((data as { user: User }).user);
    }
    await refreshUser();
  };

  const logout = () => {
    localStorage.removeItem("sige_access");
    localStorage.removeItem("sige_refresh");
    localStorage.removeItem("sige_company_id");
    localStorage.removeItem("sige_tenant_id");
    localStorage.removeItem("sige_branch_id");
    setUser(null);
    setMemberships([]);
    setPermissionCodes([]);
    setCompanyIdState(null);
    setTenantIdState(null);
    setBranchIdState(null);
    window.location.href = "/login";
  };

  const hasPermission = useCallback(
    (code: string | string[]) => {
      if (user?.is_platform_admin) return true;
      if (permissionCodes.includes("*")) return true;
      // Dueño de la empresa seleccionada
      const m = memberships.find(
        (x) => String(x.company) === String(companyId) || String((x as { company_id?: string }).company_id) === String(companyId)
      );
      if (m && (m as { is_owner?: boolean }).is_owner) return true;
      if (!permissionCodes.length) {
        // Sin códigos cargados: no conceder manage sensibles
        const need = Array.isArray(code) ? code : [code];
        const sensitive = need.some((c) => c.endsWith(".manage") || c.includes("permissions"));
        return !sensitive;
      }
      const need = Array.isArray(code) ? code : [code];
      return need.some((c) => permissionCodes.includes(c) || permissionCodes.includes("*"));
    },
    [permissionCodes, user, memberships, companyId]
  );

  const value = useMemo(
    () => ({
      user,
      memberships,
      permissionCodes,
      loading,
      companyId,
      tenantId,
      branchId,
      login,
      logout,
      setCompanyId,
      setTenantId,
      setBranchId,
      refreshUser,
      hasPermission,
    }),
    [
      user,
      memberships,
      permissionCodes,
      loading,
      companyId,
      tenantId,
      branchId,
      setCompanyId,
      setTenantId,
      setBranchId,
      refreshUser,
      hasPermission,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth debe usarse dentro de AuthProvider");
  return ctx;
}
