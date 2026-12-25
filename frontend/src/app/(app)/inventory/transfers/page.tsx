"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  createStockTransfer,
  fetchProducts,
  fetchStockTransfers,
  fetchWarehouses,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

type Line = { product: string; sku: string; quantity: string };

export default function TransfersPage() {
  const { companyId, branchId } = useAuth();
  const router = useRouter();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [warehouses, setWarehouses] = useState<Record<string, unknown>[]>([]);
  const [products, setProducts] = useState<Record<string, unknown>[]>([]);
  const [fromWh, setFromWh] = useState("");
  const [toWh, setToWh] = useState("");
  const [productId, setProductId] = useState("");
  const [qty, setQty] = useState("1");
  const [lines, setLines] = useState<Line[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    fetchStockTransfers()
      .then((list) =>
        setRows(
          (list as Record<string, unknown>[]).map((t) => ({
            id: t.id,
            number: t.number,
            status: t.status,
            from: t.warehouse_from,
            to: t.warehouse_to,
            date: t.transfer_date || "—",
          }))
        )
      )
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (!companyId) return;
    Promise.all([
      fetchWarehouses(branchId ? { branch: branchId } : undefined),
      fetchProducts(),
    ]).then(([w, p]) => {
      const wh = w as Record<string, unknown>[];
      setWarehouses(wh);
      setProducts(p as Record<string, unknown>[]);
      if (wh[0]) setFromWh(String(wh[0].id));
      if (wh[1]) setToWh(String(wh[1].id));
      else if (wh[0]) setToWh(String(wh[0].id));
    });
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, branchId]);

  const addLine = () => {
    const p = products.find((x) => String(x.id) === productId);
    if (!p || !(parseFloat(qty) > 0)) {
      swal.toast("Producto y cantidad requeridos", "warning");
      return;
    }
    setLines((prev) => [
      ...prev,
      { product: String(p.id), sku: String(p.sku || ""), quantity: qty },
    ]);
    setProductId("");
    setQty("1");
  };

  const onCreate = async () => {
    if (!fromWh || !toWh || fromWh === toWh) {
      await swal.error("Almacenes", "Origen y destino deben ser distintos.");
      return;
    }
    if (!lines.length) {
      await swal.error("Sin líneas", "Agrega al menos un producto.");
      return;
    }
    setBusy(true);
    try {
      const today = new Date().toISOString().slice(0, 10);
      const tr = await createStockTransfer({
        warehouse_from: fromWh,
        warehouse_to: toWh,
        transfer_date: today,
        lines: lines.map((l) => ({ product: l.product, quantity: l.quantity })),
      });
      await swal.success("Transferencia creada", String(tr.number || tr.id));
      setLines([]);
      load();
      router.push(`/inventory/transfers/${tr.id}`);
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Transferencias entre almacenes" />
      <div className="p-6 space-y-5 max-w-4xl">
        <Link href="/inventory" className="text-sm font-semibold text-gray-500">← Existencias</Link>

        <div className="sige-card p-5 space-y-3">
          <h2 className="sige-title text-base">Nueva transferencia</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="sige-label">Origen *</label>
              <select className="sige-input font-semibold" value={fromWh} onChange={(e) => setFromWh(e.target.value)}>
                {warehouses.map((w) => (
                  <option key={String(w.id)} value={String(w.id)}>{String(w.code || w.name)}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="sige-label">Destino *</label>
              <select className="sige-input font-semibold" value={toWh} onChange={(e) => setToWh(e.target.value)}>
                {warehouses.map((w) => (
                  <option key={String(w.id)} value={String(w.id)}>{String(w.code || w.name)}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="flex flex-wrap gap-2 items-end">
            <div className="flex-1 min-w-[12rem]">
              <label className="sige-label">Producto</label>
              <select className="sige-input" value={productId} onChange={(e) => setProductId(e.target.value)}>
                <option value="">—</option>
                {products.map((p) => (
                  <option key={String(p.id)} value={String(p.id)}>{String(p.sku)} · {String(p.name)}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="sige-label">Cant.</label>
              <input type="number" className="sige-input w-24 font-bold" value={qty} onChange={(e) => setQty(e.target.value)} />
            </div>
            <button type="button" onClick={addLine} className="sige-btn-ghost">Agregar</button>
          </div>
          <ul className="text-sm divide-y divide-gray-100">
            {lines.map((l, i) => (
              <li key={i} className="py-2 flex justify-between font-medium">
                <span>{l.sku} × {l.quantity}</span>
                <button type="button" className="text-xs font-bold text-red-500" onClick={() => setLines((prev) => prev.filter((_, j) => j !== i))}>Quitar</button>
              </li>
            ))}
          </ul>
          <button type="button" disabled={busy} onClick={onCreate} className="sige-btn-primary">
            {busy ? "…" : "Crear transferencia"}
          </button>
        </div>

        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? <LoadingState /> : (
          <DataTable
            columns={[
              { key: "number", label: "Número" },
              { key: "status", label: "Estado" },
              { key: "from", label: "Origen" },
              { key: "to", label: "Destino" },
              { key: "date", label: "Fecha" },
            ]}
            rows={rows}
            empty="Sin transferencias"
            onRowClick={(r) => router.push(`/inventory/transfers/${r.id}`)}
          />
        )}
      </div>
    </>
  );
}
