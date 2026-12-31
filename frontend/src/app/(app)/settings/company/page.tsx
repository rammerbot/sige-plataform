"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  fetchCompanyProfile,
  updateCompanyProfile,
  fetchCompanySettings,
  updateCompanySettings,
  fetchMe,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

type PlanInfo = {
  code?: string | null;
  name?: string | null;
  status?: string | null;
  plan_id?: string | null;
  flags?: Record<string, boolean>;
  limits?: Record<string, number>;
};

type ProfileForm = {
  trade_name: string;
  legal_name: string;
  tax_id: string;
  phone: string;
  email: string;
  address: string;
  city: string;
  state: string;
  municipality: string;
  functional_currency: string;
};

const emptyProfile = (): ProfileForm => ({
  trade_name: "",
  legal_name: "",
  tax_id: "",
  phone: "",
  email: "",
  address: "",
  city: "",
  state: "",
  municipality: "",
  functional_currency: "VES",
});

/**
 * Política de identidad (fuente de verdad = modelo Company):
 * - Tenant (owner/settings): puede actualizar trade_name, legal_name, tax_id, contacto y dirección
 *   vía PATCH /companies/{id}/profile/
 * - Platform admin: misma data + imprenta digital / series (panel /platform)
 * - No hay segundo formulario divergente: un solo modelo Company + CompanySettings
 */
export default function CompanySettingsPage() {
  const { companyId } = useAuth();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busyProfile, setBusyProfile] = useState(false);
  const [busyOps, setBusyOps] = useState(false);

  const [plan, setPlan] = useState<PlanInfo | null>(null);
  const [profile, setProfile] = useState<ProfileForm>(emptyProfile());

  const [allowNeg, setAllowNeg] = useState(false);
  const [costMethod, setCostMethod] = useState("weighted_average");
  const [reqCustomer, setReqCustomer] = useState(false);
  const [reqCash, setReqCash] = useState(false);
  const [maxDisc, setMaxDisc] = useState("20");
  const [fiscal, setFiscal] = useState(false);
  const [taxRate, setTaxRate] = useState("16");

  const canFiscal = Boolean(plan?.flags?.fiscal_invoicing);
  const canDigital = Boolean(plan?.flags?.digital_emission);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([
      fetchCompanyProfile(companyId),
      fetchCompanySettings(companyId),
      fetchMe().catch(() => null),
    ])
      .then(([prof, s, me]) => {
        setProfile({
          trade_name: String(prof.trade_name || ""),
          legal_name: String(prof.legal_name || ""),
          tax_id: String(prof.tax_id || ""),
          phone: String(prof.phone || ""),
          email: String(prof.email || ""),
          address: String(prof.address || ""),
          city: String(prof.city || ""),
          state: String(prof.state || ""),
          municipality: String(prof.municipality || ""),
          functional_currency: String(prof.functional_currency || "VES"),
        });
        setAllowNeg(!!s.allow_negative_stock);
        setCostMethod(String(s.cost_method || "weighted_average"));
        setReqCustomer(!!s.require_customer_on_sale);
        setReqCash(!!s.require_cash_session_on_sale);
        setMaxDisc(String(s.max_line_discount_percent ?? "20"));
        setFiscal(!!s.fiscal_enabled);
        setTaxRate(String(s.default_tax_rate ?? "16"));
        const p = me && (me as { plan?: PlanInfo }).plan;
        setPlan(p || { code: null, name: null, flags: {}, limits: {} });
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const onSaveProfile = async () => {
    if (!companyId) return;
    if (!profile.legal_name.trim()) {
      await swal.error("Datos", "La razón social es obligatoria.");
      return;
    }
    setBusyProfile(true);
    try {
      await updateCompanyProfile(companyId, {
        trade_name: profile.trade_name.trim(),
        legal_name: profile.legal_name.trim(),
        tax_id: profile.tax_id.trim(),
        phone: profile.phone.trim(),
        email: profile.email.trim(),
        address: profile.address.trim(),
        city: profile.city.trim(),
        state: profile.state.trim(),
        municipality: profile.municipality.trim(),
        functional_currency: profile.functional_currency.trim() || "VES",
      });
      await swal.success("Datos de empresa guardados");
      load();
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    } finally {
      setBusyProfile(false);
    }
  };

  const onSaveOps = async () => {
    if (!companyId) return;
    setBusyOps(true);
    try {
      await updateCompanySettings(companyId, {
        allow_negative_stock: allowNeg,
        cost_method: costMethod,
        require_customer_on_sale: reqCustomer,
        require_cash_session_on_sale: reqCash,
        max_line_discount_percent: maxDisc,
        default_tax_rate: taxRate,
        fiscal_enabled: canFiscal ? fiscal : false,
      });
      await swal.success("Configuración de operación guardada");
      load();
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    } finally {
      setBusyOps(false);
    }
  };

  const setP = (key: keyof ProfileForm, value: string) =>
    setProfile((prev) => ({ ...prev, [key]: value }));

  return (
    <>
      <TopBar title="Empresa" />
      <div className="sige-page max-w-3xl space-y-6">
        {!companyId && (
          <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
            Selecciona una empresa en el cintillo para editar su configuración.
          </div>
        )}

        {plan && (
          <div
            className={`rounded-xl border px-4 py-3 text-sm ${
              plan.code || plan.name
                ? canFiscal
                  ? "border-sky-200 bg-sky-50 text-sky-900"
                  : "border-amber-200 bg-amber-50 text-amber-950"
                : "border-slate-200 bg-slate-50 text-slate-800"
            }`}
          >
            <p className="font-bold">
              Plan actual: {plan.name || plan.code || "Sin plan asignado (límites seguros)"}
              {plan.status ? (
                <span className="ml-2 text-xs font-medium opacity-70">({plan.status})</span>
              ) : null}
            </p>
            <p className="mt-1 text-xs leading-relaxed opacity-90">
              {!(plan.code || plan.name) ? (
                <>
                  Sin suscripción activa. El administrador asigna el plan en{" "}
                  <strong>/platform → Suscripciones</strong>.
                </>
              ) : canFiscal ? (
                <>
                  Facturación fiscal habilitada
                  {canDigital ? " · Emisión digital disponible" : " · Sin emisión digital"}.
                </>
              ) : (
                <>Plan sin facturación fiscal: solo ticket. Profesional habilita FACT y digital.</>
              )}
            </p>
            {plan.limits && (plan.code || plan.name) && (
              <p className="mt-2 text-[11px] font-medium opacity-80">
                Límites: {plan.limits.max_companies ?? "—"} emp. · {plan.limits.max_branches ?? "—"} suc. ·{" "}
                {plan.limits.max_warehouses ?? "—"} alm. · {plan.limits.max_users ?? "—"} usr.
              </p>
            )}
          </div>
        )}

        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          companyId && (
            <>
              <section className="bg-white rounded-xl border shadow-md p-5 space-y-4">
                <div>
                  <h2 className="text-base font-bold text-[#20272B]">Identidad comercial y fiscal</h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Fuente única: modelo Company. Nombre comercial → cintillo/POS; razón social + RIF →
                    facturas. La imprenta digital y rangos de control se configuran en el panel de
                    plataforma.
                  </p>
                </div>
                <div className="grid sm:grid-cols-2 gap-3">
                  <label className="block sm:col-span-2">
                    <span className="sige-label">Nombre comercial (cintillo / POS)</span>
                    <input className="sige-input" value={profile.trade_name} onChange={(e) => setP("trade_name", e.target.value)} />
                  </label>
                  <label className="block sm:col-span-2">
                    <span className="sige-label">Razón social (facturas) *</span>
                    <input className="sige-input" value={profile.legal_name} onChange={(e) => setP("legal_name", e.target.value)} />
                  </label>
                  <label className="block">
                    <span className="sige-label">RIF</span>
                    <input className="sige-input" value={profile.tax_id} onChange={(e) => setP("tax_id", e.target.value)} />
                  </label>
                  <label className="block">
                    <span className="sige-label">Moneda funcional</span>
                    <input className="sige-input" value={profile.functional_currency} onChange={(e) => setP("functional_currency", e.target.value)} />
                  </label>
                  <label className="block">
                    <span className="sige-label">Teléfono</span>
                    <input className="sige-input" value={profile.phone} onChange={(e) => setP("phone", e.target.value)} />
                  </label>
                  <label className="block">
                    <span className="sige-label">Email</span>
                    <input className="sige-input" type="email" value={profile.email} onChange={(e) => setP("email", e.target.value)} />
                  </label>
                  <label className="block sm:col-span-2">
                    <span className="sige-label">Dirección fiscal</span>
                    <input className="sige-input" value={profile.address} onChange={(e) => setP("address", e.target.value)} />
                  </label>
                  <label className="block">
                    <span className="sige-label">Ciudad</span>
                    <input className="sige-input" value={profile.city} onChange={(e) => setP("city", e.target.value)} />
                  </label>
                  <label className="block">
                    <span className="sige-label">Estado</span>
                    <input className="sige-input" value={profile.state} onChange={(e) => setP("state", e.target.value)} />
                  </label>
                </div>
                <div className="flex justify-end">
                  <button type="button" className="sige-btn-primary" disabled={busyProfile} onClick={onSaveProfile}>
                    {busyProfile ? "Guardando…" : "Guardar identidad"}
                  </button>
                </div>
              </section>

              <section className="bg-white rounded-xl border shadow-md p-5 space-y-4">
                <div>
                  <h2 className="text-base font-bold text-[#20272B]">Operación y ventas</h2>
                  <p className="text-xs text-slate-500 mt-0.5">Inventario, caja e IVA (CompanySettings).</p>
                </div>
                <label className="flex items-center gap-2 text-sm font-semibold">
                  <input type="checkbox" checked={allowNeg} onChange={(e) => setAllowNeg(e.target.checked)} />
                  Permitir stock negativo
                </label>
                <label className="block">
                  <span className="sige-label">Método de costeo</span>
                  <select className="sige-input font-semibold" value={costMethod} onChange={(e) => setCostMethod(e.target.value)}>
                    <option value="weighted_average">Promedio ponderado</option>
                    <option value="fifo">FIFO</option>
                  </select>
                </label>
                <label className="flex items-center gap-2 text-sm font-semibold">
                  <input type="checkbox" checked={reqCustomer} onChange={(e) => setReqCustomer(e.target.checked)} />
                  Exigir cliente en toda venta
                </label>
                <label className="flex items-center gap-2 text-sm font-semibold">
                  <input type="checkbox" checked={reqCash} onChange={(e) => setReqCash(e.target.checked)} />
                  Exigir sesión de caja abierta
                </label>
                <label className="block">
                  <span className="sige-label">Descuento máximo por línea (%)</span>
                  <input className="sige-input font-semibold" value={maxDisc} onChange={(e) => setMaxDisc(e.target.value)} />
                </label>
                <label className="block">
                  <span className="sige-label">IVA por defecto (%)</span>
                  <input className="sige-input font-semibold" value={taxRate} onChange={(e) => setTaxRate(e.target.value)} />
                </label>
                <label className={`flex items-start gap-2 text-sm font-semibold ${!canFiscal ? "opacity-60" : ""}`}>
                  <input
                    type="checkbox"
                    className="mt-1"
                    checked={canFiscal ? fiscal : false}
                    disabled={!canFiscal}
                    onChange={(e) => setFiscal(e.target.checked)}
                  />
                  <span>
                    Preferir facturación fiscal en ventas
                    {!canFiscal && (
                      <span className="block text-xs font-normal text-amber-800 mt-0.5">
                        No disponible en su plan. Incluido a partir de Profesional.
                      </span>
                    )}
                  </span>
                </label>
                <div className="flex justify-end pt-1">
                  <button type="button" className="sige-btn-primary" disabled={busyOps} onClick={onSaveOps}>
                    {busyOps ? "Guardando…" : "Guardar operación"}
                  </button>
                </div>
              </section>
            </>
          )
        )}
      </div>
    </>
  );
}
