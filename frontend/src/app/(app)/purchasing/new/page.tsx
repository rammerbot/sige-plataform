"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { TopBar } from "@/components/TopBar";
import { useAuth } from "@/context/AuthContext";
import {
  createPurchaseOrder,
  fetchProducts,
  fetchSuppliers,
  fetchWarehouses,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

type Line = { product: string; sku: string; name: string; quantity: string; unit_cost: string };

export default function NewPurchaseOrderPage() {
  const { companyId, branchId } = useAuth();
  const router = useRouter();
  const [suppliers, setSuppliers] = useState<Record<string, unknown>[]>([]);
  const [warehouses, setWarehouses] = useState<Record<string, unknown>[]>([]);
  const [products, setProducts] = useState<Record<string, unknown>[]>([]);
  const [supplier, setSupplier] = useState("");
  const [warehouse, setWarehouse] = useState("");
  const [notes, setNotes] = useState("");
  const [lines, setLines] = useState<Line[]>([]);
  const [productId, setProductId] = useState("");
  const [qty, setQty] = useState("1");
  const [cost, setCost] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!companyId) return;
    Promise.all([
      fetchSuppliers(),
      fetchWarehouses(branchId ? { branch: branchId } : undefined),
      fetchProducts(),
    ])
      .then(([s, w, p]) => {
        setSuppliers(s as Record<string, unknown>[]);
        const wh = w as Record<string, unknown>[];
        setWarehouses(wh);
        setProducts(p as Record<string, unknown>[]);
        if (s[0]) setSupplier(String((s as Record<string, unknown>[])[0].id));
        if (wh[0]) setWarehouse(String(wh[0].id));
      })
      .catch(async (e) => swal.error("Error", getErrorMessage(e)));
  }, [companyId, branchId]);

  const addLine = () => {
    const p = products.find((x) => String(x.id) === productId);
    if (!p || !(parseFloat(qty) > 0)) {
      swal.toast("Selecciona producto y cantidad", "warning");
      return;
    }
    setLines((prev) => [
      ...prev,
      {
        product: String(p.id),
        sku: String(p.sku || ""),
        name: String(p.name || ""),
        quantity: qty,
        unit_cost: cost || String(p.cost || p.sale_price || "0"),
      },
    ]);
    setProductId("");
    setQty("1");
    setCost("");
  };

  const onSubmit = async () => {
    if (!branchId) {
      await swal.error("Sucursal", "Selecciona sucursal en la barra superior.");
      return;
    }
    if (!supplier || !warehouse || !lines.length) {
      await swal.error("Incompleto", "Proveedor, almacén y al menos una línea.");
      return;
    }
    setBusy(true);
    try {
      const today = new Date().toISOString().slice(0, 10);
      const order = await createPurchaseOrder({
        branch: branchId,
        warehouse,
        supplier,
        order_date: today,
        currency: "USD",
        notes,
        lines: lines.map((l) => ({
          product: l.product,
          quantity: l.quantity,
          unit_cost: l.unit_cost,
        })),
      });
      await swal.success("Orden creada", `Nº ${order.number || ""}`);
      router.push(`/purchasing/${order.id}`);
    } catch (e) {
      await swal.error("No se creó la OC", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Nueva orden de compra" />
      <div className="p-6 max-w-3xl space-y-5">
        <div className="sige-card p-5 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="sige-label">Proveedor *</label>
              <select className="sige-input font-semibold" value={supplier} onChange={(e) => setSupplier(e.target.value)}>
                <option value="">—</option>
                {suppliers.map((s) => (
                  <option key={String(s.id)} value={String(s.id)}>
                    {String(s.code)} · {String(s.legal_name || s.trade_name)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="sige-label">Almacén destino *</label>
              <select className="sige-input font-semibold" value={warehouse} onChange={(e) => setWarehouse(e.target.value)}>
                <option value="">—</option>
                {warehouses.map((w) => (
                  <option key={String(w.id)} value={String(w.id)}>
                    {String(w.code || w.name)}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label className="sige-label">Notas</label>
            <input className="sige-input" value={notes} onChange={(e) => setNotes(e.target.value)} />
          </div>
        </div>

        <div className="sige-card p-5 space-y-3">
          <h2 className="sige-title text-base">Líneas</h2>
          <div className="flex flex-wrap gap-2 items-end">
            <div className="flex-1 min-w-[12rem]">
              <label className="sige-label">Producto</label>
              <select className="sige-input" value={productId} onChange={(e) => setProductId(e.target.value)}>
                <option value="">—</option>
                {products.map((p) => (
                  <option key={String(p.id)} value={String(p.id)}>
                    {String(p.sku)} · {String(p.name)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="sige-label">Cant.</label>
              <input type="number" className="sige-input w-24 font-bold" value={qty} onChange={(e) => setQty(e.target.value)} />
            </div>
            <div>
              <label className="sige-label">Costo unit.</label>
              <input type="number" className="sige-input w-28 font-bold" value={cost} onChange={(e) => setCost(e.target.value)} placeholder="0" />
            </div>
            <button type="button" onClick={addLine} className="sige-btn-ghost">
              Agregar
            </button>
          </div>
          <ul className="divide-y divide-gray-100">
            {lines.map((l, i) => (
              <li key={i} className="py-2 flex justify-between text-sm font-medium">
                <span>
                  {l.sku} · {l.name} × {l.quantity} @ {l.unit_cost}
                </span>
                <button
                  type="button"
                  className="text-red-500 font-bold text-xs"
                  onClick={() => setLines((prev) => prev.filter((_, j) => j !== i))}
                >
                  Quitar
                </button>
              </li>
            ))}
            {!lines.length && (
              <li className="py-6 text-center text-sm text-gray-400 font-medium">Sin líneas</li>
            )}
          </ul>
        </div>

        <button type="button" disabled={busy} onClick={onSubmit} className="sige-btn-primary w-full !py-3">
          {busy ? "Guardando…" : "Crear orden de compra"}
        </button>
      </div>
    </>
  );
}
