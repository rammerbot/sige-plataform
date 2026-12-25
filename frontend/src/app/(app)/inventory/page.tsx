"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchStockBalances, fetchWarehouses } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";

export default function InventoryPage() {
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
    fetchStockBalances(params)
      .then((list) => {
        setRows(
          (list as Record<string, unknown>[]).map((b) => ({
            sku: b.product_sku || "—",
            name: b.product_name || "—",
            warehouse: b.warehouse_code || "—",
            on_hand: b.quantity_on_hand ?? "—",
            reserved: b.quantity_reserved ?? "—",
            available: b.quantity_available ?? "—",
            avg_cost: b.avg_cost ?? "—",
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
      <TopBar title="Inventario · Existencias" />
      <div className="p-6 space-y-4">
        {!companyId && (
          <Alert variant="warning">Selecciona una empresa para ver existencias.</Alert>
        )}
        <div className="flex flex-wrap gap-2">
          <Link href="/inventory/kardex" className="sige-btn-ghost text-sm">Kardex</Link>
          <Link href="/inventory/transfers" className="sige-btn-ghost text-sm">Transferencias</Link>
          <Link href="/inventory/counts" className="sige-btn-ghost text-sm">Conteo físico</Link>
          <Link href="/inventory/alerts" className="sige-btn-ghost text-sm">Alertas</Link>
        </div>
        <div className="flex flex-wrap gap-3 items-center">
          <select
            className="sige-input !w-auto font-semibold"
            value={warehouse}
            onChange={(e) => setWarehouse(e.target.value)}
          >
            <option value="">Todos los almacenes</option>
            {warehouses.map((w) => (
              <option key={String(w.id)} value={String(w.id)}>
                {String(w.code || w.name)}
              </option>
            ))}
          </select>
          <button type="button" onClick={load} className="sige-btn-ghost">Actualizar</button>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <DataTable
            columns={[
              { key: "sku", label: "SKU" },
              { key: "name", label: "Producto" },
              { key: "warehouse", label: "Almacén" },
              { key: "on_hand", label: "Físico" },
              { key: "reserved", label: "Reservado" },
              { key: "available", label: "Disponible" },
              { key: "avg_cost", label: "Costo prom." },
            ]}
            rows={rows}
            empty={companyId ? "Sin saldos de inventario" : "Selecciona una empresa"}
          />
        )}
      </div>
    </>
  );
}
