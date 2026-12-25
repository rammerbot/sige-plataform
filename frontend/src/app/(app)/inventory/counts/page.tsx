"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { createStockCount, fetchStockCounts, fetchWarehouses } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function StockCountsPage() {
  const { companyId, branchId } = useAuth();
  const router = useRouter();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [warehouses, setWarehouses] = useState<Record<string, unknown>[]>([]);
  const [warehouse, setWarehouse] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    fetchStockCounts()
      .then((list) =>
        setRows(
          (list as Record<string, unknown>[]).map((c) => ({
            id: c.id,
            number: c.number,
            status: c.status,
            warehouse: c.warehouse_code || c.warehouse,
            date: c.count_date || "—",
          }))
        )
      )
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (!companyId) return;
    fetchWarehouses(branchId ? { branch: branchId } : undefined).then((w) => {
      const list = w as Record<string, unknown>[];
      setWarehouses(list);
      if (list[0]) setWarehouse(String(list[0].id));
    });
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, branchId]);

  const onOpen = async () => {
    if (!warehouse) {
      await swal.error("Almacén requerido");
      return;
    }
    const ok = await swal.confirm(
      "Abrir conteo físico",
      "Se crearán líneas con el saldo sistema de todos los productos del almacén.",
      "Abrir"
    );
    if (!ok) return;
    setBusy(true);
    try {
      const today = new Date().toISOString().slice(0, 10);
      const session = await createStockCount({
        warehouse,
        count_date: today,
        notes: "Conteo desde UI",
      });
      await swal.toast(`Sesión ${session.number || ""} abierta`, "success");
      router.push(`/inventory/counts/${session.id}`);
    } catch (e) {
      await swal.error("No se abrió", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Conteo físico" />
      <div className="p-6 space-y-4 max-w-3xl">
        <Link href="/inventory" className="text-sm font-semibold text-gray-500">← Existencias</Link>
        <div className="sige-card p-5 flex flex-wrap gap-3 items-end">
          <div>
            <label className="sige-label">Almacén</label>
            <select className="sige-input font-semibold" value={warehouse} onChange={(e) => setWarehouse(e.target.value)}>
              {warehouses.map((w) => (
                <option key={String(w.id)} value={String(w.id)}>{String(w.code || w.name)}</option>
              ))}
            </select>
          </div>
          <button type="button" disabled={busy} onClick={onOpen} className="sige-btn-primary">
            {busy ? "…" : "Abrir sesión de conteo"}
          </button>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? <LoadingState /> : (
          <DataTable
            columns={[
              { key: "number", label: "Número" },
              { key: "warehouse", label: "Almacén" },
              { key: "status", label: "Estado" },
              { key: "date", label: "Fecha" },
            ]}
            rows={rows}
            empty="Sin conteos"
            onRowClick={(r) => router.push(`/inventory/counts/${r.id}`)}
          />
        )}
      </div>
    </>
  );
}
