"use client";

/**
 * POS Nativo – listo para producción (Bloque A punto 9)
 * - Lectura de código de barras (pistola USB + Enter)
 * - Multiplicador: 3*CODIGO
 * - Atajos: F2 barcode, F3 pago exacto, F4 cobrar, Esc limpiar, Del última línea
 * - Pagos mixtos, residual, vuelto
 * - Control de stock duro
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { Alert } from "@/components/ui/Alert";
import { useAuth } from "@/context/AuthContext";
import { usePlanFlags } from "@/hooks/usePlanFlags";
import {
  confirmSale,
  openFiscalDocumentPdf,
  createSale,
  fetchOpenCashSessions,
  fetchPaymentMethods,
  fetchProducts,
  fetchStockBalances,
  fetchCustomers,
  fetchWarehouses,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

type CartLine = {
  id: string;
  productId: string;
  name: string;
  sku: string;
  qty: number;
  unitPrice: number;
  discountPercent: number;
  taxRate: number;
};

type PaymentLine = {
  methodId: string;
  methodName: string;
  currency: string;
  amount: number;
  isCash?: boolean;
};

type ProductRow = Record<string, unknown>;

function money(n: number) {
  return (Math.round(n * 100) / 100).toFixed(2);
}

/** Precio de lista (neto en ficha) → precio final con IVA */
function netPrice(p: ProductRow): number {
  return Number(p.sale_price ?? p.price ?? p.effective_sale_price ?? 0);
}
function taxRateOf(p: ProductRow): number {
  return Number(p.tax_rate ?? p.tax_percent ?? 16);
}
function priceFinal(p: ProductRow): number {
  const net = netPrice(p);
  const rate = taxRateOf(p);
  return net * (1 + rate / 100);
}
function ivaOfNet(net: number, rate: number): number {
  return net * (rate / 100);
}

export default function POSPage() {
  const { companyId, branchId } = useAuth() as {
    companyId?: string;
    branchId?: string;
  };

  const [cart, setCart] = useState<CartLine[]>([]);
  const [barcode, setBarcode] = useState("");
  const [search, setSearch] = useState("");
  const [customerName, setCustomerName] = useState("Consumidor Final");
  const [payments, setPayments] = useState<PaymentLine[]>([]);
  const [status, setStatus] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [methods, setMethods] = useState<ProductRow[]>([]);
  const [products, setProducts] = useState<ProductRow[]>([]);
  const [cashSessionId, setCashSessionId] = useState<string | null>(null);
  const [cashSessionLabel, setCashSessionLabel] = useState("");
  const [stockByProduct, setStockByProduct] = useState<Record<string, number>>({});
  const [inventoriableIds, setInventoriableIds] = useState<Record<string, boolean>>({});
  const [warehouseId, setWarehouseId] = useState<string | null>(null);
  const [customerId, setCustomerId] = useState<string | null>(null);
  const { flags: planFlags, name: planName } = usePlanFlags();
  const canFiscal = planFlags.fiscal_invoicing;
  const canDigital = planFlags.digital_emission;
  /** final = consumidor final (default); personalizada = factura con datos del cliente */
  const [invoiceMode, setInvoiceMode] = useState<"final" | "personalizada">("final");
  useEffect(() => {
    if (!canFiscal && invoiceMode === "personalizada") setInvoiceMode("final");
  }, [canFiscal, invoiceMode]);
  const [payMethodId, setPayMethodId] = useState("");
  const [payAmount, setPayAmount] = useState("");
  const [lastFiscalDoc, setLastFiscalDoc] = useState<{
    id: string; number: string; control_number?: string; is_fiscal?: boolean; document_type?: string;
  } | null>(null);
  const [lastChange, setLastChange] = useState<number | null>(null);

  const barcodeRef = useRef<HTMLInputElement>(null);
  const payAmountRef = useRef<HTMLInputElement>(null);
  // Detecta pistola: ráfaga de teclas < 50ms entre sí
  const lastKeyTs = useRef(0);
  const scannerBuffer = useRef("");

  const getAvailable = useCallback(
    (productId: string): number => {
      if (productId in stockByProduct) {
        return Math.max(0, stockByProduct[productId] ?? 0);
      }
      if (inventoriableIds[productId]) return 0;
      if (productId in inventoriableIds && inventoriableIds[productId] === false) {
        return Number.POSITIVE_INFINITY;
      }
      return 0;
    },
    [stockByProduct, inventoriableIds]
  );

  const reloadStock = useCallback((forceWarehouseId?: string | null) => {
    const whFilter = forceWarehouseId ?? warehouseId;
    const balParams: Record<string, string> = {};
    if (whFilter) balParams.warehouse = whFilter;
    return Promise.all([fetchProducts(), fetchStockBalances(balParams)])
      .then(([prods, balances]) => {
        const list = prods as ProductRow[];
        setProducts(list);
        const inv: Record<string, boolean> = {};
        for (const p of list) {
          const id = String(p.id || "");
          if (!id) continue;
          if (p.track_inventory === false) inv[id] = false;
          else if (
            p.product_type === "service" ||
            p.product_type === "non_inventoriable"
          )
            inv[id] = false;
          else inv[id] = true;
        }
        setInventoriableIds(inv);
        const map: Record<string, number> = {};
        for (const [id, tracks] of Object.entries(inv)) {
          if (tracks) map[id] = 0;
        }
        for (const b of balances as ProductRow[]) {
          // Si el balance trae warehouse y filtramos, respetar el almacén de venta
          if (whFilter) {
            const bw =
              typeof b.warehouse === "object" && b.warehouse
                ? String((b.warehouse as ProductRow).id || "")
                : String(b.warehouse || "");
            if (bw && bw !== whFilter) continue;
          }
          const pid =
            typeof b.product === "object" && b.product
              ? String((b.product as ProductRow).id || "")
              : String(b.product || "");
          if (!pid) continue;
          const qty = Number(b.quantity_on_hand ?? b.quantity_available ?? b.quantity ?? 0);
          map[pid] = (map[pid] || 0) + (Number.isFinite(qty) ? qty : 0);
        }
        setStockByProduct(map);
      })
      .catch(() => {});
  }, [warehouseId]);

  useEffect(() => {
    barcodeRef.current?.focus();
  }, []);

  useEffect(() => {
    if (!companyId) return;
    fetchPaymentMethods()
      .then((m) => {
        const list = m as ProductRow[];
        setMethods(list);
        if (list[0]?.id) setPayMethodId(String(list[0].id));
      })
      .catch(() => {});
    fetchCustomers()
      .then((list) => {
        const arr = list as ProductRow[];
        if (arr[0]?.id) {
          setCustomerId(String(arr[0].id));
          const label =
            String(arr[0].display_name || arr[0].full_name || arr[0].legal_name || arr[0].code || "");
          if (label) setCustomerName(label);
        }
      })
      .catch(() => {});
    fetchWarehouses()
      .then((list) => {
        const arr = list as ProductRow[];
        // Preferir almacén por defecto de la sucursal
        const preferred =
          arr.find((w) => w.is_default) ||
          arr.find((w) => w.allows_sales !== false) ||
          arr[0];
        if (preferred?.id) {
          const wid = String(preferred.id);
          setWarehouseId(wid);
          reloadStock(wid);
        } else {
          reloadStock();
        }
      })
      .catch(() => {
        reloadStock();
      });
    fetchOpenCashSessions()
      .then((sessions) => {
        const list = sessions as ProductRow[];
        if (list[0]?.id) {
          setCashSessionId(String(list[0].id));
          const reg = list[0].cash_register;
          const regName =
            typeof reg === "object" && reg
              ? String((reg as ProductRow).name || (reg as ProductRow).code || "")
              : "";
          setCashSessionLabel(regName || String(list[0].number || "Sesión abierta"));
        }
      })
      .catch(() => {});
  }, [companyId, reloadStock]);

  const lineTotal = (l: CartLine) => {
    const gross = l.qty * l.unitPrice * (1 - (l.discountPercent || 0) / 100);
    return gross * (1 + (l.taxRate || 0) / 100);
  };

  const subtotal = useMemo(
    () => cart.reduce((a, l) => a + l.qty * l.unitPrice * (1 - l.discountPercent / 100), 0),
    [cart]
  );
  const taxTotal = useMemo(
    () =>
      cart.reduce((a, l) => {
        const base = l.qty * l.unitPrice * (1 - l.discountPercent / 100);
        return a + base * (l.taxRate / 100);
      }, 0),
    [cart]
  );
  const total = useMemo(() => subtotal + taxTotal, [subtotal, taxTotal]);
  const paid = useMemo(() => payments.reduce((a, p) => a + p.amount, 0), [payments]);
  const due = useMemo(() => Math.max(0, total - paid), [total, paid]);
  const change = useMemo(() => Math.max(0, paid - total), [paid, total]);

  const isCashMethod = (m: ProductRow) => {
    const code = String(m.code || m.name || "").toUpperCase();
    return code.includes("CASH") || code.includes("EFECT") || code.includes("CASH");
  };

  const addProductToCart = useCallback(
    (p: ProductRow, qtyToAdd = 1) => {
      const productId = String(p.id);
      const name = String(p.name || p.sku || "");
      const sku = String(p.sku || p.barcode || "");
      const unitPrice = Number(p.sale_price ?? p.price ?? p.effective_sale_price ?? 0);
      const taxRate = Number(p.tax_rate ?? p.tax_percent ?? 16);
      const available = getAvailable(productId);

      if (Number.isFinite(available) && available <= 0) {
        setError(`Sin stock disponible para ${sku || name}`);
        setStatus("");
        return false;
      }

      let added = false;
      setCart((prev) => {
        const existing = prev.find((l) => l.productId === productId);
        const nextQty = existing ? existing.qty + qtyToAdd : qtyToAdd;
        if (Number.isFinite(available) && nextQty > available) {
          setError(
            `No puede agregar más. Máximo disponible para ${sku || name}: ${available}`
          );
          setStatus("");
          // Si hay cupo parcial, completar hasta el máximo
          if (existing && existing.qty < available) {
            added = true;
            setError(`Cantidad ajustada al máximo disponible: ${available}`);
            return prev.map((l) =>
              l.productId === productId ? { ...l, qty: available } : l
            );
          }
          return prev;
        }
        setError(null);
        added = true;
        if (existing) {
          return prev.map((l) =>
            l.productId === productId ? { ...l, qty: l.qty + qtyToAdd } : l
          );
        }
        return [
          ...prev,
          {
            id: crypto.randomUUID(),
            productId,
            name,
            sku,
            qty: qtyToAdd,
            unitPrice,
            discountPercent: 0,
            taxRate,
          },
        ];
      });
      if (added) setStatus(`+ ${sku || name} ×${qtyToAdd}`);
      return true;
    },
    [getAvailable]
  );

  /** Parsea "3*CODE" o solo código */
  const parseBarcodeInput = (raw: string): { qty: number; code: string } => {
    const s = raw.trim();
    const m = s.match(/^(\d+)\s*[\*xX]\s*(.+)$/);
    if (m) return { qty: Math.max(1, parseInt(m[1], 10)), code: m[2].trim() };
    return { qty: 1, code: s };
  };

  const resolveProduct = useCallback(
    (code: string): ProductRow | null => {
      const c = code.trim().toLowerCase();
      if (!c) return null;
      const found =
        products.find(
          (x) =>
            String(x.barcode || "").toLowerCase() === c ||
            String(x.sku || "").toLowerCase() === c
        ) ||
        products.find(
          (x) =>
            String(x.barcode || "").toLowerCase().includes(c) ||
            String(x.sku || "").toLowerCase().includes(c)
        );
      return found || null;
    },
    [products]
  );

  const submitBarcode = useCallback(async () => {
    const raw = barcode.trim();
    if (!raw) return;
    const { qty, code } = parseBarcodeInput(raw);

    let p = resolveProduct(code);
    if (!p) {
      // Fallback API search
      try {
        const list = (await fetchProducts({ search: code })) as ProductRow[];
        p =
          list.find(
            (x) =>
              String(x.barcode || "").toLowerCase() === code.toLowerCase() ||
              String(x.sku || "").toLowerCase() === code.toLowerCase()
          ) || list[0] || null;
      } catch {
        p = null;
      }
    }
    if (!p) {
      setStatus(`Producto no encontrado: ${code}`);
      setBarcode("");
      barcodeRef.current?.focus();
      return;
    }
    addProductToCart(p, qty);
    setBarcode("");
    barcodeRef.current?.focus();
  }, [barcode, resolveProduct, addProductToCart]);

  const searchResults = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (q.length < 2) return [];
    return products
      .filter((p) => {
        const blob = `${p.name || ""} ${p.sku || ""} ${p.barcode || ""}`.toLowerCase();
        return blob.includes(q);
      })
      .slice(0, 8);
  }, [search, products]);

  const addPayment = useCallback(
    (amountOverride?: number) => {
      const amount = amountOverride ?? Number(payAmount);
      if (!payMethodId || !(amount > 0)) {
        setError("Indique método y monto de pago");
        return;
      }
      const method = methods.find((m) => String(m.id) === payMethodId);
      setPayments((prev) => [
        ...prev,
        {
          methodId: payMethodId,
          methodName: String(method?.name || method?.code || "Pago"),
          currency: String(method?.currency || "VES"),
          amount,
          isCash: method ? isCashMethod(method) : false,
        },
      ]);
      setPayAmount("");
      setError(null);
      barcodeRef.current?.focus();
    },
    [payAmount, payMethodId, methods]
  );

  /** Pago exacto del residual con el método seleccionado */
  const payExact = useCallback(() => {
    if (due <= 0.001) {
      setError("No hay saldo pendiente");
      return;
    }
    addPayment(Number(due.toFixed(2)));
  }, [due, addPayment]);

  const clearSale = useCallback(() => {
    setCart([]);
    setPayments([]);
    setError(null);
    setStatus("");
    setLastChange(null);
    setPayAmount("");
    setBarcode("");
    barcodeRef.current?.focus();
  }, []);

  const removeLastLine = useCallback(() => {
    setCart((prev) => prev.slice(0, -1));
  }, []);

  // Atajos globales
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      const typing =
        tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";

      if (e.key === "F2") {
        e.preventDefault();
        barcodeRef.current?.focus();
        barcodeRef.current?.select();
        return;
      }
      if (e.key === "F3") {
        e.preventDefault();
        payExact();
        return;
      }
      if (e.key === "F4") {
        e.preventDefault();
        document.getElementById("pos-checkout-btn")?.click();
        return;
      }
      if (e.key === "Escape") {
        e.preventDefault();
        clearSale();
        return;
      }
      if (e.key === "Delete" && !typing) {
        e.preventDefault();
        removeLastLine();
        return;
      }
      // Enter en campo de monto de pago
      if (e.key === "Enter" && e.target === payAmountRef.current) {
        e.preventDefault();
        addPayment();
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [payExact, clearSale, removeLastLine, addPayment]);

  const checkout = async () => {
    if (cart.length === 0) {
      setError("Agregue productos al carrito");
      return;
    }

    // Stock final
    const shortages: string[] = [];
    for (const line of cart) {
      const available = getAvailable(line.productId);
      if (Number.isFinite(available) && line.qty > available) {
        shortages.push(
          `${line.sku || line.name}: solicitado ${line.qty}, disponible ${available}`
        );
      }
    }
    if (shortages.length) {
      setError("Stock insuficiente:\n" + shortages.join("\n"));
      return;
    }

    if (due > 0.01 && payments.length === 0) {
      setError("Registre al menos un pago, o use F3 para pago exacto");
      return;
    }
    // Crédito: due > 0 permitido solo si hay cliente
    if (due > 0.01 && !customerId) {
      setError("Para dejar saldo a crédito identifique al cliente");
      return;
    }
    if (invoiceMode === "personalizada" && !canFiscal) {
      setError(
        "Su plan no incluye facturación fiscal. Use comprobante (consumidor final) o actualice a Profesional."
      );
      return;
    }
    // Factura personalizada exige cliente identificado
    if (invoiceMode === "personalizada" && !customerId) {
      setError(
        "Factura personalizada: seleccione un cliente con RIF/cédula antes de cobrar"
      );
      return;
    }

    if (!warehouseId) {
      setError("No hay almacén seleccionado. Configure un almacén para la sucursal.");
      return;
    }
    if (!cashSessionId) {
      setError("Debe abrir una caja antes de vender en el POS.");
      return;
    }
    setBusy(true);
    setError(null);
    setStatus("Procesando venta…");
    setLastChange(null);

    try {
      const payload: Record<string, unknown> = {
        branch: branchId || undefined,
        currency: "USD",
        notes: customerName ? `Cliente: ${customerName}` : "",
        lines: cart.map((l) => ({
          product: l.productId,
          quantity: String(l.qty),
          unit_price: String(l.unitPrice),
          discount_percent: String(l.discountPercent || 0),
          tax_rate: String(l.taxRate || 0),
        })),
      };
      payload.warehouse = warehouseId;
      if (customerId) payload.customer = customerId;
      if (cashSessionId) payload.cash_session = cashSessionId;

      const sale = (await createSale(payload)) as { id: string; number?: string };

      // Pagos: si hay vuelto en efectivo, el backend recibe amount cobrado;
      // change_amount se informa en el pago de efectivo
      const paymentPayload = payments.map((p) => {
        const base: Record<string, unknown> = {
          payment_method: p.methodId,
          amount: p.amount,
          currency: p.currency,
        };
        // Vuelto solo en el último pago en efectivo si paid > total
        if (p.isCash && change > 0.001) {
          base.change_amount = Number(change.toFixed(2));
        }
        return base;
      });

      // Si no hay pagos y due≈0 no debería pasar; si crédito, payments vacío
      const isPersonalized = invoiceMode === "personalizada" && canFiscal;
      const confirmed = (await confirmSale(sale.id, {
        payments: paymentPayload.length ? paymentPayload : undefined,
        issue_document: true,
        // final = comprobante/consumidor final; personalizada = serie fiscal + datos cliente
        prefer_fiscal: isPersonalized,
        create_fiscal_draft: isPersonalized,
        invoice_mode: isPersonalized ? "personalizada" : "final",
      })) as {
        id?: string;
        number?: string;
        fiscal_documents?: Array<{
          id: string;
          number: string;
          control_number?: string;
          is_fiscal?: boolean;
          document_type?: string;
          pdf_url?: string;
        }>;
      };

      const vuelto = change;
      setLastChange(vuelto > 0.001 ? vuelto : 0);
      const docs = confirmed?.fiscal_documents || [];
      const primaryDoc = docs[0] || null;
      setLastFiscalDoc(primaryDoc);

      const saleLabel = confirmed?.number || sale.number || sale.id.slice(0, 8);
      const docLabel = primaryDoc
        ? ` · ${primaryDoc.number}${
            primaryDoc.control_number ? ` / Ctrl ${primaryDoc.control_number}` : ""
          }`
        : "";
      setStatus(
        vuelto > 0.001
          ? `Venta ${saleLabel} OK · Vuelto ${money(vuelto)}${docLabel}`
          : `Venta ${saleLabel} registrada${docLabel}`
      );
      // Refrescar existencias tras descuento de inventario
      await reloadStock(warehouseId);

      // Impresión inmediata al cerrar la venta (sin pasos intermedios)
      if (primaryDoc?.id) {
        try {
          await openFiscalDocumentPdf(primaryDoc.id, { autoPrint: true });
        } catch (err) {
          // No bloquear el cobro si falla el PDF; el botón Imprimir queda disponible
          console.error("PDF/impresión:", err);
          await swal.toast(
            "Venta OK. Use «Imprimir factura» si el PDF no se abrió.",
            "warning"
          );
        }
      } else {
        await swal.toast(
          vuelto > 0.001
            ? `Venta OK · Vuelto ${money(vuelto)}`
            : "Venta registrada",
          "success"
        );
      }

      setCart([]);
      setPayments([]);
      setPayAmount("");
      await reloadStock(warehouseId);
      barcodeRef.current?.focus();
    } catch (e) {
      setError(getErrorMessage(e));
      setStatus("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <TopBar title="Punto de venta" />

      {/* Atajos */}
      <div className="border-b border-slate-200 bg-white px-4 py-1.5 text-[11px] text-slate-500">
        <span className="mr-3">
          <kbd className="rounded bg-slate-100 px-1">F2</kbd> Código
        </span>
        <span className="mr-3">
          <kbd className="rounded bg-slate-100 px-1">F3</kbd> Pago exacto
        </span>
        <span className="mr-3">
          <kbd className="rounded bg-slate-100 px-1">F4</kbd> Cobrar
        </span>
        <span className="mr-3">
          <kbd className="rounded bg-slate-100 px-1">Esc</kbd> Limpiar
        </span>
        <span className="mr-3">
          <kbd className="rounded bg-slate-100 px-1">Del</kbd> Quitar línea
        </span>
        <span className="text-slate-400">· Multiplicar: 3*CODIGO</span>
        {cashSessionLabel && (
          <span className="ml-3 text-emerald-600">Caja: {cashSessionLabel}</span>
        )}
      </div>

      <div className="mx-auto grid w-full max-w-7xl flex-1 grid-cols-1 gap-4 p-4 lg:grid-cols-3">
        {/* Izquierda: scanner + carrito */}
        <div className="space-y-3 lg:col-span-2">
          {error && (
            <Alert variant="error" onClose={() => setError(null)}>
              <pre className="whitespace-pre-wrap font-sans text-sm">{error}</pre>
            </Alert>
          )}
          {status && !error && (
            <Alert variant="success" onClose={() => setStatus("")}>
              {status}
            </Alert>
          )}
          {lastFiscalDoc?.id && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border-2 border-[#EF7522]/40 bg-orange-50 px-4 py-3">
              <div className="text-sm text-slate-700">
                <div className="font-semibold text-slate-900">
                  {lastFiscalDoc.is_fiscal ? "Factura" : "Comprobante"} {lastFiscalDoc.number}
                </div>
                <div className="text-xs text-slate-500">
                  {lastFiscalDoc.control_number
                    ? `Nº control: ${lastFiscalDoc.control_number}`
                    : "Listo para imprimir"}
                </div>
              </div>
              <button
                type="button"
                className="sige-btn-primary"
                onClick={async () => {
                  try {
                    await openFiscalDocumentPdf(lastFiscalDoc.id, { autoPrint: true });
                  } catch (err) {
                    await swal.error(
                      "Impresión",
                      err instanceof Error ? err.message : "No se pudo abrir el PDF"
                    );
                  }
                }}
              >
                Imprimir factura
              </button>
            </div>
          )}
          {lastChange !== null && lastChange > 0 && (
            <div className="rounded-xl border-2 border-emerald-400 bg-emerald-50 px-4 py-3 text-center">
              <div className="text-xs font-medium uppercase tracking-wide text-emerald-700">
                Vuelto
              </div>
              <div className="text-3xl font-bold text-emerald-800">
                {money(lastChange)}
              </div>
            </div>
          )}

          {/* Scanner */}
          <div className="rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
            <label className="mb-1 block text-xs font-medium text-slate-500">
              Código de barras / SKU (Enter o pistola)
            </label>
            <div className="flex gap-2">
              <input
                ref={barcodeRef}
                type="text"
                autoComplete="off"
                autoFocus
                placeholder="Escanee o escriba código…  ·  3*SKU para cantidad"
                className="flex-1 rounded-lg border border-slate-300 px-3 py-2.5 text-base font-mono tracking-wide focus:border-[#EF7522] focus:outline-none focus:ring-2 focus:ring-[#EF7522]/30"
                value={barcode}
                onChange={(e) => setBarcode(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    submitBarcode();
                  }
                }}
              />
              <button
                type="button"
                onClick={submitBarcode}
                className="rounded-lg bg-slate-800 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700"
              >
                Agregar
              </button>
            </div>

            {/* Búsqueda por nombre */}
            <div className="relative mt-2">
              <input
                type="text"
                placeholder="Buscar producto por nombre…"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-[#EF7522] focus:outline-none"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
              {searchResults.length > 0 && (
                <ul className="absolute z-20 mt-1 max-h-56 w-full overflow-auto rounded-lg border border-slate-200 bg-white shadow-lg">
                  {searchResults.map((p) => {
                    const id = String(p.id);
                    const avail = getAvailable(id);
                    const noStock = Number.isFinite(avail) && avail <= 0;
                    return (
                      <li key={id}>
                        <button
                          type="button"
                          disabled={noStock}
                          className={`flex w-full items-center justify-between px-3 py-2 text-left text-sm hover:bg-orange-50 disabled:cursor-not-allowed disabled:opacity-40 ${
                            noStock ? "" : ""
                          }`}
                          onClick={() => {
                            addProductToCart(p, 1);
                            setSearch("");
                            barcodeRef.current?.focus();
                          }}
                        >
                          <span>
                            <span className="font-medium">{String(p.name)}</span>
                            <span className="ml-2 text-xs text-slate-400">
                              {String(p.sku || p.barcode || "")}
                            </span>
                          </span>
                          <span className="text-xs text-slate-500">
                            {noStock
                              ? "Sin stock"
                              : Number.isFinite(avail)
                                ? `disp. ${avail}`
                                : "Servicio"}
                            {" · "}
                            {priceFinal(p).toFixed(2)}
                            <span className="text-[10px] text-slate-400"> c/IVA</span>
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          </div>

          {/* Carrito */}
          <div className="sige-panel">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2">Producto</th>
                  <th className="px-3 py-2">Cant.</th>
                  <th className="px-3 py-2">Precio c/IVA</th>
                  <th className="px-3 py-2">Total</th>
                  <th className="px-3 py-2" />
                </tr>
              </thead>
              <tbody>
                {cart.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-3 py-8 text-center text-slate-400">
                      Escanee productos para comenzar
                    </td>
                  </tr>
                )}
                {cart.map((l) => (
                  <tr key={l.id} className="border-t border-slate-100">
                    <td className="px-3 py-2">
                      <div className="font-medium text-slate-800">{l.name}</div>
                      <div className="text-xs text-slate-400">{l.sku}</div>
                      <div className="text-[10px] text-slate-500">
                        Neto {money(l.unitPrice)} · IVA {l.taxRate}% ={" "}
                        {money(ivaOfNet(l.unitPrice * (1 - (l.discountPercent || 0) / 100), l.taxRate))}
                      </div>
                    </td>
                    <td className="px-3 py-2">
                      <div className="flex flex-col gap-0.5">
                        <input
                          type="number"
                          min={1}
                          max={
                            Number.isFinite(getAvailable(l.productId))
                              ? getAvailable(l.productId)
                              : 999999
                          }
                          className="w-16 rounded border border-slate-200 px-1 py-0.5"
                          value={l.qty}
                          onChange={(e) => {
                            let qty = Math.max(1, Number(e.target.value) || 1);
                            const available = getAvailable(l.productId);
                            if (Number.isFinite(available) && qty > available) {
                              const maxQty = Math.max(0, available);
                              if (maxQty <= 0) {
                                setError(`Sin stock disponible para ${l.sku || l.name}`);
                                setCart((prev) => prev.filter((x) => x.id !== l.id));
                                return;
                              }
                              setError(`Cantidad ajustada al máximo disponible: ${maxQty}`);
                              qty = maxQty;
                            } else {
                              setError(null);
                            }
                            setCart((prev) =>
                              prev.map((x) => (x.id === l.id ? { ...x, qty } : x))
                            );
                          }}
                        />
                        {Number.isFinite(getAvailable(l.productId)) && (
                          <span className="text-[10px] text-slate-400">
                            disp. {getAvailable(l.productId)}
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-3 py-2">{money(l.unitPrice * (1 + (l.taxRate || 0) / 100))}</td>
                    <td className="px-3 py-2 font-medium">{money(lineTotal(l))}</td>
                    <td className="px-3 py-2">
                      <button
                        type="button"
                        className="text-red-500 hover:text-red-700"
                        onClick={() =>
                          setCart((prev) => prev.filter((x) => x.id !== l.id))
                        }
                      >
                        ×
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Derecha: totales + pagos */}
        <div className="space-y-3">
          <div className="sige-card-hover p-4">
            <label className="mb-1 block text-xs text-slate-500">Cliente</label>
            <input
              className="mb-2 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              value={customerName}
              onChange={(e) => setCustomerName(e.target.value)}
              placeholder="Consumidor Final"
            />

            {/* Tipo de documento según plan SaaS */}
            <div className="mb-3">
              <span className="mb-1 block text-xs text-slate-500">Tipo de documento</span>
              {canFiscal ? (
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    className={`rounded-lg border px-2 py-2 text-xs font-semibold transition ${
                      invoiceMode === "final"
                        ? "border-[#EF7522] bg-orange-50 text-[#EF7522]"
                        : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"
                    }`}
                    onClick={() => {
                      setInvoiceMode("final");
                      if (!customerId) setCustomerName("Consumidor Final");
                    }}
                  >
                    Consumidor final
                    <span className="mt-0.5 block text-[10px] font-normal opacity-80">
                      Predeterminado · ticket
                    </span>
                  </button>
                  <button
                    type="button"
                    className={`rounded-lg border px-2 py-2 text-xs font-semibold transition ${
                      invoiceMode === "personalizada"
                        ? "border-[#EF7522] bg-orange-50 text-[#EF7522]"
                        : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"
                    }`}
                    onClick={() => setInvoiceMode("personalizada")}
                  >
                    Factura personalizada
                    <span className="mt-0.5 block text-[10px] font-normal opacity-80">
                      {canDigital ? "Fiscal · digital disponible" : "Con RIF / FACT local"}
                    </span>
                  </button>
                </div>
              ) : (
                <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
                  <span className="font-bold">Comprobante (ticket)</span>
                  <span className="mt-0.5 block text-[10px] text-slate-500">
                    Plan {planName || "Básico"}: sin facturación fiscal. Actualice a Profesional para FACT
                    {canDigital ? "" : ""}.
                  </span>
                </div>
              )}
              {canFiscal && invoiceMode === "personalizada" && !customerId && (
                <p className="mt-1 text-[11px] text-amber-700">
                  Seleccione un cliente registrado (RIF/cédula) para facturar.
                </p>
              )}
              {canFiscal && canDigital && invoiceMode === "personalizada" && (
                <p className="mt-1 text-[10px] text-sky-700">
                  Emisión digital incluida en su plan (si hay proveedor configurado).
                </p>
              )}
            </div>

            <div className="space-y-1 border-t border-slate-100 pt-3 text-sm">
              <div className="flex justify-between text-slate-600">
                <span>Subtotal</span>
                <span>{money(subtotal)}</span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>IVA</span>
                <span>{money(taxTotal)}</span>
              </div>
              <div className="flex justify-between text-lg font-bold text-slate-900">
                <span>Total</span>
                <span>{money(total)}</span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>Pagado</span>
                <span>{money(paid)}</span>
              </div>
              <div className="flex justify-between font-medium text-amber-700">
                <span>Pendiente</span>
                <span>{money(due)}</span>
              </div>
              {change > 0.001 && (
                <div className="flex justify-between font-semibold text-emerald-700">
                  <span>Vuelto</span>
                  <span>{money(change)}</span>
                </div>
              )}
            </div>
          </div>

          <div className="sige-card-hover p-4">
            <div className="mb-2 text-xs font-medium uppercase tracking-wide text-slate-500">
              Pagos mixtos
            </div>
            <div className="flex flex-wrap gap-2">
              <select
                className="min-w-[8rem] flex-1 rounded-lg border border-slate-300 px-2 py-2 text-sm"
                value={payMethodId}
                onChange={(e) => setPayMethodId(e.target.value)}
              >
                {methods.map((m) => (
                  <option key={String(m.id)} value={String(m.id)}>
                    {String(m.name || m.code)}
                  </option>
                ))}
              </select>
              <input
                ref={payAmountRef}
                type="number"
                step="0.01"
                min="0"
                placeholder={due > 0 ? money(due) : "Monto"}
                className="w-28 rounded-lg border border-slate-300 px-2 py-2 text-sm"
                value={payAmount}
                onChange={(e) => setPayAmount(e.target.value)}
                onFocus={() => {
                  if (!payAmount && due > 0.001) setPayAmount(money(due));
                }}
              />
              <button
                type="button"
                className="rounded-lg bg-slate-700 px-3 py-2 text-sm text-white hover:bg-slate-600"
                onClick={() => addPayment()}
              >
                + Pago
              </button>
              <button
                type="button"
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 hover:bg-slate-50"
                onClick={payExact}
                title="F3"
              >
                Exacto (F3)
              </button>
            </div>

            {/* Atajos de monto rápido en efectivo */}
            {due > 0.001 && (
              <div className="mt-2 flex flex-wrap gap-1">
                {[1, 5, 10, 20, 50, 100]
                  .map((n) => n)
                  .filter((n) => n >= due || n === 20 || n === 50 || n === 100)
                  .slice(0, 6)
                  .map((n) => (
                    <button
                      key={n}
                      type="button"
                      className="rounded-md bg-slate-100 px-2 py-1 text-xs text-slate-700 hover:bg-slate-200"
                      onClick={() => {
                        const method = methods.find((m) => String(m.id) === payMethodId);
                        setPayments((prev) => [
                          ...prev,
                          {
                            methodId: payMethodId,
                            methodName: String(method?.name || method?.code || "Pago"),
                            currency: String(method?.currency || "VES"),
                            amount: n,
                            isCash: method ? isCashMethod(method) : true,
                          },
                        ]);
                      }}
                    >
                      {n}
                    </button>
                  ))}
                <button
                  type="button"
                  className="rounded-md bg-orange-100 px-2 py-1 text-xs font-medium text-orange-800 hover:bg-orange-200"
                  onClick={payExact}
                >
                  Exacto {money(due)}
                </button>
              </div>
            )}

            {payments.length > 0 && (
              <ul className="mt-3 space-y-1 text-sm">
                {payments.map((p, i) => (
                  <li
                    key={i}
                    className="flex items-center justify-between rounded-md bg-slate-50 px-2 py-1.5 text-slate-700"
                  >
                    <span>
                      {p.methodName}
                      <span className="ml-1 text-xs text-slate-400">({p.currency})</span>
                    </span>
                    <span className="font-medium">
                      {money(p.amount)}{" "}
                      <button
                        type="button"
                        className="ml-1 text-xs text-red-500"
                        onClick={() =>
                          setPayments((prev) => prev.filter((_, j) => j !== i))
                        }
                      >
                        ×
                      </button>
                    </span>
                  </li>
                ))}
              </ul>
            )}

            <button
              id="pos-checkout-btn"
              type="button"
              disabled={busy || cart.length === 0}
              onClick={checkout}
              className="mt-4 w-full rounded-lg bg-[#EF7522] py-3.5 text-sm font-semibold text-white shadow-sm hover:bg-[#d9651a] disabled:opacity-50"
            >
              {busy ? "Procesando…" : "Cobrar (F4)"}
            </button>
            <button
              type="button"
              onClick={clearSale}
              className="mt-2 w-full rounded-lg border border-slate-200 py-2 text-xs text-slate-500 hover:bg-slate-50"
            >
              Limpiar venta (Esc)
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
