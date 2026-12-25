"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchStockBalances } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";

export default function InventoryPage() {
  const { companyId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    fetchStockBalances()
      .then((list) => {
        setRows(
          (list as Record<string, unknown>[]).map((b) => ({
            sku:
              (b.product as { sku?: string })?.sku ||
              b.product_sku ||
              b.product ||
              "—",
            warehouse:
              (b.warehouse as { code?: string })?.code ||
              b.warehouse_code ||
              b.warehouse ||
              "—",
            on_hand: b.quantity_on_hand ?? b.on_hand ?? "—",
            reserved: b.quantity_reserved ?? b.reserved ?? "—",
            avg_cost: b.avg_cost ?? b.average_cost ?? "—",
          }))
        );
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  return (
    <>
      <TopBar title="Inventario · Existencias" />
      <div className="p-6 space-y-4">
        {!companyId && (
          <Alert variant="warning">Selecciona una empresa para ver existencias.</Alert>
        )}
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <DataTable
            columns={[
              { key: "sku", label: "Producto" },
              { key: "warehouse", label: "Almacén" },
              { key: "on_hand", label: "Físico" },
              { key: "reserved", label: "Reservado" },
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
