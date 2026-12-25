"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  createCommissionRule,
  fetchCommissionEntries,
  fetchCommissionRules,
  fetchCommissionSummary,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function CommissionsPage() {
  const { companyId } = useAuth();
  const [rules, setRules] = useState<Record<string, unknown>[]>([]);
  const [entries, setEntries] = useState<Record<string, unknown>[]>([]);
  const [summary, setSummary] = useState<unknown>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [name, setName] = useState("");
  const [percent, setPercent] = useState("5");

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([
      fetchCommissionRules(),
      fetchCommissionEntries(),
      fetchCommissionSummary(),
    ])
      .then(([r, e, s]) => {
        setRules(r as Record<string, unknown>[]);
        setEntries(
          (e as Record<string, unknown>[]).map((x) => ({
            id: x.id,
            seller: x.seller_email || x.seller,
            base: x.base_amount,
            percent: x.percent,
            amount: x.amount,
            at: x.created_at,
          }))
        );
        setSummary(s);
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const onCreate = async () => {
    if (!name.trim() || !(parseFloat(percent) > 0)) {
      await swal.error("Nombre y % válidos requeridos");
      return;
    }
    setBusy(true);
    try {
      await createCommissionRule({
        name: name.trim(),
        percent,
        is_active: true,
      });
      await swal.toast("Regla creada", "success");
      setName("");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const summaryRows = (): Record<string, unknown>[] => {
    if (!summary) return [];
    if (Array.isArray(summary)) {
      return summary.map((x, i) => {
        const o = x as Record<string, unknown>;
        return {
          id: String(o.seller_id || o.seller || i),
          seller: o.seller_email || o.seller || o.seller_name || "—",
          total: o.total_amount || o.amount || o.total || "0",
          count: o.count || o.entries || "—",
        };
      });
    }
    if (typeof summary === "object") {
      const obj = summary as Record<string, unknown>;
      if (Array.isArray(obj.by_seller)) {
        return (obj.by_seller as Record<string, unknown>[]).map((o, i) => ({
          id: String(o.seller_id || i),
          seller: o.seller_email || o.seller || "—",
          total: o.total_amount || o.amount || "0",
          count: o.count || "—",
        }));
      }
      return [{ id: "1", seller: "Resumen", total: JSON.stringify(obj).slice(0, 80), count: "—" }];
    }
    return [];
  };

  return (
    <>
      <TopBar title="Comisiones" />
      <div className="p-6 space-y-6 max-w-4xl">
        <div className="sige-card p-5 space-y-3">
          <h2 className="sige-title text-base">Nueva regla de comisión</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="sm:col-span-2">
              <label className="sige-label">Nombre</label>
              <input
                className="sige-input font-semibold"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Ej. Vendedor mostrador 5%"
              />
            </div>
            <div>
              <label className="sige-label">Porcentaje %</label>
              <input
                type="number"
                className="sige-input font-bold"
                value={percent}
                onChange={(e) => setPercent(e.target.value)}
              />
            </div>
          </div>
          <button type="button" disabled={busy} onClick={onCreate} className="sige-btn-primary">
            Crear regla
          </button>
        </div>

        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <>
            <div>
              <h3 className="sige-title text-sm mb-2">Reglas</h3>
              <DataTable
                columns={[
                  { key: "name", label: "Nombre" },
                  { key: "percent", label: "%" },
                  { key: "is_active", label: "Activa" },
                ]}
                rows={rules.map((r) => ({
                  ...r,
                  is_active: r.is_active ? "Sí" : "No",
                }))}
                empty="Sin reglas"
              />
            </div>
            <div>
              <h3 className="sige-title text-sm mb-2">Resumen por vendedor</h3>
              <DataTable
                columns={[
                  { key: "seller", label: "Vendedor" },
                  { key: "total", label: "Total comisión" },
                  { key: "count", label: "Movimientos" },
                ]}
                rows={summaryRows()}
                empty="Sin datos de resumen"
              />
            </div>
            <div>
              <h3 className="sige-title text-sm mb-2">Movimientos recientes</h3>
              <DataTable
                columns={[
                  { key: "at", label: "Fecha" },
                  { key: "seller", label: "Vendedor" },
                  { key: "base", label: "Base" },
                  { key: "percent", label: "%" },
                  { key: "amount", label: "Comisión" },
                ]}
                rows={entries}
                empty="Sin movimientos"
              />
            </div>
          </>
        )}
      </div>
    </>
  );
}
