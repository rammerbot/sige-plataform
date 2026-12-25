"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  createCampaign,
  createCoupon,
  fetchCampaigns,
  fetchCoupons,
  validateCoupon,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function MarketingPage() {
  const { companyId } = useAuth();
  const [campaigns, setCampaigns] = useState<Record<string, unknown>[]>([]);
  const [coupons, setCoupons] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [cCode, setCCode] = useState("");
  const [cName, setCName] = useState("");
  const [couponCode, setCouponCode] = useState("");
  const [couponValue, setCouponValue] = useState("10");
  const [couponType, setCouponType] = useState("percent");
  const [campaignId, setCampaignId] = useState("");
  const [validateCode, setValidateCode] = useState("");

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([fetchCampaigns(), fetchCoupons()])
      .then(([camps, coups]) => {
        setCampaigns(camps as Record<string, unknown>[]);
        setCoupons(coups as Record<string, unknown>[]);
        if (!campaignId && camps[0]) setCampaignId(String((camps[0] as Record<string, unknown>).id));
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const onCampaign = async () => {
    if (!cCode.trim() || !cName.trim()) {
      await swal.error("Código y nombre requeridos");
      return;
    }
    setBusy(true);
    try {
      await createCampaign({
        code: cCode.trim().toUpperCase(),
        name: cName.trim(),
        status: "active",
      });
      await swal.toast("Campaña creada", "success");
      setCCode("");
      setCName("");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onCoupon = async () => {
    if (!couponCode.trim()) {
      await swal.error("Código de cupón requerido");
      return;
    }
    setBusy(true);
    try {
      await createCoupon({
        code: couponCode.trim().toUpperCase(),
        discount_type: couponType,
        value: couponValue,
        campaign: campaignId || null,
        max_uses: 100,
      });
      await swal.toast("Cupón creado", "success");
      setCouponCode("");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onValidate = async () => {
    if (!validateCode.trim()) return;
    setBusy(true);
    try {
      const res = await validateCoupon(validateCode.trim());
      await swal.success("Validación", JSON.stringify(res));
    } catch (e) {
      await swal.error("Cupón inválido", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Marketing" />
      <div className="p-6 space-y-6 max-w-5xl">
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="sige-card p-5 space-y-3">
                <h2 className="sige-title text-base">Nueva campaña</h2>
                <input
                  className="sige-input font-bold uppercase"
                  placeholder="Código"
                  value={cCode}
                  onChange={(e) => setCCode(e.target.value)}
                />
                <input
                  className="sige-input font-semibold"
                  placeholder="Nombre"
                  value={cName}
                  onChange={(e) => setCName(e.target.value)}
                />
                <button type="button" disabled={busy} onClick={onCampaign} className="sige-btn-primary">
                  Crear campaña
                </button>
              </div>
              <div className="sige-card p-5 space-y-3">
                <h2 className="sige-title text-base">Nuevo cupón</h2>
                <select
                  className="sige-input font-semibold"
                  value={campaignId}
                  onChange={(e) => setCampaignId(e.target.value)}
                >
                  <option value="">Sin campaña</option>
                  {campaigns.map((c) => (
                    <option key={String(c.id)} value={String(c.id)}>
                      {String(c.code)} · {String(c.name)}
                    </option>
                  ))}
                </select>
                <input
                  className="sige-input font-bold uppercase"
                  placeholder="Código cupón"
                  value={couponCode}
                  onChange={(e) => setCouponCode(e.target.value)}
                />
                <div className="grid grid-cols-2 gap-2">
                  <select
                    className="sige-input"
                    value={couponType}
                    onChange={(e) => setCouponType(e.target.value)}
                  >
                    <option value="percent">Porcentaje</option>
                    <option value="fixed">Monto fijo</option>
                  </select>
                  <input
                    type="number"
                    className="sige-input font-bold"
                    value={couponValue}
                    onChange={(e) => setCouponValue(e.target.value)}
                  />
                </div>
                <button type="button" disabled={busy} onClick={onCoupon} className="sige-btn-dark">
                  Crear cupón
                </button>
              </div>
            </div>

            <div className="sige-card p-4 flex flex-wrap gap-2 items-end">
              <div className="flex-1 min-w-[160px]">
                <label className="sige-label">Validar cupón</label>
                <input
                  className="sige-input font-bold uppercase"
                  value={validateCode}
                  onChange={(e) => setValidateCode(e.target.value)}
                />
              </div>
              <button type="button" disabled={busy} onClick={onValidate} className="sige-btn-ghost">
                Validar
              </button>
            </div>

            <div>
              <h3 className="sige-title text-sm mb-2">Campañas</h3>
              <DataTable
                columns={[
                  { key: "code", label: "Código" },
                  { key: "name", label: "Nombre" },
                  { key: "status", label: "Estado" },
                ]}
                rows={campaigns}
                empty="Sin campañas"
              />
            </div>
            <div>
              <h3 className="sige-title text-sm mb-2">Cupones</h3>
              <DataTable
                columns={[
                  { key: "code", label: "Código" },
                  { key: "discount_type", label: "Tipo" },
                  { key: "value", label: "Valor" },
                  { key: "used_count", label: "Usos" },
                  { key: "is_active", label: "Activo" },
                ]}
                rows={coupons.map((c) => ({
                  ...c,
                  is_active: c.is_active ? "Sí" : "No",
                }))}
                empty="Sin cupones"
              />
            </div>
          </>
        )}
      </div>
    </>
  );
}
