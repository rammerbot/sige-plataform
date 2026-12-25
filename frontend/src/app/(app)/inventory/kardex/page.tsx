"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchStockMovements, fetchWarehouses } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";

export default function KardexPage() {
  const { companyId, branchId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [warehouses, setWarehouses] = useState<Record<string, unknown>[]>([]);
  const [warehouse, setWarehouse] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!companyId) return;
    fetchWarehouses(branchId ? { branch: branchId } : undefined)
      .then((w) => setWarehouses(w as Record<string, unknown>[]))
      .catch(() => setWarehouses([]));
  }, [companyId, branchId]);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    const params: Record<string, string> = {};
    if (warehouse) params.warehouse = warehouse;
    fetchStockMovements(params)
      .then((list) => {
        setRows(
          (list as Record<string, unknown>[]).map((m) => ({
            date: m.movement_date || m.created_at || "—",
            sku: m.product_sku || "—",
            warehouse: m.warehouse_code || "—",
            direction: m.direction || "—",
            qty: m.quantity ?? "—",
            cost: m.unit_cost ?? "—",
            before: m.balance_before ?? "—",
            after: m.balance_after ?? "—",
            reason: m.reason || "—",
          }))
        );
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, warehouse]);

  return (
    <>
      <TopBar title="Kardex · Movimientos" />
      <div className="p-6 space-y-4">
        <Link href="/inventory" className="text-sm font-semibold text-gray-500">← Existencias</Link>
        <div className="flex gap-3">
          <select className="sige-input !w-auto font-semibold" value={warehouse} onChange={(e) => setWarehouse(e.target.value)}>
            <option value="">Todos los almacenes</option>
            {warehouses.map((w) => (
              <option key={String(w.id)} value={String(w.id)}>{String(w.code || w.name)}</option>
            ))}
          </select>
          <button type="button" onClick={load} className="sige-btn-ghost">Actualizar</button>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? <LoadingState /> : (
          <DataTable
            columns={[
              { key: "date", label: "Fecha" },
              { key: "sku", label: "SKU" },
              { key: "warehouse", label: "Almacén" },
              { key: "direction", label: "Dir." },
              { key: "qty", label: "Cant." },
              { key: "cost", label: "Costo" },
              { key: "before", label: "Antes" },
              { key: "after", label: "Después" },
              { key: "reason", label: "Motivo" },
            ]}
            rows={rows}
            empty="Sin movimientos"
          />
        )}
      </div>
    </>
  );
}
