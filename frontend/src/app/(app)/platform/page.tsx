"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { EntityCardList, StatusBadge, CardAction } from "@/components/EntityCardList";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";
import { SearchableSelect } from "@/components/ui/SearchableSelect";
import { PlatformDashboardTab } from "@/components/platform/PlatformDashboardTab";


type Tab = "dashboard" | "companies" | "plans" | "subscriptions" | "imprenta" | "users" | "create";

/** Catálogo de límites y módulos del plan (amigable para no técnicos). */
type FeatureDef = {
  key: string;
  label: string;
  help: string;
  kind: "number" | "boolean";
  group: "limits" | "modules" | "fiscal";
  defaultValue: string;
};

const PLAN_FEATURE_CATALOG: FeatureDef[] = [
  { key: "max_companies", label: "Empresas permitidas", help: "Cuántas empresas puede crear el cliente. Use 0 o un número alto para ilimitado.", kind: "number", group: "limits", defaultValue: "1" },
  { key: "max_branches", label: "Sucursales por empresa", help: "Máximo de sucursales activas por empresa.", kind: "number", group: "limits", defaultValue: "1" },
  { key: "max_warehouses", label: "Almacenes", help: "Máximo de almacenes por empresa.", kind: "number", group: "limits", defaultValue: "1" },
  { key: "max_users", label: "Usuarios", help: "Máximo de usuarios activos del tenant.", kind: "number", group: "limits", defaultValue: "3" },
  { key: "max_cash_registers", label: "Cajas registradoras", help: "Máximo de cajas de punto de venta.", kind: "number", group: "limits", defaultValue: "2" },
  { key: "max_fiscal_docs_month", label: "Documentos fiscales / mes", help: "Tope de facturas fiscales al mes. 0 = sin límite.", kind: "number", group: "limits", defaultValue: "0" },
  { key: "feature_pos", label: "Punto de venta (POS)", help: "Permite usar el módulo de caja y venta rápida.", kind: "boolean", group: "modules", defaultValue: "true" },
  { key: "feature_production", label: "Producción / fabricación", help: "Listas de materiales y órdenes de producción.", kind: "boolean", group: "modules", defaultValue: "false" },
  { key: "feature_reports", label: "Reportes avanzados", help: "Reportes analíticos y exportaciones extendidas.", kind: "boolean", group: "modules", defaultValue: "false" },
  { key: "feature_api", label: "Acceso API", help: "Integraciones externas vía API REST.", kind: "boolean", group: "modules", defaultValue: "false" },
  { key: "feature_marketing", label: "Marketing y cupones", help: "Campañas, cupones y promociones.", kind: "boolean", group: "modules", defaultValue: "false" },
  { key: "feature_integrations", label: "Integraciones", help: "Conectores webhook, SMTP y entregas.", kind: "boolean", group: "modules", defaultValue: "false" },
  { key: "feature_commissions", label: "Comisiones", help: "Reglas y liquidación de comisiones a vendedores.", kind: "boolean", group: "modules", defaultValue: "false" },
  { key: "feature_multi_company", label: "Multi-empresa", help: "Permitir más de una empresa en el mismo tenant.", kind: "boolean", group: "modules", defaultValue: "false" },
  { key: "feature_fiscal_invoicing", label: "Facturación fiscal", help: "Emisión de facturas con control fiscal venezolano.", kind: "boolean", group: "fiscal", defaultValue: "false" },
  { key: "feature_non_fiscal_ticket", label: "Ticket no fiscal", help: "Permite emitir tickets de venta sin valor fiscal.", kind: "boolean", group: "fiscal", defaultValue: "true" },
  { key: "feature_credit_debit_notes", label: "Notas de crédito / débito", help: "NC y ND sobre documentos fiscales.", kind: "boolean", group: "fiscal", defaultValue: "false" },
  { key: "feature_digital_emission", label: "Emisión digital / imprenta", help: "Control de numeración y datos de imprenta digital.", kind: "boolean", group: "fiscal", defaultValue: "false" },
];

const FEATURE_GROUPS: { id: FeatureDef["group"]; title: string; subtitle: string }[] = [
  { id: "limits", title: "Límites de uso", subtitle: "Cuántos recursos puede crear el cliente con este plan." },
  { id: "modules", title: "Módulos incluidos", subtitle: "Active o desactive funcionalidades del sistema." },
  { id: "fiscal", title: "Fiscal y documentos", subtitle: "Opciones de facturación y cumplimiento." },
];

type PlanFormState = {
  id?: string;
  code: string;
  name: string;
  description: string;
  price_monthly: string;
  price_yearly: string;
  currency: string;
  is_public: boolean;
  is_active: boolean;
  sort_order: string;
  features: Record<string, string>;
};

const emptyPlanForm = (): PlanFormState => {
  const features: Record<string, string> = {};
  PLAN_FEATURE_CATALOG.forEach((f) => {
    features[f.key] = f.defaultValue;
  });
  return {
    code: "",
    name: "",
    description: "",
    price_monthly: "0",
    price_yearly: "0",
    currency: "USD",
    is_public: true,
    is_active: true,
    sort_order: "0",
    features,
  };
};

export default function PlatformPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState<Tab>("dashboard");
  const [plans, setPlans] = useState<Record<string, unknown>[]>([]);
  const [companies, setCompanies] = useState<Record<string, unknown>[]>([]);
  const [tenants, setTenants] = useState<Record<string, unknown>[]>([]);
  const [subscriptions, setSubscriptions] = useState<Record<string, unknown>[]>([]);
  const [users, setUsers] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [platformStats, setPlatformStats] = useState<Record<string, unknown> | null>(null);
  const [statsDays, setStatsDays] = useState(30);

  const [error, setError] = useState<string | null>(null);

  const [editingCompany, setEditingCompany] = useState<Record<string, unknown> | null>(null);
  const [showCreateCompany, setShowCreateCompany] = useState(false);
  const [imprentaCompanyId, setImprentaCompanyId] = useState("");
  const [imprentaLoading, setImprentaLoading] = useState(false);
  const [imprentaForm, setImprentaForm] = useState({
    fiscal_enabled: false,
    default_tax_rate: "16",
    imprenta_name: "",
    imprenta_tax_id: "",
    imprenta_authorization: "",
    control_assignment_date: "",
  });
  const [imprentaSeries, setImprentaSeries] = useState<
    {
      id: string;
      code: string;
      name: string;
      document_type: string;
      prefix: string;
      next_number: number;
      padding: number;
      is_fiscal: boolean;
      control_identifier: string;
      control_number_from: number | null;
      control_number_to: number | null;
      control_number_next: number | null;
    }[]
  >([]);
  const [imprentaCompanyLabel, setImprentaCompanyLabel] = useState("");

  const [editTenantPlan, setEditTenantPlan] = useState<string>("");
  const [companyForm, setCompanyForm] = useState({
    legal_name: "",
    trade_name: "",
    tax_id: "",
    phone: "",
    email: "",
    address: "",
    city: "",
    state: "",
    imprenta_name: "",
    imprenta_tax_id: "",
    imprenta_authorization: "",
    control_assignment_date: "",
    fiscal_enabled: false,
    default_tax_rate: "16",
  });

  const [editingPlan, setEditingPlan] = useState<Record<string, unknown> | null>(null);
  const [featureDraft, setFeatureDraft] = useState<Record<string, string>>({});
  /** Vista del tab Planes: lista | detalle | formulario crear/editar */
  const [planView, setPlanView] = useState<"list" | "detail" | "form">("list");
  const [selectedPlan, setSelectedPlan] = useState<Record<string, unknown> | null>(null);
  const [planForm, setPlanForm] = useState<PlanFormState>(emptyPlanForm());
  const [planSaving, setPlanSaving] = useState(false);
  const [planSearch, setPlanSearch] = useState("");

  const [assignForm, setAssignForm] = useState({ tenant: "", plan: "" });

  const [newCompany, setNewCompany] = useState({
    tenant: "",
    code: "",
    legal_name: "",
    trade_name: "",
    tax_id: "",
    phone: "",
    email: "",
    address: "",
  });

  const [form, setForm] = useState({
    tenant_name: "",
    company_name: "",
    trade_name: "",
    tax_id: "",
    taxpayer_type: "ordinary",
    economic_activity: "",
    address: "",
    state: "",
    city: "",
    phone: "",
    company_email: "",
    admin_email: "",
    admin_password: "",
    admin_first_name: "",
    admin_last_name: "",
    plan_id: "",
  });

  const loadStats = (days = statsDays) => {
    api
      .get(`/platform/stats/?days=${days}`)
      .then((r) => setPlatformStats(r.data))
      .catch(() => setPlatformStats(null));
  };

  const load = () => {

    setLoading(true);
    setError(null);
    Promise.all([
      api.get("/platform/plans/").then((r) => r.data),
      api.get("/platform/companies/").then((r) => r.data),
      api.get("/platform/tenants/").then((r) => r.data).catch(() => []),
      api.get("/platform/subscriptions/").then((r) => r.data).catch(() => []),
      api.get("/platform/users/").then((r) => r.data).catch(() => []),
    ])
      .then(([p, c, t, s, u]) => {
        const list = (x: unknown) =>
          Array.isArray(x) ? x : (x as { results?: unknown[] })?.results || [];
        setPlans(list(p) as Record<string, unknown>[]);
        setCompanies(list(c) as Record<string, unknown>[]);
        setTenants(list(t) as Record<string, unknown>[]);
        setSubscriptions(list(s) as Record<string, unknown>[]);
        setUsers(list(u) as Record<string, unknown>[]);
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
    loadStats(statsDays);
  };

  useEffect(() => {
    load();
  }, []);

  const planById = useMemo(() => {
    const m: Record<string, Record<string, unknown>> = {};
    plans.forEach((p) => {
      m[String(p.id)] = p;
    });
    return m;
  }, [plans]);

  const companyOptions = useMemo(
    () =>
      companies.map((c) => {
        const name = String(c.trade_name || c.legal_name || c.code || "");
        const rif = String(c.tax_id || "");
        return {
          value: String(c.id),
          label: rif ? `${name} · ${rif}` : name,
          searchText: `${name} ${rif} ${String(c.legal_name || "")} ${String(c.code || "")}`,
        };
      }),
    [companies]
  );

  const tenantOptions = useMemo(
    () =>
      tenants.map((tn) => {
        const name = String(tn.name || tn.slug || "");
        const rif = String(tn.tax_id || "");
        return {
          value: String(tn.id),
          label: rif ? `${name} · ${rif}` : name,
          searchText: `${name} ${rif} ${String(tn.slug || "")} ${String(tn.legal_name || "")}`,
        };
      }),
    [tenants]
  );

  const planOptions = useMemo(
    () =>
      plans.map((p) => ({
        value: String(p.id),
        label: `${String(p.name)} (${String(p.code)})`,
        searchText: `${String(p.name)} ${String(p.code)}`,
      })),
    [plans]
  );

  const openEditCompany = async (c: Record<string, unknown>) => {
    setShowCreateCompany(false);
    setEditingCompany(c);
    setEditTenantPlan("");
    let detail = c;
    try {
      const { data } = await api.get(`/platform/companies/${c.id}/`);
      detail = data as Record<string, unknown>;
      setEditingCompany(detail);
    } catch {
      /* usar fila de lista */
    }
    const settings = (detail.settings || {}) as Record<string, unknown>;
    setCompanyForm({
      legal_name: String(detail.legal_name || ""),
      trade_name: String(detail.trade_name || ""),
      tax_id: String(detail.tax_id || ""),
      phone: String(detail.phone || ""),
      email: String(detail.email || ""),
      address: String(detail.address || ""),
      city: String(detail.city || ""),
      state: String(detail.state || ""),
      imprenta_name: String(settings.imprenta_name || ""),
      imprenta_tax_id: String(settings.imprenta_tax_id || ""),
      imprenta_authorization: String(settings.imprenta_authorization || ""),
      control_assignment_date: String(settings.control_assignment_date || "").slice(0, 10),
      fiscal_enabled: Boolean(settings.fiscal_enabled),
      default_tax_rate: String(settings.default_tax_rate ?? "16"),
    });
    // Plan del tenant (si está en suscripciones cargadas)
    const tenantId = String(
      (detail.tenant as { id?: string })?.id || detail.tenant || ""
    );
    const sub = subscriptions.find(
      (s) =>
        String(s.tenant) === tenantId &&
        (s.status === "active" || s.status === "trial" || s.is_active)
    );
    if (sub) {
      setEditTenantPlan(String(sub.plan_name || sub.plan_code || sub.plan || ""));
    }
  };

  const saveCompany = async (e: FormEvent) => {
    e.preventDefault();
    if (!editingCompany?.id) return;
    try {
      await api.patch(`/platform/companies/${editingCompany.id}/`, companyForm);
      await swal.success("Empresa actualizada");
      setEditingCompany(null);
      load();
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    }
  };

  const createCompany = async (e: FormEvent) => {
    e.preventDefault();
    if (!newCompany.tenant || !newCompany.legal_name.trim()) {
      await swal.error("Datos", "Tenant y razón social son obligatorios.");
      return;
    }
    try {
      const code =
        newCompany.code.trim() ||
        newCompany.legal_name
          .trim()
          .toUpperCase()
          .replace(/[^A-Z0-9]+/g, "")
          .slice(0, 12) ||
        "EMP";
      await api.post("/platform/companies/", {
        tenant: newCompany.tenant,
        code,
        legal_name: newCompany.legal_name.trim(),
        trade_name: newCompany.trade_name.trim(),
        tax_id: newCompany.tax_id.trim(),
        phone: newCompany.phone.trim(),
        email: newCompany.email.trim(),
        address: newCompany.address.trim(),
      });
      await swal.success("Empresa creada (sucursal/almacén principal si el plan lo permite)");
      setNewCompany({
        tenant: "",
        code: "",
        legal_name: "",
        trade_name: "",
        tax_id: "",
        phone: "",
        email: "",
        address: "",
      });
      load();
    } catch (err) {
      await swal.error("No se pudo crear", getErrorMessage(err));
    }
  };

  const featMap = (p: Record<string, unknown>) => {
    const feats = (p.features as { key: string; value: string }[]) || [];
    const map: Record<string, string> = {};
    PLAN_FEATURE_CATALOG.forEach((f) => {
      const found = feats.find((x) => x.key === f.key);
      map[f.key] = found ? String(found.value) : f.defaultValue;
    });
    feats.forEach((f) => {
      if (!(f.key in map)) map[f.key] = String(f.value ?? "");
    });
    return map;
  };

  const openPlanDetail = (p: Record<string, unknown>) => {
    setSelectedPlan(p);
    setPlanView("detail");
    setEditingPlan(null);
  };

  const openPlanCreate = () => {
    setPlanForm(emptyPlanForm());
    setSelectedPlan(null);
    setPlanView("form");
  };

  const openPlanEdit = (p: Record<string, unknown>) => {
    setPlanForm({
      id: String(p.id),
      code: String(p.code || ""),
      name: String(p.name || ""),
      description: String(p.description || ""),
      price_monthly: String(p.price_monthly ?? "0"),
      price_yearly: String(p.price_yearly ?? "0"),
      currency: String(p.currency || "USD"),
      is_public: p.is_public !== false,
      is_active: p.is_active !== false,
      sort_order: String(p.sort_order ?? "0"),
      features: featMap(p),
    });
    setSelectedPlan(p);
    setPlanView("form");
  };

  /** Compatibilidad: editar solo features (legado) */
  const openPlanFeatures = (p: Record<string, unknown>) => {
    openPlanEdit(p);
  };

  const backToPlanList = () => {
    setPlanView("list");
    setSelectedPlan(null);
    setEditingPlan(null);
  };

  const savePlanForm = async (e: FormEvent) => {
    e.preventDefault();
    if (!planForm.name.trim()) {
      await swal.error("Datos incompletos", "Indique el nombre del plan.");
      return;
    }
    if (!planForm.code.trim()) {
      await swal.error("Datos incompletos", "Indique un código (ej: basico, pro, enterprise).");
      return;
    }
    setPlanSaving(true);
    try {
      const features = Object.entries(planForm.features)
        .filter(([, v]) => v !== "" && v != null)
        .map(([key, value]) => ({ key, value: String(value) }));
      const payload = {
        code: planForm.code.trim().toLowerCase().replace(/\s+/g, "_"),
        name: planForm.name.trim(),
        description: planForm.description.trim(),
        price_monthly: planForm.price_monthly || "0",
        price_yearly: planForm.price_yearly || "0",
        currency: planForm.currency || "USD",
        is_public: planForm.is_public,
        is_active: planForm.is_active,
        sort_order: Number(planForm.sort_order) || 0,
        features,
        replace_features: true,
      };
      if (planForm.id) {
        await api.patch(`/platform/plans/${planForm.id}/`, payload);
        await swal.success("Plan actualizado", "Los cambios ya están activos para nuevas validaciones de límites.");
      } else {
        await api.post(`/platform/plans/`, payload);
        await swal.success("Plan creado", "El plan ya puede asignarse a tenants.");
      }
      backToPlanList();
      load();
    } catch (err) {
      await swal.error("No se pudo guardar", getErrorMessage(err));
    } finally {
      setPlanSaving(false);
    }
  };

  const savePlanFeatures = async (e: FormEvent) => {
    e.preventDefault();
    // redirige al formulario unificado
    if (editingPlan) openPlanEdit(editingPlan);
  };

  const deactivatePlan = async (p: Record<string, unknown>) => {
    const ok = await swal.confirm(
      "Desactivar plan",
      `¿Desactivar «${p.name}»? Los tenants que ya lo tienen siguen con él, pero no se asignará a nuevos.`,
      "Desactivar",
      true
    );
    if (!ok) return;
    try {
      await api.delete(`/platform/plans/${p.id}/`);
      await swal.success("Plan desactivado");
      backToPlanList();
      load();
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    }
  };

  const restorePlan = async (p: Record<string, unknown>) => {
    try {
      await api.post(`/platform/plans/${p.id}/restore/`);
      await swal.success("Plan restaurado");
      load();
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    }
  };

  const filteredPlans = useMemo(() => {
    const q = planSearch.trim().toLowerCase();
    if (!q) return plans;
    return plans.filter((p) => {
      const hay = `${p.code || ""} ${p.name || ""} ${p.description || ""}`.toLowerCase();
      return hay.includes(q);
    });
  }, [plans, planSearch]);

  const assignPlan = async (e: FormEvent) => {
    e.preventDefault();
    if (!assignForm.tenant || !assignForm.plan) {
      await swal.error("Datos", "Seleccione tenant y plan.");
      return;
    }
    try {
      const { data: assigned } = await api.post("/platform/subscriptions/assign/", {
        tenant: assignForm.tenant,
        plan: assignForm.plan,
      });
      const msg =
        (assigned && (assigned.message || assigned.plan_name)) ||
        "Plan asignado al tenant";
      await swal.success(
        typeof msg === "string" && msg.includes("Plan")
          ? msg
          : `Plan «${assigned?.plan_name || assigned?.plan_code || ""}» asignado`
      );
      setAssignForm({ tenant: "", plan: "" });
      load();
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    }
  };


  const loadImprenta = async (companyId: string) => {
    if (!companyId) {
      setImprentaSeries([]);
      setImprentaCompanyLabel("");
      return;
    }
    setImprentaLoading(true);
    try {
      const { data } = await api.get(`/platform/companies/${companyId}/digital-imprint/`);
      setImprentaCompanyLabel(String(data.company_name || ""));
      const st = data.settings || {};
      setImprentaForm({
        fiscal_enabled: Boolean(st.fiscal_enabled),
        default_tax_rate: String(st.default_tax_rate ?? "16"),
        imprenta_name: String(st.imprenta_name || ""),
        imprenta_tax_id: String(st.imprenta_tax_id || ""),
        imprenta_authorization: String(st.imprenta_authorization || ""),
        control_assignment_date: String(st.control_assignment_date || "").slice(0, 10),
      });
      setImprentaSeries(
        ((data.series as Record<string, unknown>[]) || []).map((s) => ({
          id: String(s.id),
          code: String(s.code || ""),
          name: String(s.name || ""),
          document_type: String(s.document_type || ""),
          prefix: String(s.prefix || ""),
          next_number: Number(s.next_number ?? 1),
          padding: Number(s.padding ?? 8),
          is_fiscal: Boolean(s.is_fiscal),
          control_identifier: String(s.control_identifier || "00"),
          control_number_from:
            s.control_number_from == null ? null : Number(s.control_number_from),
          control_number_to:
            s.control_number_to == null ? null : Number(s.control_number_to),
          control_number_next:
            s.control_number_next == null ? null : Number(s.control_number_next),
        }))
      );
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    } finally {
      setImprentaLoading(false);
    }
  };

  const saveImprenta = async (e: FormEvent) => {
    e.preventDefault();
    if (!imprentaCompanyId) {
      await swal.error("Seleccione una empresa");
      return;
    }
    try {
      const { data } = await api.patch(
        `/platform/companies/${imprentaCompanyId}/digital-imprint/`,
        {
          ...imprentaForm,
          series: imprentaSeries.map((s) => ({
            id: s.id,
            prefix: s.prefix,
            next_number: s.next_number,
            padding: s.padding,
            control_identifier: s.control_identifier,
            control_number_from: s.control_number_from,
            control_number_to: s.control_number_to,
            control_number_next: s.control_number_next,
          })),
        }
      );
      if (data.series_errors?.length) {
        await swal.error(
          "Errores en series",
          data.series_errors.map((x: { error: string }) => x.error).join("; ")
        );
      } else {
        await swal.success("Imprenta digital y rangos de control guardados");
      }
      await loadImprenta(imprentaCompanyId);
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    }
  };

  const createAccount = async (e: FormEvent) => {
    e.preventDefault();
    if (!form.tenant_name || !form.company_name || !form.tax_id || !form.admin_email || !form.admin_password) {
      await swal.error(
        "Completa los campos obligatorios: razón social, RIF, email y contraseña"
      );
      return;
    }
    try {
      await api.post("/platform/users/create-tenant-admin/", form);
      await swal.success("Cuenta creada correctamente");
      setForm({
        tenant_name: "",
        company_name: "",
        trade_name: "",
        tax_id: "",
        taxpayer_type: "ordinary",
        economic_activity: "",
        address: "",
        state: "",
        city: "",
        phone: "",
        company_email: "",
        admin_email: "",
        admin_password: "",
        admin_first_name: "",
        admin_last_name: "",
        plan_id: "",
      });
      load();
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    }
  };

  const suspendCompany = async (c: Record<string, unknown>) => {
    try {
      await api.post(`/platform/companies/${c.id}/suspend/`);
      await swal.success("Empresa suspendida");
      load();
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    }
  };

  const activateCompany = async (c: Record<string, unknown>) => {
    try {
      await api.post(`/platform/companies/${c.id}/activate/`);
      await swal.success("Empresa activada");
      load();
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    }
  };

  if (!user?.is_platform_admin && !user?.is_superuser) {
    return (
      <div>
        <TopBar title="Plataforma" adminMode />
        <div className="p-6 text-red-600 font-medium">Acceso restringido a superusuarios.</div>
      </div>
    );
  }

  const tabs: { id: Tab; label: string }[] = [
    { id: "dashboard", label: "Dashboard" },
    { id: "companies", label: "Empresas" },
    { id: "imprenta", label: "Imprenta digital" },
    { id: "plans", label: "Planes" },
    { id: "subscriptions", label: "Suscripciones" },
    { id: "users", label: "Usuarios" },
    { id: "create", label: "Crear cuenta" },
  ];

  return (
    <div>
      <TopBar title="Panel de plataforma" adminMode />
      <div className="p-6 space-y-4">
        <div className="flex gap-2 border-b flex-wrap">
          {tabs.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => { setTab(t.id); if (t.id !== "plans") { setPlanView("list"); setSelectedPlan(null); } }}
              className={`px-4 py-2 text-sm font-bold ${
                tab === t.id ? "border-b-2 border-[#EF7522] text-[#EF7522]" : "text-gray-500"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        {loading && <LoadingState message="Cargando…" />}
        {error && <ErrorState message={error} onRetry={load} />}


        {tab === "dashboard" && !loading && (
          <PlatformDashboardTab
            platformStats={platformStats}
            statsDays={statsDays}
            setStatsDays={setStatsDays}
            loadStats={loadStats}
          />
        )}

        {/* —— Empresas —— */}
        {tab === "companies" && !loading && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm text-slate-600">
                Gestione empresas por tenant. Los límites del plan aplican al crear.
              </p>
              <button
                type="button"
                className="sige-btn-primary"
                onClick={() => {
                  setEditingCompany(null);
                  setShowCreateCompany((v) => !v);
                }}
              >
                {showCreateCompany ? "Cerrar formulario" : "+ Nueva empresa"}
              </button>
            </div>

            {showCreateCompany && (
            <form onSubmit={createCompany} className="sige-card p-5 space-y-3 max-w-2xl border-2 border-sky-100">
              <h3 className="font-bold text-[#20272B]">Nueva empresa en un tenant</h3>
              <p className="text-xs text-slate-500">
                Respeta el límite del plan (ej. Básico = 1 empresa). Crea sucursal y almacén principal si hay cupo.
              </p>
              <div className="grid sm:grid-cols-2 gap-3">
                <label className="block sm:col-span-2">
                  <span className="sige-label">Tenant *</span>
                  <SearchableSelect
                    options={tenantOptions}
                    value={newCompany.tenant}
                    onChange={(id) => setNewCompany({ ...newCompany, tenant: id })}
                    placeholder="— Seleccione tenant —"
                    searchPlaceholder="Buscar por nombre, slug o RIF…"
                  />
                </label>
                <label className="block">
                  <span className="sige-label">Código</span>
                  <input
                    className="sige-input"
                    value={newCompany.code}
                    onChange={(e) => setNewCompany({ ...newCompany, code: e.target.value })}
                    placeholder="Auto si vacío"
                  />
                </label>
                <label className="block">
                  <span className="sige-label">Nombre comercial (cintillo)</span>
                  <input
                    className="sige-input"
                    value={newCompany.trade_name}
                    onChange={(e) => setNewCompany({ ...newCompany, trade_name: e.target.value })}
                  />
                </label>
                <label className="block sm:col-span-2">
                  <span className="sige-label">Razón social *</span>
                  <input
                    className="sige-input"
                    value={newCompany.legal_name}
                    onChange={(e) => setNewCompany({ ...newCompany, legal_name: e.target.value })}
                    required
                  />
                </label>
                <label className="block">
                  <span className="sige-label">RIF</span>
                  <input
                    className="sige-input"
                    value={newCompany.tax_id}
                    onChange={(e) => setNewCompany({ ...newCompany, tax_id: e.target.value })}
                  />
                </label>
                <label className="block">
                  <span className="sige-label">Teléfono</span>
                  <input
                    className="sige-input"
                    value={newCompany.phone}
                    onChange={(e) => setNewCompany({ ...newCompany, phone: e.target.value })}
                  />
                </label>
                <label className="block">
                  <span className="sige-label">Email</span>
                  <input
                    className="sige-input"
                    type="email"
                    value={newCompany.email}
                    onChange={(e) => setNewCompany({ ...newCompany, email: e.target.value })}
                  />
                </label>
                <label className="block">
                  <span className="sige-label">Dirección</span>
                  <input
                    className="sige-input"
                    value={newCompany.address}
                    onChange={(e) => setNewCompany({ ...newCompany, address: e.target.value })}
                  />
                </label>
              </div>
              <button type="submit" className="sige-btn-primary">
                Crear empresa
              </button>
            </form>
            )}

            <EntityCardList
              empty="Sin empresas"
              items={companies.map((c) => ({
                id: String(c.id),
                title: String(c.trade_name || c.legal_name || c.code),
                badge: (
                  <StatusBadge tone={c.is_active === false ? "danger" : "success"}>
                    {c.is_active === false ? "Suspendida" : "Activa"}
                  </StatusBadge>
                ),
                fields: [
                  { label: "Razón social", value: String(c.legal_name || "—") },
                  { label: "RIF", value: String(c.tax_id || "—") },
                  { label: "Tenant", value: String((c.tenant as { name?: string })?.name || c.tenant || "—") },
                ],
                actions: (
                  <>
                    <CardAction onClick={() => openEditCompany(c)}>Editar</CardAction>
                    {c.is_active === false ? (
                      <CardAction tone="success" onClick={() => activateCompany(c)}>
                        Activar
                      </CardAction>
                    ) : (
                      <CardAction tone="danger" onClick={() => suspendCompany(c)}>
                        Suspender
                      </CardAction>
                    )}
                  </>
                ),
              }))}
            />

            {editingCompany && (
              <form onSubmit={saveCompany} className="sige-card p-5 space-y-3 max-w-xl border-2 border-orange-200">
                <h3 className="font-bold">Editar empresa</h3>
                <p className="text-xs text-slate-500">
                  <strong>Nombre comercial</strong> → cintillo/POS. <strong>Razón social + RIF</strong> → facturas PDF.
                  Complete el bloque fiscal abajo para Profesional+.
                </p>
                <div>
                  <label className="sige-label">Nombre comercial</label>
                  <input
                    className="sige-input"
                    value={companyForm.trade_name}
                    onChange={(e) => setCompanyForm({ ...companyForm, trade_name: e.target.value })}
                  />
                </div>
                <div>
                  <label className="sige-label">Razón social</label>
                  <input
                    className="sige-input"
                    value={companyForm.legal_name}
                    onChange={(e) => setCompanyForm({ ...companyForm, legal_name: e.target.value })}
                  />
                </div>
                <div>
                  <label className="sige-label">RIF</label>
                  <input
                    className="sige-input"
                    value={companyForm.tax_id}
                    onChange={(e) => setCompanyForm({ ...companyForm, tax_id: e.target.value })}
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="sige-label">Teléfono</label>
                    <input
                      className="sige-input"
                      value={companyForm.phone}
                      onChange={(e) => setCompanyForm({ ...companyForm, phone: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="sige-label">Email</label>
                    <input
                      type="email"
                      className="sige-input"
                      value={companyForm.email}
                      onChange={(e) => setCompanyForm({ ...companyForm, email: e.target.value })}
                    />
                  </div>
                </div>
                <div>
                  <label className="sige-label">Dirección</label>
                  <input
                    className="sige-input"
                    value={companyForm.address}
                    onChange={(e) => setCompanyForm({ ...companyForm, address: e.target.value })}
                  />
                </div>
                <div className="border-t pt-4 space-y-3">
                  <div>
                    <p className="text-sm font-bold text-[#20272B]">Facturación fiscal</p>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Para planes <strong>Profesional</strong> o superior: active la facturación y cargue
                      datos de imprenta / autorización digital.
                      {editTenantPlan ? (
                        <span className="block mt-1 text-sky-700">Plan del tenant: {editTenantPlan}</span>
                      ) : null}
                    </p>
                  </div>
                  <label className="flex items-center gap-2 text-sm font-semibold">
                    <input
                      type="checkbox"
                      checked={Boolean(companyForm.fiscal_enabled)}
                      onChange={(e) =>
                        setCompanyForm({ ...companyForm, fiscal_enabled: e.target.checked })
                      }
                    />
                    Facturación fiscal activa en esta empresa
                  </label>
                  <label className="block max-w-[140px]">
                    <span className="sige-label">IVA por defecto (%)</span>
                    <input
                      className="sige-input"
                      value={companyForm.default_tax_rate}
                      onChange={(e) =>
                        setCompanyForm({ ...companyForm, default_tax_rate: e.target.value })
                      }
                    />
                  </label>
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-2">
                    <p className="text-xs font-semibold text-slate-600">
                      Imprenta / emisión digital (SENIAT)
                    </p>
                    <input
                      className="sige-input"
                      placeholder="Razón social imprenta digital"
                      value={companyForm.imprenta_name}
                      onChange={(e) => setCompanyForm({ ...companyForm, imprenta_name: e.target.value })}
                    />
                    <input
                      className="sige-input"
                      placeholder="RIF imprenta"
                      value={companyForm.imprenta_tax_id}
                      onChange={(e) => setCompanyForm({ ...companyForm, imprenta_tax_id: e.target.value })}
                    />
                    <input
                      className="sige-input"
                      placeholder="Autorización (SNAT / providencia)"
                      value={companyForm.imprenta_authorization}
                      onChange={(e) =>
                        setCompanyForm({ ...companyForm, imprenta_authorization: e.target.value })
                      }
                    />
                    <label className="block">
                      <span className="sige-label">Fecha asignación de control</span>
                      <input
                        type="date"
                        className="sige-input"
                        value={companyForm.control_assignment_date}
                        onChange={(e) =>
                          setCompanyForm({ ...companyForm, control_assignment_date: e.target.value })
                        }
                      />
                    </label>
                  </div>
                </div>
                <div className="flex gap-2">
                  <button type="submit" className="sige-btn-primary">
                    Guardar
                  </button>
                  <button type="button" className="sige-btn-ghost" onClick={() => setEditingCompany(null)}>
                    Cancelar
                  </button>
                </div>
              </form>
            )}
          </div>
        )}

        {/* —— Planes —— */}
        {tab === "plans" && !loading && (
          <div className="space-y-4">
            {planView === "list" && (
              <>
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-bold text-[#20272B]">Planes del SaaS</h2>
                    <p className="text-sm text-gray-500">
                      Defina precios, límites y módulos. Los cambios aplican al validar uso de cada cliente.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <input
                      className="sige-input w-48 sm:w-56"
                      placeholder="Buscar plan…"
                      value={planSearch}
                      onChange={(e) => setPlanSearch(e.target.value)}
                    />
                    <button type="button" className="sige-btn-primary" onClick={openPlanCreate}>
                      + Nuevo plan
                    </button>
                  </div>
                </div>

                <EntityCardList
                  empty={planSearch ? "Ningún plan coincide con la búsqueda" : "Aún no hay planes. Cree el primero."}
                  items={filteredPlans.map((p) => {
                    const feats = (p.features as { key: string; value: string }[]) || [];
                    const get = (k: string) => feats.find((f) => f.key === k)?.value;
                    const maxUsers = get("max_users");
                    const maxBranches = get("max_branches");
                    const fiscal = get("feature_fiscal_invoicing");
                    const pos = get("feature_pos");
                    const boolLabel = (v?: string) =>
                      v == null || v === ""
                        ? "—"
                        : ["1", "true", "yes", "si", "sí"].includes(String(v).toLowerCase())
                          ? "Sí"
                          : "No";
                    return {
                      id: String(p.id),
                      title: String(p.name || p.code),
                      onClick: () => openPlanDetail(p),
                      badge: (
                        <div className="flex flex-wrap gap-1">
                          <StatusBadge tone={p.is_active === false ? "danger" : "success"}>
                            {p.is_active === false ? "Inactivo" : "Activo"}
                          </StatusBadge>
                          <StatusBadge tone="neutral">{String(p.code)}</StatusBadge>
                          {p.is_public === false && (
                            <StatusBadge tone="warning">Privado</StatusBadge>
                          )}
                        </div>
                      ),
                      fields: [
                        {
                          label: "Mensual",
                          value: `${p.currency || "USD"} ${p.price_monthly ?? "0"}`,
                        },
                        {
                          label: "Anual",
                          value: `${p.currency || "USD"} ${p.price_yearly ?? "0"}`,
                        },
                        { label: "Usuarios", value: String(maxUsers ?? "—") },
                        { label: "Sucursales", value: String(maxBranches ?? "—") },
                        { label: "POS", value: boolLabel(pos) },
                        { label: "Fiscal", value: boolLabel(fiscal) },
                        { label: "Módulos", value: String(feats.length) },
                        { label: "Orden", value: String(p.sort_order ?? 0) },
                      ],
                      actions: (
                        <>
                          <CardAction onClick={() => openPlanDetail(p)}>Ver detalle</CardAction>
                          <CardAction onClick={() => openPlanEdit(p)}>Editar</CardAction>
                          {p.is_active === false ? (
                            <CardAction tone="success" onClick={() => restorePlan(p)}>
                              Restaurar
                            </CardAction>
                          ) : (
                            <CardAction tone="danger" onClick={() => deactivatePlan(p)}>
                              Desactivar
                            </CardAction>
                          )}
                        </>
                      ),
                    };
                  })}
                />
              </>
            )}

            {planView === "detail" && selectedPlan && (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <button type="button" className="sige-btn-ghost" onClick={backToPlanList}>
                    ← Volver a la lista
                  </button>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      className="sige-btn-primary"
                      onClick={() => openPlanEdit(selectedPlan)}
                    >
                      Editar plan
                    </button>
                    {selectedPlan.is_active === false ? (
                      <button
                        type="button"
                        className="sige-btn-ghost"
                        onClick={() => restorePlan(selectedPlan)}
                      >
                        Restaurar
                      </button>
                    ) : (
                      <button
                        type="button"
                        className="sige-btn-danger"
                        onClick={() => deactivatePlan(selectedPlan)}
                      >
                        Desactivar
                      </button>
                    )}
                  </div>
                </div>

                <div className="sige-card p-5 space-y-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h2 className="text-xl font-bold text-[#20272B]">
                        {String(selectedPlan.name)}
                      </h2>
                      <p className="text-sm text-gray-500 mt-1">
                        Código: <span className="font-mono">{String(selectedPlan.code)}</span>
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-1">
                      <StatusBadge tone={selectedPlan.is_active === false ? "danger" : "success"}>
                        {selectedPlan.is_active === false ? "Inactivo" : "Activo"}
                      </StatusBadge>
                      <StatusBadge tone={selectedPlan.is_public === false ? "warning" : "info"}>
                        {selectedPlan.is_public === false ? "No público" : "Público"}
                      </StatusBadge>
                    </div>
                  </div>

                  {selectedPlan.description ? (
                    <p className="text-sm text-gray-700 whitespace-pre-wrap">
                      {String(selectedPlan.description)}
                    </p>
                  ) : (
                    <p className="text-sm text-gray-400 italic">Sin descripción</p>
                  )}

                  <div className="grid sm:grid-cols-2 md:grid-cols-4 gap-3">
                    <div className="rounded-lg bg-orange-50 border border-orange-100 p-3">
                      <div className="text-xs text-gray-500">Precio mensual</div>
                      <div className="text-lg font-bold text-[#EF7522]">
                        {String(selectedPlan.currency || "USD")}{" "}
                        {String(selectedPlan.price_monthly ?? "0")}
                      </div>
                    </div>
                    <div className="rounded-lg bg-slate-50 border border-slate-100 p-3">
                      <div className="text-xs text-gray-500">Precio anual</div>
                      <div className="text-lg font-bold text-[#20272B]">
                        {String(selectedPlan.currency || "USD")}{" "}
                        {String(selectedPlan.price_yearly ?? "0")}
                      </div>
                    </div>
                    <div className="rounded-lg bg-slate-50 border border-slate-100 p-3">
                      <div className="text-xs text-gray-500">Orden de visualización</div>
                      <div className="text-lg font-bold">{String(selectedPlan.sort_order ?? 0)}</div>
                    </div>
                    <div className="rounded-lg bg-slate-50 border border-slate-100 p-3">
                      <div className="text-xs text-gray-500">Características configuradas</div>
                      <div className="text-lg font-bold">
                        {String(
                          ((selectedPlan.features as unknown[]) || []).length ||
                            selectedPlan.features_count ||
                            0
                        )}
                      </div>
                    </div>
                  </div>
                </div>

                {FEATURE_GROUPS.map((g) => {
                  const feats = (selectedPlan.features as { key: string; value: string }[]) || [];
                  const defs = PLAN_FEATURE_CATALOG.filter((f) => f.group === g.id);
                  return (
                    <div key={g.id} className="sige-card p-5 space-y-3">
                      <div>
                        <h3 className="font-bold text-[#20272B]">{g.title}</h3>
                        <p className="text-xs text-gray-500">{g.subtitle}</p>
                      </div>
                      <div className="grid sm:grid-cols-2 gap-3">
                        {defs.map((def) => {
                          const raw = feats.find((f) => f.key === def.key)?.value;
                          const display =
                            def.kind === "boolean"
                              ? raw == null || raw === ""
                                ? "—"
                                : ["1", "true", "yes", "si", "sí"].includes(String(raw).toLowerCase())
                                  ? "Incluido"
                                  : "No incluido"
                              : raw == null || raw === ""
                                ? "—"
                                : String(raw);
                          const tone =
                            def.kind === "boolean" &&
                            ["1", "true", "yes", "si", "sí"].includes(String(raw || "").toLowerCase())
                              ? "success"
                              : def.kind === "boolean"
                                ? "neutral"
                                : "info";
                          return (
                            <div
                              key={def.key}
                              className="flex items-center justify-between gap-2 rounded-lg border border-gray-100 bg-gray-50 px-3 py-2"
                            >
                              <div className="min-w-0">
                                <div className="text-sm font-medium text-[#20272B]">{def.label}</div>
                                <div className="text-xs text-gray-500 truncate">{def.help}</div>
                              </div>
                              <StatusBadge tone={tone as "success" | "neutral" | "info"}>
                                {display}
                              </StatusBadge>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {planView === "form" && (
              <form onSubmit={savePlanForm} className="space-y-4 max-w-4xl">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <button type="button" className="sige-btn-ghost" onClick={backToPlanList}>
                    ← Cancelar
                  </button>
                  <h2 className="text-lg font-bold text-[#20272B]">
                    {planForm.id ? "Editar plan" : "Crear nuevo plan"}
                  </h2>
                </div>

                <div className="sige-card p-5 space-y-4">
                  <h3 className="font-bold text-[#20272B]">Datos generales</h3>
                  <p className="text-xs text-gray-500">
                    Información básica que verá el equipo comercial y el cliente.
                  </p>
                  <div className="grid sm:grid-cols-2 gap-4">
                    <label className="block sm:col-span-2">
                      <span className="sige-label">Nombre del plan *</span>
                      <input
                        className="sige-input"
                        value={planForm.name}
                        onChange={(e) => setPlanForm({ ...planForm, name: e.target.value })}
                        placeholder="Ej: Profesional"
                        required
                      />
                    </label>
                    <label className="block">
                      <span className="sige-label">Código interno *</span>
                      <input
                        className="sige-input font-mono"
                        value={planForm.code}
                        onChange={(e) => setPlanForm({ ...planForm, code: e.target.value })}
                        placeholder="ej: profesional"
                        required
                        disabled={Boolean(planForm.id)}
                      />
                      <span className="text-xs text-gray-400">
                        Solo letras, números y guion bajo. No se puede cambiar después de crear.
                      </span>
                    </label>
                    <label className="block">
                      <span className="sige-label">Orden en listas</span>
                      <input
                        className="sige-input"
                        type="number"
                        min={0}
                        value={planForm.sort_order}
                        onChange={(e) => setPlanForm({ ...planForm, sort_order: e.target.value })}
                      />
                    </label>
                    <label className="block sm:col-span-2">
                      <span className="sige-label">Descripción</span>
                      <textarea
                        className="sige-input min-h-[80px]"
                        value={planForm.description}
                        onChange={(e) => setPlanForm({ ...planForm, description: e.target.value })}
                        placeholder="Resumen comercial del plan para el equipo interno…"
                      />
                    </label>
                  </div>
                </div>

                <div className="sige-card p-5 space-y-4">
                  <h3 className="font-bold text-[#20272B]">Precios de referencia</h3>
                  <p className="text-xs text-gray-500">
                    Valores orientativos. La facturación real puede manejarse fuera del sistema.
                  </p>
                  <div className="grid sm:grid-cols-3 gap-4">
                    <label className="block">
                      <span className="sige-label">Moneda</span>
                      <select
                        className="sige-input"
                        value={planForm.currency}
                        onChange={(e) => setPlanForm({ ...planForm, currency: e.target.value })}
                      >
                        <option value="USD">USD</option>
                        <option value="VES">VES</option>
                        <option value="EUR">EUR</option>
                      </select>
                    </label>
                    <label className="block">
                      <span className="sige-label">Precio mensual</span>
                      <input
                        className="sige-input"
                        type="number"
                        min={0}
                        step="0.01"
                        value={planForm.price_monthly}
                        onChange={(e) =>
                          setPlanForm({ ...planForm, price_monthly: e.target.value })
                        }
                      />
                    </label>
                    <label className="block">
                      <span className="sige-label">Precio anual</span>
                      <input
                        className="sige-input"
                        type="number"
                        min={0}
                        step="0.01"
                        value={planForm.price_yearly}
                        onChange={(e) =>
                          setPlanForm({ ...planForm, price_yearly: e.target.value })
                        }
                      />
                    </label>
                  </div>
                </div>

                <div className="sige-card p-5 space-y-4">
                  <h3 className="font-bold text-[#20272B]">Visibilidad y estado</h3>
                  <div className="flex flex-col sm:flex-row gap-4">
                    <label className="flex items-center gap-3 cursor-pointer select-none">
                      <input
                        type="checkbox"
                        className="h-4 w-4 rounded border-gray-300 text-[#EF7522] focus:ring-[#EF7522]"
                        checked={planForm.is_public}
                        onChange={(e) =>
                          setPlanForm({ ...planForm, is_public: e.target.checked })
                        }
                      />
                      <span>
                        <span className="font-medium text-sm">Visible públicamente</span>
                        <span className="block text-xs text-gray-500">
                          Puede mostrarse en comparativas o landing de planes.
                        </span>
                      </span>
                    </label>
                    <label className="flex items-center gap-3 cursor-pointer select-none">
                      <input
                        type="checkbox"
                        className="h-4 w-4 rounded border-gray-300 text-[#EF7522] focus:ring-[#EF7522]"
                        checked={planForm.is_active}
                        onChange={(e) =>
                          setPlanForm({ ...planForm, is_active: e.target.checked })
                        }
                      />
                      <span>
                        <span className="font-medium text-sm">Plan activo</span>
                        <span className="block text-xs text-gray-500">
                          Si está inactivo no se asigna a nuevos tenants.
                        </span>
                      </span>
                    </label>
                  </div>
                </div>

                {FEATURE_GROUPS.map((g) => (
                  <div key={g.id} className="sige-card p-5 space-y-4">
                    <div>
                      <h3 className="font-bold text-[#20272B]">{g.title}</h3>
                      <p className="text-xs text-gray-500">{g.subtitle}</p>
                    </div>
                    <div className="grid sm:grid-cols-2 gap-4">
                      {PLAN_FEATURE_CATALOG.filter((f) => f.group === g.id).map((def) => (
                        <div key={def.key} className="rounded-lg border border-gray-100 bg-gray-50/80 p-3">
                          {def.kind === "boolean" ? (
                            <label className="flex items-start gap-3 cursor-pointer select-none">
                              <input
                                type="checkbox"
                                className="mt-1 h-4 w-4 rounded border-gray-300 text-[#EF7522] focus:ring-[#EF7522]"
                                checked={["1", "true", "yes", "si", "sí"].includes(
                                  String(planForm.features[def.key] || "").toLowerCase()
                                )}
                                onChange={(e) =>
                                  setPlanForm({
                                    ...planForm,
                                    features: {
                                      ...planForm.features,
                                      [def.key]: e.target.checked ? "true" : "false",
                                    },
                                  })
                                }
                              />
                              <span>
                                <span className="font-medium text-sm text-[#20272B]">
                                  {def.label}
                                </span>
                                <span className="block text-xs text-gray-500">{def.help}</span>
                              </span>
                            </label>
                          ) : (
                            <label className="block">
                              <span className="sige-label">{def.label}</span>
                              <input
                                className="sige-input"
                                type="number"
                                min={0}
                                value={planForm.features[def.key] ?? ""}
                                onChange={(e) =>
                                  setPlanForm({
                                    ...planForm,
                                    features: {
                                      ...planForm.features,
                                      [def.key]: e.target.value,
                                    },
                                  })
                                }
                              />
                              <span className="text-xs text-gray-400">{def.help}</span>
                            </label>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                ))}

                <div className="flex flex-wrap gap-2 sticky bottom-2 bg-white/90 backdrop-blur border border-gray-100 rounded-xl p-3 shadow-md">
                  <button
                    type="submit"
                    className="sige-btn-primary"
                    disabled={planSaving}
                  >
                    {planSaving
                      ? "Guardando…"
                      : planForm.id
                        ? "Guardar cambios"
                        : "Crear plan"}
                  </button>
                  <button
                    type="button"
                    className="sige-btn-ghost"
                    onClick={backToPlanList}
                    disabled={planSaving}
                  >
                    Cancelar
                  </button>
                </div>
              </form>
            )}
          </div>
        )}

        {/* —— Suscripciones —— */}
        {tab === "subscriptions" && !loading && (
          <div className="space-y-4">
            <form onSubmit={assignPlan} className="sige-card p-5 space-y-3 max-w-lg">
              <h3 className="font-bold">Asignar / cambiar plan</h3>
              <p className="text-xs text-slate-500">
                Cancela la suscripción activa previa del tenant y crea una nueva activa.
              </p>
              <label className="block">
                <span className="sige-label">Tenant</span>
                <SearchableSelect
                  options={tenantOptions}
                  value={assignForm.tenant}
                  onChange={(id) => setAssignForm({ ...assignForm, tenant: id })}
                  placeholder="— Seleccione tenant —"
                  searchPlaceholder="Buscar por nombre, slug o RIF…"
                />
              </label>
              <label className="block">
                <span className="sige-label">Plan</span>
                <SearchableSelect
                  options={planOptions}
                  value={assignForm.plan}
                  onChange={(id) => setAssignForm({ ...assignForm, plan: id })}
                  placeholder="— Seleccione plan —"
                  searchPlaceholder="Buscar plan…"
                />
              </label>
              <button type="submit" className="sige-btn-primary">
                Asignar plan
              </button>
            </form>
            <EntityCardList
              empty="Sin suscripciones"
              items={subscriptions.map((s) => ({
                id: String(s.id),
                title: `${String(s.tenant_name || s.tenant)} → ${String(s.plan_name || s.plan_code || "plan")}`,
                badge: (
                  <StatusBadge tone={s.status === "active" ? "success" : "neutral"}>
                    {String(s.status)}
                  </StatusBadge>
                ),
                fields: [
                  { label: "Ciclo", value: String(s.billing_cycle || "—") },
                  { label: "Inicio", value: String(s.starts_at || "—").slice(0, 10) },
                ],
                actions: null,
              }))}
            />
          </div>
        )}


        {/* —— Imprenta digital —— */}
        {tab === "imprenta" && !loading && (
          <div className="space-y-4 max-w-4xl">
            <div className="sige-card p-5 space-y-3">
              <h3 className="font-bold text-[#20272B]">Imprenta digital y números de control</h3>
              <p className="text-xs text-slate-500">
                Configure la imprenta autorizada (SENIAT) y los rangos de número de control por serie
                documental. Aplicable a empresas con plan Profesional o superior.
              </p>
              <label className="block max-w-md">
                <span className="sige-label">Empresa</span>
                <SearchableSelect
                  options={companyOptions}
                  value={imprentaCompanyId}
                  onChange={(id) => {
                    setImprentaCompanyId(id);
                    void loadImprenta(id);
                  }}
                  placeholder="— Seleccione empresa —"
                  searchPlaceholder="Buscar por nombre o RIF…"
                />
              </label>
              {imprentaCompanyLabel && (
                <p className="text-sm font-semibold text-sky-800">
                  Editando: {imprentaCompanyLabel}
                </p>
              )}
            </div>

            {imprentaLoading && <LoadingState message="Cargando configuración…" />}

            {imprentaCompanyId && !imprentaLoading && (
              <form onSubmit={saveImprenta} className="space-y-4">
                <div className="sige-card p-5 space-y-3">
                  <h4 className="font-bold text-sm">Datos de la imprenta digital</h4>
                  <label className="flex items-center gap-2 text-sm font-semibold">
                    <input
                      type="checkbox"
                      checked={imprentaForm.fiscal_enabled}
                      onChange={(e) =>
                        setImprentaForm({ ...imprentaForm, fiscal_enabled: e.target.checked })
                      }
                    />
                    Facturación fiscal activa
                  </label>
                  <div className="grid sm:grid-cols-2 gap-3">
                    <label className="block sm:col-span-2">
                      <span className="sige-label">Razón social imprenta</span>
                      <input
                        className="sige-input"
                        value={imprentaForm.imprenta_name}
                        onChange={(e) =>
                          setImprentaForm({ ...imprentaForm, imprenta_name: e.target.value })
                        }
                        placeholder="Imprenta autorizada"
                      />
                    </label>
                    <label className="block">
                      <span className="sige-label">RIF imprenta</span>
                      <input
                        className="sige-input"
                        value={imprentaForm.imprenta_tax_id}
                        onChange={(e) =>
                          setImprentaForm({ ...imprentaForm, imprenta_tax_id: e.target.value })
                        }
                      />
                    </label>
                    <label className="block">
                      <span className="sige-label">IVA por defecto (%)</span>
                      <input
                        className="sige-input"
                        value={imprentaForm.default_tax_rate}
                        onChange={(e) =>
                          setImprentaForm({ ...imprentaForm, default_tax_rate: e.target.value })
                        }
                      />
                    </label>
                    <label className="block sm:col-span-2">
                      <span className="sige-label">Autorización / Providencia</span>
                      <input
                        className="sige-input"
                        value={imprentaForm.imprenta_authorization}
                        onChange={(e) =>
                          setImprentaForm({
                            ...imprentaForm,
                            imprenta_authorization: e.target.value,
                          })
                        }
                        placeholder="SNAT/… o nomenclatura SENIAT"
                      />
                    </label>
                    <label className="block">
                      <span className="sige-label">Fecha asignación de control</span>
                      <input
                        type="date"
                        className="sige-input"
                        value={imprentaForm.control_assignment_date}
                        onChange={(e) =>
                          setImprentaForm({
                            ...imprentaForm,
                            control_assignment_date: e.target.value,
                          })
                        }
                      />
                    </label>
                  </div>
                </div>

                <div className="sige-card p-5 space-y-3">
                  <h4 className="font-bold text-sm">Series y rangos de número de control</h4>
                  <p className="text-xs text-slate-500">
                    Defina el rango autorizado (desde / hasta), el siguiente control a usar y el
                    identificador de 2 dígitos. El siguiente número de documento es independiente del control.
                  </p>
                  {imprentaSeries.length === 0 ? (
                    <p className="text-sm text-amber-700">
                      Esta empresa aún no tiene series documentales. Cree series en Fiscal o ejecute
                      seed_demo / ensure_company_series.
                    </p>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full text-sm border-collapse">
                        <thead>
                          <tr className="text-left text-xs text-slate-500 border-b">
                            <th className="py-2 pr-2">Serie</th>
                            <th className="py-2 pr-2">Prefijo</th>
                            <th className="py-2 pr-2">Sig. doc</th>
                            <th className="py-2 pr-2">ID ctrl</th>
                            <th className="py-2 pr-2">Control desde</th>
                            <th className="py-2 pr-2">Control hasta</th>
                            <th className="py-2 pr-2">Sig. control</th>
                          </tr>
                        </thead>
                        <tbody>
                          {imprentaSeries.map((s, idx) => (
                            <tr key={s.id} className="border-b border-slate-100 align-top">
                              <td className="py-2 pr-2">
                                <div className="font-semibold">{s.code}</div>
                                <div className="text-[11px] text-slate-500">
                                  {s.name} · {s.document_type}
                                  {s.is_fiscal ? " · fiscal" : " · no fiscal"}
                                </div>
                              </td>
                              <td className="py-2 pr-2">
                                <input
                                  className="sige-input w-20"
                                  value={s.prefix}
                                  onChange={(e) => {
                                    const next = [...imprentaSeries];
                                    next[idx] = { ...s, prefix: e.target.value };
                                    setImprentaSeries(next);
                                  }}
                                />
                              </td>
                              <td className="py-2 pr-2">
                                <input
                                  type="number"
                                  min={1}
                                  className="sige-input w-24"
                                  value={s.next_number}
                                  onChange={(e) => {
                                    const next = [...imprentaSeries];
                                    next[idx] = {
                                      ...s,
                                      next_number: Number(e.target.value) || 1,
                                    };
                                    setImprentaSeries(next);
                                  }}
                                />
                              </td>
                              <td className="py-2 pr-2">
                                <input
                                  className="sige-input w-14"
                                  maxLength={2}
                                  value={s.control_identifier}
                                  onChange={(e) => {
                                    const next = [...imprentaSeries];
                                    next[idx] = {
                                      ...s,
                                      control_identifier: e.target.value.slice(0, 2),
                                    };
                                    setImprentaSeries(next);
                                  }}
                                />
                              </td>
                              <td className="py-2 pr-2">
                                <input
                                  type="number"
                                  className="sige-input w-28"
                                  value={s.control_number_from ?? ""}
                                  onChange={(e) => {
                                    const next = [...imprentaSeries];
                                    const v = e.target.value;
                                    next[idx] = {
                                      ...s,
                                      control_number_from: v === "" ? null : Number(v),
                                    };
                                    setImprentaSeries(next);
                                  }}
                                />
                              </td>
                              <td className="py-2 pr-2">
                                <input
                                  type="number"
                                  className="sige-input w-28"
                                  value={s.control_number_to ?? ""}
                                  onChange={(e) => {
                                    const next = [...imprentaSeries];
                                    const v = e.target.value;
                                    next[idx] = {
                                      ...s,
                                      control_number_to: v === "" ? null : Number(v),
                                    };
                                    setImprentaSeries(next);
                                  }}
                                />
                              </td>
                              <td className="py-2 pr-2">
                                <input
                                  type="number"
                                  className="sige-input w-28"
                                  value={s.control_number_next ?? ""}
                                  onChange={(e) => {
                                    const next = [...imprentaSeries];
                                    const v = e.target.value;
                                    next[idx] = {
                                      ...s,
                                      control_number_next: v === "" ? null : Number(v),
                                    };
                                    setImprentaSeries(next);
                                  }}
                                />
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                <button type="submit" className="sige-btn-primary">
                  Guardar imprenta y rangos
                </button>
              </form>
            )}
          </div>
        )}

        {/* —— Users —— */}
        {tab === "users" && !loading && (
          <EntityCardList
            empty="Sin usuarios"
            items={users.map((u) => ({
              id: String(u.id),
              title: String(u.email || u.full_name || u.id),
              badge: (
                <StatusBadge tone={u.is_platform_admin ? "success" : "neutral"}>
                  {u.is_platform_admin ? "Platform" : "Usuario"}
                </StatusBadge>
              ),
              fields: [
                { label: "Nombre", value: String(u.full_name || "—") },
                { label: "Activo", value: u.is_active === false ? "No" : "Sí" },
              ],
              actions: null,
            }))}
          />
        )}

        {/* —— Create account —— */}
        {tab === "create" && (
          <form onSubmit={createAccount} className="sige-card p-5 space-y-3 max-w-lg">
            <h3 className="font-bold">Crear cuenta (tenant + empresa + admin)</h3>
            <div>
              <label className="sige-label">Nombre tenant *</label>
              <input
                className="sige-input"
                value={form.tenant_name}
                onChange={(e) => setForm({ ...form, tenant_name: e.target.value })}
                required
              />
            </div>
            <div>
              <label className="sige-label">Razón social empresa *</label>
              <input
                className="sige-input"
                value={form.company_name}
                onChange={(e) => setForm({ ...form, company_name: e.target.value })}
                required
              />
            </div>
            <div>
              <label className="sige-label">Nombre comercial</label>
              <input
                className="sige-input"
                value={form.trade_name}
                onChange={(e) => setForm({ ...form, trade_name: e.target.value })}
              />
            </div>
            <div>
              <label className="sige-label">RIF *</label>
              <input
                className="sige-input"
                value={form.tax_id}
                onChange={(e) => setForm({ ...form, tax_id: e.target.value })}
                required
              />
            </div>
            <div>
              <label className="sige-label">Plan inicial</label>
              <SearchableSelect
                options={[
                  { value: "", label: "Sin plan (límites seguros)", searchText: "sin plan" },
                  ...planOptions,
                ]}
                value={form.plan_id}
                onChange={(id) => setForm({ ...form, plan_id: id })}
                placeholder="Sin plan (límites seguros)"
                searchPlaceholder="Buscar plan…"
              />
            </div>
            <div>
              <label className="sige-label">Email admin *</label>
              <input
                type="email"
                className="sige-input"
                value={form.admin_email}
                onChange={(e) => setForm({ ...form, admin_email: e.target.value })}
                required
              />
            </div>
            <div>
              <label className="sige-label">Contraseña admin *</label>
              <input
                type="password"
                className="sige-input"
                value={form.admin_password}
                onChange={(e) => setForm({ ...form, admin_password: e.target.value })}
                required
              />
            </div>
            <button type="submit" className="sige-btn-primary">
              Crear cuenta
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
