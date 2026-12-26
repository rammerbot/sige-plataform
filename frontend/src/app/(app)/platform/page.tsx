"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function PlatformPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState<"companies" | "plans" | "users" | "create">("tenants");
  const [tenants, setTenants] = useState<Record<string, unknown>[]>([]);
  const [plans, setPlans] = useState<Record<string, unknown>[]>();
  const [users, setUsers] = useState<Record<string, unknown>[]>();
  const [companies, setCompanies] = useState<Record<string, unknown>[]>([]);
  const [editingUser, setEditingUser] = useState<Record<string, unknown> | null>(null);
  const [editingCompany, setEditingCompany] = useState<Record<string, unknown> | null>(null);
  const [userForm, setUserForm] = useState({ email: "", first_name: "", last_name: "", password: "", is_active: true });
  const [companyForm, setCompanyForm] = useState({ legal_name: "", trade_name: "", tax_id: "", phone: "", email: "", address: "" });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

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

  const load = () => {
    setLoading(true);
    setError(null);
    Promise.all([
      api.get("/platform/tenants/").then((r) => r.data),
      api.get("/platform/plans/").then((r) => r.data),
      api.get("/platform/users/").then((r) => r.data),
      api.get("/platform/companies/").then((r) => r.data),
    ])
      .then(([t, p, u, c]) => {
        setTenants(Array.isArray(t) ? t : t.results || []);
        setPlans(Array.isArray(p) ? p : p.results || []);
        setUsers(Array.isArray(u) ? u : u.results || []);
        setCompanies(Array.isArray(c) ? c : c.results || []);
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };


  const suspendTenant = async (id: string) => {
    if (!await swal.confirm("¿Suspender este tenant?")) return;
    try {
      await api.post(`/platform/tenants/${id}/suspend/`);
      await swal.success("Tenant suspendido");
      load();
    } catch (e) { await swal.error("Error", getErrorMessage(e)); }
  };

  const activateTenant = async (id: string) => {
    try {
      await api.post(`/platform/tenants/${id}/activate/`);
      await swal.success("Tenant activado");
      load();
    } catch (e) { await swal.error("Error", getErrorMessage(e)); }
  };

  const deleteTenant = async (id: string) => {
    if (!await swal.confirm("¿Eliminar este tenant? Esta acción no se puede deshacer.")) return;
    try {
      await api.delete(`/platform/tenants/${id}/`);
      await swal.success("Tenant eliminado");
      load();
    } catch (e) { await swal.error("Error", getErrorMessage(e)); }
  };


  const suspendUser = async (id: string) => {
    if (!await swal.confirm("¿Suspender este usuario?")) return;
    try {
      await api.post(`/platform/users/${id}/suspend/`);
      await swal.success("Usuario suspendido");
      load();
    } catch (e) { await swal.error("Error", getErrorMessage(e)); }
  };

  const activateUser = async (id: string) => {
    try {
      await api.post(`/platform/users/${id}/activate/`);
      await swal.success("Usuario activado");
      load();
    } catch (e) { await swal.error("Error", getErrorMessage(e)); }
  };

  const deleteUser = async (id: string) => {
    if (!await swal.confirm("¿Eliminar este usuario?")) return;
    try {
      await api.delete(`/platform/users/${id}/`);
      await swal.success("Usuario eliminado");
      load();
    } catch (e) { await swal.error("Error", getErrorMessage(e)); }
  };


  const suspendCompany = async (id: string) => {
    if (!await swal.confirm("¿Suspender esta empresa?")) return;
    try {
      await api.post(`/platform/companies/${id}/suspend/`);
      await swal.success("Empresa suspendida");
      load();
    } catch (e) { await swal.error("Error", getErrorMessage(e)); }
  };

  const activateCompany = async (id: string) => {
    try {
      await api.post(`/platform/companies/${id}/activate/`);
      await swal.success("Empresa activada");
      load();
    } catch (e) { await swal.error("Error", getErrorMessage(e)); }
  };

  const deleteCompany = async (id: string) => {
    if (!await swal.confirm("¿Eliminar esta empresa?")) return;
    try {
      await api.delete(`/platform/companies/${id}/`);
      await swal.success("Empresa eliminada");
      load();
    } catch (e) { await swal.error("Error", getErrorMessage(e)); }
  };


  const openEditUser = (u: Record<string, unknown>) => {
    setEditingUser(u);
    setUserForm({
      email: String(u.email || ""),
      first_name: String(u.first_name || ""),
      last_name: String(u.last_name || ""),
      password: "",
      is_active: Boolean(u.is_active),
    });
  };

  const saveUser = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingUser?.id) return;
    try {
      const payload: Record<string, unknown> = {
        email: userForm.email,
        first_name: userForm.first_name,
        last_name: userForm.last_name,
        is_active: userForm.is_active,
      };
      if (userForm.password) payload.password = userForm.password;
      await api.patch(`/platform/users/${editingUser.id}/`, payload);
      await swal.success("Usuario actualizado");
      setEditingUser(null);
      load();
    } catch (err) { await swal.error("Error", getErrorMessage(err)); }
  };

  const openEditCompany = (c: Record<string, unknown>) => {
    setEditingCompany(c);
    setCompanyForm({
      legal_name: String(c.legal_name || ""),
      trade_name: String(c.trade_name || ""),
      tax_id: String(c.tax_id || ""),
      phone: String(c.phone || ""),
      email: String(c.email || ""),
      address: String(c.address || ""),
    });
  };

  const saveCompany = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingCompany?.id) return;
    try {
      await api.patch(`/platform/companies/${editingCompany.id}/`, companyForm);
      await swal.success("Empresa actualizada");
      setEditingCompany(null);
      load();
    } catch (err) { await swal.error("Error", getErrorMessage(err)); }
  };

  useEffect(() => {
    load();
  }, []);

  const createTenant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.tenant_name || !form.company_name || !form.tax_id || !form.admin_email || !form.admin_password) {
      await swal.error("Completa los campos obligatorios: razón social, RIF, email y contraseña");
      return;
    }
    try {
      await api.post("/platform/users/create-tenant-admin/", form);
      await swal.success("Tenant y administrador creados");
      setForm({ tenant_name: "", company_name: "", trade_name: "", tax_id: "", taxpayer_type: "ordinary", economic_activity: "", address: "", state: "", city: "", phone: "", company_email: "", admin_email: "", admin_password: "", admin_first_name: "", admin_last_name: "", plan_id: "" });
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

  return (
    <div>
      <TopBar title="Panel de plataforma" adminMode />
      <div className="p-6 space-y-4">
        <div className="flex gap-2 border-b">
          {(["companies", "plans", "users", "create"] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={`px-4 py-2 text-sm font-bold ${tab === t ? "border-b-2 border-[#EF7522] text-[#EF7522]" : "text-gray-500"}`}
            >
              {t === "companies" ? "Empresas" : t === "plans" ? "Planes" : t === "users" ? "Usuarios" : "Crear cuenta"}
            </button>
          ))}
        </div>

        {loading && <LoadingState message="Cargando…" />}
        {error && <ErrorState message={error} onRetry={load} />}

                
        {tab === "companies" && !loading && (
          <div className="space-y-3">
            {companies.map((c) => (
              <div key={String(c.id)} className="bg-white rounded-xl border border-gray-100 shadow-md hover:shadow-lg transition p-4">
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1">
                    <div className="flex items-center gap-3">
                      <h3 className="text-lg font-bold text-[#20272B]">{String(c.legal_name)}</h3>
                      <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${
                        c.is_active ? "bg-green-100 text-green-700" : "bg-amber-100 text-amber-700"
                      }`}>
                        {c.is_active ? "Activa" : "Suspendida"}
                      </span>
                    </div>
                    <div className="mt-2 grid grid-cols-2 md:grid-cols-4 gap-2 text-sm text-gray-600">
                      <div><span className="font-medium text-gray-400">RIF:</span> {String(c.tax_id || "—")}</div>
                      <div><span className="font-medium text-gray-400">Tenant:</span> {String((c.tenant as any)?.name || c.tenant || "—")}</div>
                      <div><span className="font-medium text-gray-400">Teléfono:</span> {String(c.phone || "—")}</div>
                      <div><span className="font-medium text-gray-400">Email:</span> {String(c.email || "—")}</div>
                    </div>
                  </div>
                  <div className="flex gap-2 shrink-0">
                    {c.is_active ? (
                      <button type="button" className="text-xs font-bold text-amber-600 hover:underline" onClick={() => suspendCompany(String(c.id))}>Suspender</button>
                    ) : (
                      <button type="button" className="text-xs font-bold text-green-600 hover:underline" onClick={() => activateCompany(String(c.id))}>Activar</button>
                    )}
                    <button type="button" className="text-xs font-bold text-[#EF7522] hover:underline" onClick={() => openEditCompany(c)}>Editar</button>
                    <button type="button" className="text-xs font-bold text-red-600 hover:underline" onClick={() => deleteCompany(String(c.id))}>Eliminar</button>
                  </div>
                </div>
              </div>
            ))}
            {companies.length === 0 && (
              <div className="bg-white rounded-xl border border-gray-100 p-10 text-center text-gray-400">
                No hay empresas registradas
              </div>
            )}
          </div>
        )}

{tab === "plans" && !loading && (
          <DataTable
            columns={[
              { key: "code", label: "Código" },
              { key: "name", label: "Nombre" },
              { key: "price_monthly", label: "Precio mensual" },
              { key: "currency", label: "Moneda" },
            ]}
            rows={plans}
          />
        )}

        
        {tab === "users" && !loading && (
          <DataTable
            columns={[
              { key: "email", label: "Email" },
              { key: "name", label: "Nombre" },
              { key: "active", label: "Estado" },
              { key: "admin", label: "Admin" },
              { key: "actions", label: "Acciones" },
            ]}
            rows={users.map((u) => ({
              email: u.email,
              name: [u.first_name, u.last_name].filter(Boolean).join(" ") || "—",
              active: u.is_active ? "Activo" : "Suspendido",
              admin: u.is_platform_admin ? "Sí" : "No",
              actions: (
                <div className="flex gap-2 text-xs">
                  {u.is_active ? (
                    <button type="button" className="font-bold text-amber-600" onClick={() => suspendUser(String(u.id))}>Suspender</button>
                  ) : (
                    <button type="button" className="font-bold text-green-600" onClick={() => activateUser(String(u.id))}>Activar</button>
                  )}
                  <button type="button" className="font-bold text-[#EF7522]" onClick={() => openEditUser(u)}>Editar</button>
                  <button type="button" className="font-bold text-red-600" onClick={() => deleteUser(String(u.id))}>Eliminar</button>
                </div>
              ),
            }))}
          />
        )}

{tab === "create" && (
          <form onSubmit={createTenant} className="sige-card p-5 space-y-3 max-w-lg">
            <h3 className="font-bold">Nueva cuenta</h3>
            <div>
              <label className="sige-label">Nombre del tenant *</label>
              <input className="sige-input" value={form.tenant_name} onChange={(e) => setForm({ ...form, tenant_name: e.target.value })} required />
            </div>
            <div>
              <label className="sige-label">Razón social *</label>
              <input className="sige-input" value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} required />
            </div>
            <div>
              <label className="sige-label">Nombre comercial</label>
              <input className="sige-input" value={form.trade_name} onChange={(e) => setForm({ ...form, trade_name: e.target.value })} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="sige-label">RIF *</label>
                <input className="sige-input" value={form.tax_id} onChange={(e) => setForm({ ...form, tax_id: e.target.value })} required placeholder="J-12345678-9" />
              </div>
              <div>
                <label className="sige-label">Tipo de contribuyente</label>
                <select className="sige-input" value={form.taxpayer_type} onChange={(e) => setForm({ ...form, taxpayer_type: e.target.value })}>
                  <option value="ordinary">Ordinario</option>
                  <option value="special">Especial</option>
                  <option value="formal">Formal</option>
                </select>
              </div>
            </div>
            <div>
              <label className="sige-label">Actividad económica</label>
              <input className="sige-input" value={form.economic_activity} onChange={(e) => setForm({ ...form, economic_activity: e.target.value })} />
            </div>
            <div>
              <label className="sige-label">Dirección fiscal</label>
              <input className="sige-input" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="sige-label">Estado</label>
                <input className="sige-input" value={form.state} onChange={(e) => setForm({ ...form, state: e.target.value })} />
              </div>
              <div>
                <label className="sige-label">Ciudad</label>
                <input className="sige-input" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="sige-label">Teléfono</label>
                <input className="sige-input" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
              </div>
              <div>
                <label className="sige-label">Correo empresa</label>
                <input type="email" className="sige-input" value={form.company_email} onChange={(e) => setForm({ ...form, company_email: e.target.value })} />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="sige-label">Nombre admin</label>
                <input className="sige-input" value={form.admin_first_name} onChange={(e) => setForm({ ...form, admin_first_name: e.target.value })} />
              </div>
              <div>
                <label className="sige-label">Apellido admin</label>
                <input className="sige-input" value={form.admin_last_name} onChange={(e) => setForm({ ...form, admin_last_name: e.target.value })} />
              </div>
            </div>
            <div>
              <label className="sige-label">Email admin *</label>
              <input type="email" className="sige-input" value={form.admin_email} onChange={(e) => setForm({ ...form, admin_email: e.target.value })} required />
            </div>
            <div>
              <label className="sige-label">Contraseña *</label>
              <input type="password" className="sige-input" value={form.admin_password} onChange={(e) => setForm({ ...form, admin_password: e.target.value })} required />
            </div>
            <div>
              <label className="sige-label">Plan</label>
              <select className="sige-input" value={form.plan_id} onChange={(e) => setForm({ ...form, plan_id: e.target.value })}>
                <option value="">Sin plan</option>
                {plans.map((p) => (
                  <option key={String(p.id)} value={String(p.id)}>{String(p.name)}</option>
                ))}
              </select>
            </div>
            <button type="submit" className="sige-btn-primary">Crear cuenta</button>
          </form>
        )}
      
        {editingUser && (
          <form onSubmit={saveUser} className="sige-card p-5 space-y-3 max-w-lg mt-4">
            <h3 className="font-bold">Editar usuario</h3>
            <div>
              <label className="sige-label">Email</label>
              <input className="sige-input" value={userForm.email} onChange={(e) => setUserForm({ ...userForm, email: e.target.value })} required />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="sige-label">Nombre</label>
                <input className="sige-input" value={userForm.first_name} onChange={(e) => setUserForm({ ...userForm, first_name: e.target.value })} />
              </div>
              <div>
                <label className="sige-label">Apellido</label>
                <input className="sige-input" value={userForm.last_name} onChange={(e) => setUserForm({ ...userForm, last_name: e.target.value })} />
              </div>
            </div>
            <div>
              <label className="sige-label">Nueva contraseña (dejar vacío para no cambiar)</label>
              <input type="password" className="sige-input" value={userForm.password} onChange={(e) => setUserForm({ ...userForm, password: e.target.value })} placeholder="••••••••" />
            </div>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={userForm.is_active} onChange={(e) => setUserForm({ ...userForm, is_active: e.target.checked })} />
              Activo
            </label>
            <div className="flex gap-2">
              <button type="submit" className="sige-btn-primary">Guardar</button>
              <button type="button" className="sige-btn-ghost" onClick={() => setEditingUser(null)}>Cancelar</button>
            </div>
          </form>
        )}

        {editingCompany && (
          <form onSubmit={saveCompany} className="sige-card p-5 space-y-3 max-w-lg mt-4">
            <h3 className="font-bold">Editar empresa</h3>
            <div>
              <label className="sige-label">Razón social</label>
              <input className="sige-input" value={companyForm.legal_name} onChange={(e) => setCompanyForm({ ...companyForm, legal_name: e.target.value })} required />
            </div>
            <div>
              <label className="sige-label">Nombre comercial</label>
              <input className="sige-input" value={companyForm.trade_name} onChange={(e) => setCompanyForm({ ...companyForm, trade_name: e.target.value })} />
            </div>
            <div>
              <label className="sige-label">RIF</label>
              <input className="sige-input" value={companyForm.tax_id} onChange={(e) => setCompanyForm({ ...companyForm, tax_id: e.target.value })} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="sige-label">Teléfono</label>
                <input className="sige-input" value={companyForm.phone} onChange={(e) => setCompanyForm({ ...companyForm, phone: e.target.value })} />
              </div>
              <div>
                <label className="sige-label">Email</label>
                <input type="email" className="sige-input" value={companyForm.email} onChange={(e) => setCompanyForm({ ...companyForm, email: e.target.value })} />
              </div>
            </div>
            <div>
              <label className="sige-label">Dirección</label>
              <input className="sige-input" value={companyForm.address} onChange={(e) => setCompanyForm({ ...companyForm, address: e.target.value })} />
            </div>
            <div className="flex gap-2">
              <button type="submit" className="sige-btn-primary">Guardar</button>
              <button type="button" className="sige-btn-ghost" onClick={() => setEditingCompany(null)}>Cancelar</button>
            </div>
          </form>
        )}
</div>
    </div>
  );
}
