"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchStockAlerts, refreshStockAlerts, resolveStockAlert } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function StockAlertsPage() {
  const { companyId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [onlyOpen, setOnlyOpen] = useState(true);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    const params: Record<string, string> = {};
    if (onlyOpen) params.is_resolved = "false";
    fetchStockAlerts(params)
      .then((list) =>
        setRows(
          (list as Record<string, unknown>[]).map((a) => ({
            id: a.id,
            type: a.alert_type,
            sku: a.product_sku || "—",
            message: a.message || "—",
            resolved: a.is_resolved ? "Sí" : "No",
            created: a.created_at || "—",
          }))
        )
      )
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, onlyOpen]);

  const onRefresh = async () => {
    setBusy(true);
    try {
      const res = await refreshStockAlerts();
      await swal.toast(`Alertas nuevas: ${res.created ?? 0}`, "success");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onResolve = async (id: string) => {
    const ok = await swal.confirm("Resolver alerta", "Se marcará como resuelta.", "Resolver");
    if (!ok) return;
    setBusy(true);
    try {
      await resolveStockAlert(id);
      await swal.toast("Resuelta", "success");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Alertas de inventario" />
      <div className="p-6 space-y-4 max-w-4xl">
        <Link href="/inventory" className="text-sm font-semibold text-gray-500">← Existencias</Link>
        <div className="flex flex-wrap gap-3 items-center">
          <label className="text-sm font-semibold flex items-center gap-2">
            <input type="checkbox" checked={onlyOpen} onChange={(e) => setOnlyOpen(e.target.checked)} />
            Solo abiertas
          </label>
          <button type="button" disabled={busy} onClick={onRefresh} className="sige-btn-primary">
            Regenerar alertas
          </button>
          <button type="button" onClick={load} className="sige-btn-ghost">Actualizar</button>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? <LoadingState /> : (
          <DataTable
            columns={[
              { key: "type", label: "Tipo" },
              { key: "sku", label: "SKU" },
              { key: "message", label: "Mensaje" },
              { key: "resolved", label: "Resuelta" },
              { key: "created", label: "Creada" },
            ]}
            rows={rows}
            empty="Sin alertas"
            onRowClick={(r) => {
              if (String(r.resolved) === "No") onResolve(String(r.id));
            }}
          />
        )}
        <p className="text-xs font-medium text-gray-400">
          Clic en una alerta abierta para marcarla resuelta.
        </p>
      </div>
    </>
  );
}
