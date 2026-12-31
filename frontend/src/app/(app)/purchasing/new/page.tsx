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
      <div className="sige-page max-w-4xl">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Nueva orden de compra</h2>
            <p className="sige-muted mt-0.5">
              Proveedor, almacén y líneas. La OC queda en borrador hasta aprobarla.
            </p>
          </div>
        </div>

        <section className="sige-form-section">
          <h3 className="sige-section-title-accent">Cabecera</h3>
          <div className="sige-form-grid">
            <label className="block">
              <span className="sige-label">Proveedor</span>
              <select
                className="sige-input font-semibold"
                value={supplier}
                onChange={(e) => setSupplier(e.target.value)}
              >
                <option value="">—</option>
                {suppliers.map((s) => (
                  <option key={String(s.id)} value={String(s.id)}>
                    {String(s.legal_name || s.name || s.code || s.id)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="sige-label">Almacén destino</span>
              <select
                className="sige-input font-semibold"
                value={warehouse}
                onChange={(e) => setWarehouse(e.target.value)}
              >
                <option value="">—</option>
                {warehouses.map((w) => (
                  <option key={String(w.id)} value={String(w.id)}>
                    {String(w.code || w.name || w.id)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block sm:col-span-2">
              <span className="sige-label">Notas</span>
              <input
                className="sige-input"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Opcional"
              />
            </label>
          </div>
        </section>

        <section className="sige-form-section">
          <h3 className="sige-section-title-accent">Líneas</h3>
          <div className="flex flex-wrap gap-2 items-end">
            <label className="block flex-1 min-w-[12rem]">
              <span className="sige-label">Producto</span>
              <select
                className="sige-input font-semibold"
                value={productId}
                onChange={(e) => {
                  setProductId(e.target.value);
                  const p = products.find((x) => String(x.id) === e.target.value);
                  if (p) setCost(String(p.cost || p.sale_price || "0"));
                }}
              >
                <option value="">—</option>
                {products.map((p) => (
                  <option key={String(p.id)} value={String(p.id)}>
                    {String(p.sku || "")} · {String(p.name || "")}
                  </option>
                ))}
              </select>
            </label>
            <label className="block w-24">
              <span className="sige-label">Cant.</span>
              <input
                className="sige-input font-semibold"
                type="number"
                min="0.001"
                step="any"
                value={qty}
                onChange={(e) => setQty(e.target.value)}
              />
            </label>
            <label className="block w-28">
              <span className="sige-label">Costo</span>
              <input
                className="sige-input font-semibold"
                type="number"
                min="0"
                step="any"
                value={cost}
                onChange={(e) => setCost(e.target.value)}
              />
            </label>
            <button type="button" onClick={addLine} className="sige-btn-ghost">
              Agregar
            </button>
          </div>

          <div className="sige-table-wrap mt-3">
            <ul className="divide-y divide-gray-100">
              {lines.map((l, i) => (
                <li
                  key={i}
                  className="flex items-center justify-between gap-3 px-4 py-3 text-sm font-medium hover:bg-orange-50/40"
                >
                  <span>
                    <span className="text-gray-400 font-bold">{l.sku}</span> · {l.name} × {l.quantity} @{" "}
                    {l.unit_cost}
                  </span>
                  <button
                    type="button"
                    className="text-xs font-bold text-red-500 hover:text-red-700"
                    onClick={() => setLines((prev) => prev.filter((_, j) => j !== i))}
                  >
                    Quitar
                  </button>
                </li>
              ))}
              {!lines.length && (
                <li className="py-8 text-center text-sm font-medium text-gray-400">
                  Sin líneas — agrega productos arriba
                </li>
              )}
            </ul>
          </div>

          <div className="sige-form-actions">
            <button
              type="button"
              disabled={busy}
              onClick={onSubmit}
              className="sige-btn-primary !py-3 min-w-[12rem]"
            >
              {busy ? "Guardando…" : "Crear orden de compra"}
            </button>
          </div>
        </section>
      </div>
    </>
  );
}
