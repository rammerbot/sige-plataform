"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { Alert } from "@/components/ui/Alert";
import { useAuth } from "@/context/AuthContext";
import {
  fetchSuppliers,
  fetchWarehouses,
  fetchProducts,
  fetchBranches,
  registerPurchaseInvoice,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

type Line = {
  key: string;
  product: string;
  sku: string;
  name: string;
  quantity: string;
  unit_cost: string;
  tax_rate: string;
};

const today = () => new Date().toISOString().slice(0, 10);

export default function NewPurchaseInvoicePage() {
  const { companyId, branchId } = useAuth();
  const router = useRouter();

  const [suppliers, setSuppliers] = useState<Record<string, unknown>[]>([]);
  const [warehouses, setWarehouses] = useState<Record<string, unknown>[]>([]);
  const [branches, setBranches] = useState<Record<string, unknown>[]>([]);
  const [products, setProducts] = useState<Record<string, unknown>[]>([]);

  const [supplier, setSupplier] = useState("");
  const [warehouse, setWarehouse] = useState("");
  const [branch, setBranch] = useState("");
  const [number, setNumber] = useState("");
  const [controlNumber, setControlNumber] = useState("");
  const [issueDate, setIssueDate] = useState(today());
  const [dueDate, setDueDate] = useState("");
  const [currency, setCurrency] = useState("USD");
  const [paymentStatus, setPaymentStatus] = useState<"credit" | "cash" | "pending">("credit");
  const [notes, setNotes] = useState("");
  const [lines, setLines] = useState<Line[]>([]);
  const [productId, setProductId] = useState("");
  const [qty, setQty] = useState("1");
  const [cost, setCost] = useState("");
  const [taxRate, setTaxRate] = useState("16");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!companyId) return;
    Promise.all([
      fetchSuppliers(),
      fetchWarehouses(branchId ? { branch: branchId } : undefined),
      fetchProducts(),
      fetchBranches(companyId),
    ])
      .then(([s, w, p, b]) => {
        setSuppliers((s as Record<string, unknown>[]) || []);
        const wh = (w as Record<string, unknown>[]) || [];
        setWarehouses(wh);
        setProducts((p as Record<string, unknown>[]) || []);
        setBranches((b as Record<string, unknown>[]) || []);
        if ((s as Record<string, unknown>[])[0])
          setSupplier(String((s as Record<string, unknown>[])[0].id));
        if (wh[0]) setWarehouse(String(wh[0].id));
        if (branchId) setBranch(branchId);
        else if ((b as Record<string, unknown>[])[0])
          setBranch(String((b as Record<string, unknown>[])[0].id));
      })
      .catch(async (e) => setError(getErrorMessage(e)));
  }, [companyId, branchId]);

  const onSelectProduct = (id: string) => {
    setProductId(id);
    const p = products.find((x) => String(x.id) === id);
    if (p) {
      if (p.cost != null) setCost(String(p.cost));
      if (p.tax_rate != null) setTaxRate(String(p.tax_rate));
    }
  };

  const addLine = () => {
    const p = products.find((x) => String(x.id) === productId);
    if (!p || !(parseFloat(qty) > 0)) {
      swal.toast("Selecciona producto y cantidad válida", "warning");
      return;
    }
    setLines((prev) => [
      ...prev,
      {
        key: `${productId}-${Date.now()}`,
        product: String(p.id),
        sku: String(p.sku || ""),
        name: String(p.name || ""),
        quantity: qty,
        unit_cost: cost || "0",
        tax_rate: taxRate || "16",
      },
    ]);
    setProductId("");
    setQty("1");
    setCost("");
  };

  const removeLine = (key: string) =>
    setLines((prev) => prev.filter((l) => l.key !== key));

  const totals = useMemo(() => {
    let base = 0;
    let tax = 0;
    for (const l of lines) {
      const sub = (parseFloat(l.quantity) || 0) * (parseFloat(l.unit_cost) || 0);
      const t = sub * ((parseFloat(l.tax_rate) || 0) / 100);
      base += sub;
      tax += t;
    }
    return { base, tax, total: base + tax };
  }, [lines]);

  const onSubmit = async () => {
    if (!companyId) {
      await swal.error("Empresa", "Selecciona una empresa.");
      return;
    }
    if (!supplier || !warehouse || !number.trim()) {
      await swal.error("Datos", "Proveedor, almacén y N° factura son obligatorios.");
      return;
    }
    if (lines.length === 0) {
      await swal.error("Líneas", "Agrega al menos un producto.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await registerPurchaseInvoice({
        supplier_id: supplier,
        warehouse_id: warehouse,
        branch_id: branch || undefined,
        number: number.trim(),
        control_number: controlNumber.trim(),
        issue_date: issueDate,
        due_date: dueDate || undefined,
        currency,
        payment_status: paymentStatus,
        notes: notes.trim(),
        lines: lines.map((l) => ({
          product_id: l.product,
          quantity: l.quantity,
          unit_cost: l.unit_cost,
          tax_rate: l.tax_rate,
          description: l.name,
        })),
      });
      await swal.success(
        "Factura registrada",
        "Stock actualizado y cuenta por pagar generada (si aplica)."
      );
      router.push("/purchasing/invoices");
    } catch (e) {
      const msg = getErrorMessage(e);
      setError(msg);
      await swal.error("No se registró", msg);
    } finally {
      setBusy(false);
    }
  };

  const fmt = (n: number) =>
    n.toLocaleString("es-VE", { minimumFractionDigits: 2, maximumFractionDigits: 4 });

  return (
    <>
      <TopBar title="Registrar factura de compra" />
      <div className="sige-page max-w-4xl">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Factura de proveedor</h2>
            <p className="sige-muted mt-0.5">
              Al confirmar se crea recepción de stock, documento de compra y CxP.
            </p>
          </div>
        </div>

        {!companyId && (
          <Alert variant="warning">Selecciona una empresa en la barra superior.</Alert>
        )}
        {error && <Alert variant="error">{error}</Alert>}

        <div className="sige-card space-y-4 p-5">
          <h3 className="sige-section-title-accent">Cabecera</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <label className="block">
              <span className="sige-label">Proveedor *</span>
              <select
                className="sige-input font-semibold"
                value={supplier}
                onChange={(e) => setSupplier(e.target.value)}
              >
                <option value="">— Seleccionar —</option>
                {suppliers.map((s) => (
                  <option key={String(s.id)} value={String(s.id)}>
                    {String(s.legal_name || s.trade_name || s.code)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="sige-label">Sucursal</span>
              <select
                className="sige-input font-semibold"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
              >
                <option value="">— Del almacén —</option>
                {branches.map((b) => (
                  <option key={String(b.id)} value={String(b.id)}>
                    {String(b.name || b.code)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="sige-label">Almacén *</span>
              <select
                className="sige-input font-semibold"
                value={warehouse}
                onChange={(e) => setWarehouse(e.target.value)}
              >
                <option value="">— Seleccionar —</option>
                {warehouses.map((w) => (
                  <option key={String(w.id)} value={String(w.id)}>
                    {String(w.code || w.name)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="sige-label">N° factura *</span>
              <input
                className="sige-input font-semibold"
                value={number}
                onChange={(e) => setNumber(e.target.value)}
                placeholder="00012345"
              />
            </label>
            <label className="block">
              <span className="sige-label">N° control</span>
              <input
                className="sige-input font-semibold"
                value={controlNumber}
                onChange={(e) => setControlNumber(e.target.value)}
                placeholder="00-00000000"
              />
            </label>
            <label className="block">
              <span className="sige-label">Fecha emisión *</span>
              <input
                type="date"
                className="sige-input font-semibold"
                value={issueDate}
                onChange={(e) => setIssueDate(e.target.value)}
              />
            </label>
            <label className="block">
              <span className="sige-label">Vencimiento</span>
              <input
                type="date"
                className="sige-input font-semibold"
                value={dueDate}
                onChange={(e) => setDueDate(e.target.value)}
              />
            </label>
            <label className="block">
              <span className="sige-label">Moneda</span>
              <select
                className="sige-input font-semibold"
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
              >
                <option value="USD">USD</option>
                <option value="VES">VES</option>
              </select>
            </label>
            <label className="block">
              <span className="sige-label">Condición de pago</span>
              <select
                className="sige-input font-semibold"
                value={paymentStatus}
                onChange={(e) =>
                  setPaymentStatus(e.target.value as "credit" | "cash" | "pending")
                }
              >
                <option value="credit">Crédito (genera CxP)</option>
                <option value="pending">Pendiente (genera CxP)</option>
                <option value="cash">Contado (sin CxP abierta)</option>
              </select>
            </label>
            <label className="block sm:col-span-2">
              <span className="sige-label">Notas</span>
              <input
                className="sige-input"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </label>
          </div>
        </div>

        <div className="sige-card space-y-3 p-5">
          <h3 className="sige-section-title-accent">Líneas</h3>
          <div className="grid grid-cols-1 sm:grid-cols-12 gap-2 items-end">
            <label className="sm:col-span-5 block">
              <span className="sige-label">Producto</span>
              <select
                className="sige-input font-semibold"
                value={productId}
                onChange={(e) => onSelectProduct(e.target.value)}
              >
                <option value="">— Seleccionar —</option>
                {products.map((p) => (
                  <option key={String(p.id)} value={String(p.id)}>
                    {String(p.sku)} · {String(p.name)}
                  </option>
                ))}
              </select>
            </label>
            <label className="sm:col-span-2 block">
              <span className="sige-label">Cant.</span>
              <input
                className="sige-input font-semibold"
                value={qty}
                onChange={(e) => setQty(e.target.value)}
                inputMode="decimal"
              />
            </label>
            <label className="sm:col-span-2 block">
              <span className="sige-label">Costo</span>
              <input
                className="sige-input font-semibold"
                value={cost}
                onChange={(e) => setCost(e.target.value)}
                inputMode="decimal"
              />
            </label>
            <label className="sm:col-span-2 block">
              <span className="sige-label">IVA %</span>
              <input
                className="sige-input font-semibold"
                value={taxRate}
                onChange={(e) => setTaxRate(e.target.value)}
                inputMode="decimal"
              />
            </label>
            <div className="sm:col-span-1">
              <button type="button" className="sige-btn-primary w-full" onClick={addLine}>
                +
              </button>
            </div>
          </div>

          {lines.length === 0 ? (
            <p className="text-sm text-gray-500">Sin líneas. Agrega productos.</p>
          ) : (
            <div className="space-y-2">
              {lines.map((l) => {
                const sub = (parseFloat(l.quantity) || 0) * (parseFloat(l.unit_cost) || 0);
                const tax = sub * ((parseFloat(l.tax_rate) || 0) / 100);
                return (
                  <div
                    key={l.key}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border bg-gray-50 px-3 py-2 text-sm"
                  >
                    <div>
                      <span className="font-bold">{l.sku}</span> {l.name}
                      <div className="text-gray-600">
                        {l.quantity} × {l.unit_cost} · IVA {l.tax_rate}%
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="font-semibold">{fmt(sub + tax)}</span>
                      <button
                        type="button"
                        className="text-red-600 font-bold"
                        onClick={() => removeLine(l.key)}
                      >
                        Quitar
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          <div className="border-t pt-3 space-y-1 text-right">
            <div className="text-sm text-gray-600">
              Base imponible: <strong>{fmt(totals.base)}</strong>
            </div>
            <div className="text-sm text-gray-600">
              IVA: <strong>{fmt(totals.tax)}</strong>
            </div>
            <div className="text-lg font-bold text-[#EF7522]">
              Total: {currency} {fmt(totals.total)}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 justify-end">
          <Link href="/purchasing/invoices" className="sige-btn-ghost">
            Cancelar
          </Link>
          <button
            type="button"
            className="sige-btn-primary"
            disabled={busy || !companyId}
            onClick={onSubmit}
          >
            {busy ? "Registrando…" : "Confirmar factura"}
          </button>
        </div>
      </div>
    </>
  );
}
