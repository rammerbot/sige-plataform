"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchCompanySettings, updateCompanySettings } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function CompanySettingsPage() {
  const { companyId } = useAuth();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [allowNeg, setAllowNeg] = useState(false);
  const [costMethod, setCostMethod] = useState("weighted_average");
  const [reqCustomer, setReqCustomer] = useState(false);
  const [reqCash, setReqCash] = useState(false);
  const [maxDisc, setMaxDisc] = useState("20");
  const [fiscal, setFiscal] = useState(false);
  const [taxRate, setTaxRate] = useState("16");

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    fetchCompanySettings(companyId)
      .then((s) => {
        setAllowNeg(!!s.allow_negative_stock);
        setCostMethod(String(s.cost_method || "weighted_average"));
        setReqCustomer(!!s.require_customer_on_sale);
        setReqCash(!!s.require_cash_session_on_sale);
        setMaxDisc(String(s.max_line_discount_percent ?? "20"));
        setFiscal(!!s.fiscal_enabled);
        setTaxRate(String(s.default_tax_rate ?? "16"));
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const onSave = async () => {
    if (!companyId) return;
    setBusy(true);
    try {
      await updateCompanySettings(companyId, {
        allow_negative_stock: allowNeg,
        cost_method: costMethod,
        require_customer_on_sale: reqCustomer,
        require_cash_session_on_sale: reqCash,
        max_line_discount_percent: maxDisc,
        fiscal_enabled: fiscal,
        default_tax_rate: taxRate,
      });
      await swal.toast("Configuración guardada", "success");
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Configuración de empresa" />
      <div className="p-6 max-w-xl space-y-4">
        {!companyId && (
          <div className="text-sm font-medium text-amber-700">Selecciona una empresa en el header.</div>
        )}
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <div className="sige-card p-5 space-y-4">
            <h2 className="sige-title text-base">Parámetros operativos</h2>
            <label className="flex items-center gap-2 text-sm font-semibold">
              <input type="checkbox" checked={allowNeg} onChange={(e) => setAllowNeg(e.target.checked)} />
              Permitir stock negativo
            </label>
            <div>
              <label className="sige-label">Método de costeo</label>
              <select className="sige-input font-semibold" value={costMethod} onChange={(e) => setCostMethod(e.target.value)}>
                <option value="weighted_average">Promedio ponderado</option>
                <option value="fifo">FIFO</option>
              </select>
            </div>
            <label className="flex items-center gap-2 text-sm font-semibold">
              <input type="checkbox" checked={reqCustomer} onChange={(e) => setReqCustomer(e.target.checked)} />
              Exigir cliente en venta
            </label>
            <label className="flex items-center gap-2 text-sm font-semibold">
              <input type="checkbox" checked={reqCash} onChange={(e) => setReqCash(e.target.checked)} />
              Exigir sesión de caja abierta en venta
            </label>
            <div>
              <label className="sige-label">Descuento máx. % por línea</label>
              <input type="number" className="sige-input font-bold" value={maxDisc} onChange={(e) => setMaxDisc(e.target.value)} />
            </div>
            <label className="flex items-center gap-2 text-sm font-semibold">
              <input type="checkbox" checked={fiscal} onChange={(e) => setFiscal(e.target.checked)} />
              Facturación fiscal activa
            </label>
            <div>
              <label className="sige-label">IVA por defecto %</label>
              <input type="number" className="sige-input font-bold" value={taxRate} onChange={(e) => setTaxRate(e.target.value)} />
            </div>
            <button type="button" disabled={busy || !companyId} onClick={onSave} className="sige-btn-primary">
              Guardar
            </button>
          </div>
        )}
      </div>
    </>
  );
}
