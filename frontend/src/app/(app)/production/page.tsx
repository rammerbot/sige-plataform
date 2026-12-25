"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  completeProductionOrder,
  createBOM,
  createProductionOrder,
  fetchBOMs,
  fetchProducts,
  fetchProductionOrders,
  fetchWarehouses,
  releaseProductionOrder,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function ProductionPage() {
  const { companyId, branchId } = useAuth();
  const [boms, setBoms] = useState<Record<string, unknown>[]>([]);
  const [orders, setOrders] = useState<Record<string, unknown>[]>([]);
  const [products, setProducts] = useState<Record<string, unknown>[]>([]);
  const [warehouses, setWarehouses] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // BOM form
  const [bomProduct, setBomProduct] = useState("");
  const [bomCode, setBomCode] = useState("");
  const [bomName, setBomName] = useState("");
  const [compProduct, setCompProduct] = useState("");
  const [compQty, setCompQty] = useState("1");

  // Order form
  const [orderBom, setOrderBom] = useState("");
  const [orderWh, setOrderWh] = useState("");
  const [orderQty, setOrderQty] = useState("1");

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([
      fetchBOMs(),
      fetchProductionOrders(),
      fetchProducts(),
      fetchWarehouses(branchId ? { branch: branchId } : undefined),
    ])
      .then(([b, o, p, w]) => {
        setBoms(b as Record<string, unknown>[]);
        setOrders(
          (o as Record<string, unknown>[]).map((x) => ({
            id: x.id,
            number: x.number,
            bom: x.bom_code || x.bom,
            qty: x.quantity,
            status: x.status,
            warehouse: x.warehouse,
          }))
        );
        const prods = p as Record<string, unknown>[];
        setProducts(prods);
        if (!bomProduct && prods[0]) setBomProduct(String(prods[0].id));
        if (!compProduct && prods[1]) setCompProduct(String(prods[1].id));
        else if (!compProduct && prods[0]) setCompProduct(String(prods[0].id));
        const wh = w as Record<string, unknown>[];
        setWarehouses(wh);
        if (!orderWh && wh[0]) setOrderWh(String(wh[0].id));
        if (!orderBom && (b as Record<string, unknown>[])[0]) {
          setOrderBom(String((b as Record<string, unknown>[])[0].id));
        }
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, branchId]);

  const onCreateBom = async () => {
    if (!bomProduct || !bomCode || !compProduct) {
      await swal.error("Producto terminado, código y componente son requeridos");
      return;
    }
    setBusy(true);
    try {
      await createBOM({
        product: bomProduct,
        code: bomCode.trim(),
        name: bomName.trim() || bomCode.trim(),
        output_quantity: "1",
        is_default: true,
        lines: [{ component: compProduct, quantity: compQty }],
      });
      await swal.toast("BOM creada", "success");
      setBomCode("");
      setBomName("");
      load();
    } catch (e) {
      await swal.error("Error BOM", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onCreateOrder = async () => {
    if (!orderBom || !orderWh || !(parseFloat(orderQty) > 0)) {
      await swal.error("BOM, almacén y cantidad requeridos");
      return;
    }
    setBusy(true);
    try {
      const today = new Date().toISOString().slice(0, 10);
      await createProductionOrder({
        bom: orderBom,
        warehouse: orderWh,
        quantity: orderQty,
        planned_date: today,
      });
      await swal.toast("Orden de producción creada", "success");
      load();
    } catch (e) {
      await swal.error("Error OP", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onRelease = async (id: string) => {
    setBusy(true);
    try {
      await releaseProductionOrder(id);
      await swal.toast("Liberada", "success");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onComplete = async (id: string) => {
    const ok = await swal.confirm(
      "Completar producción",
      "Descontará componentes e ingresará producto terminado al inventario.",
      "Completar"
    );
    if (!ok) return;
    setBusy(true);
    try {
      await completeProductionOrder(id);
      await swal.success("Producción completada");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Producción" />
      <div className="p-6 space-y-6 max-w-5xl">
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="sige-card p-5 space-y-3">
                <h2 className="sige-title text-base">Nueva lista de materiales (BOM)</h2>
                <div>
                  <label className="sige-label">Producto terminado</label>
                  <select className="sige-input font-semibold" value={bomProduct} onChange={(e) => setBomProduct(e.target.value)}>
                    {products.map((p) => (
                      <option key={String(p.id)} value={String(p.id)}>
                        {String(p.sku)} · {String(p.name)}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="sige-label">Código BOM</label>
                    <input className="sige-input font-bold" value={bomCode} onChange={(e) => setBomCode(e.target.value)} />
                  </div>
                  <div>
                    <label className="sige-label">Nombre</label>
                    <input className="sige-input" value={bomName} onChange={(e) => setBomName(e.target.value)} />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="sige-label">Componente</label>
                    <select className="sige-input" value={compProduct} onChange={(e) => setCompProduct(e.target.value)}>
                      {products.map((p) => (
                        <option key={String(p.id)} value={String(p.id)}>
                          {String(p.sku)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="sige-label">Cant. componente</label>
                    <input type="number" className="sige-input font-bold" value={compQty} onChange={(e) => setCompQty(e.target.value)} />
                  </div>
                </div>
                <button type="button" disabled={busy} onClick={onCreateBom} className="sige-btn-primary">
                  Crear BOM
                </button>
              </div>

              <div className="sige-card p-5 space-y-3">
                <h2 className="sige-title text-base">Nueva orden de producción</h2>
                <div>
                  <label className="sige-label">BOM</label>
                  <select className="sige-input font-semibold" value={orderBom} onChange={(e) => setOrderBom(e.target.value)}>
                    <option value="">—</option>
                    {boms.map((b) => (
                      <option key={String(b.id)} value={String(b.id)}>
                        {String(b.code)} · {String(b.name)}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="sige-label">Almacén</label>
                  <select className="sige-input font-semibold" value={orderWh} onChange={(e) => setOrderWh(e.target.value)}>
                    {warehouses.map((w) => (
                      <option key={String(w.id)} value={String(w.id)}>
                        {String(w.code || w.name)}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="sige-label">Cantidad a producir</label>
                  <input type="number" className="sige-input font-bold" value={orderQty} onChange={(e) => setOrderQty(e.target.value)} />
                </div>
                <button type="button" disabled={busy} onClick={onCreateOrder} className="sige-btn-dark">
                  Crear orden
                </button>
              </div>
            </div>

            <div>
              <h3 className="sige-title text-sm mb-2">BOMs</h3>
              <DataTable
                columns={[
                  { key: "code", label: "Código" },
                  { key: "name", label: "Nombre" },
                  { key: "product_sku", label: "SKU PT" },
                  { key: "output_quantity", label: "Salida" },
                ]}
                rows={boms as Record<string, unknown>[]}
                empty="Sin listas de materiales"
              />
            </div>

            <div>
              <h3 className="sige-title text-sm mb-2">Órdenes de producción</h3>
              <DataTable
                columns={[
                  { key: "number", label: "Número" },
                  { key: "bom", label: "BOM" },
                  { key: "qty", label: "Cant." },
                  { key: "status", label: "Estado" },
                ]}
                rows={orders}
                empty="Sin órdenes"
                onRowClick={async (row) => {
                  const st = String(row.status);
                  if (st === "draft") await onRelease(String(row.id));
                  else if (st === "released" || st === "in_progress") await onComplete(String(row.id));
                  else await swal.info("Estado", `Orden en estado ${st}`);
                }}
              />
              <p className="text-xs font-medium text-gray-400 mt-2">
                Clic en borrador → liberar · clic en liberada → completar (mueve inventario).
              </p>
            </div>
          </>
        )}
      </div>
    </>
  );
}
