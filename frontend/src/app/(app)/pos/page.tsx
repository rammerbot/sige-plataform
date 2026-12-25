"use client";

/**
 * POS Nativo – integrado con flujo atómico de ventas + caja.
 * - Sesión de caja abierta requerida (si la empresa lo exige)
 * - createSale + confirmSale + pagos
 * - Atajos F2 barcode / F4 cobrar
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { Alert } from "@/components/ui/Alert";
import { useAuth } from "@/context/AuthContext";
import {
  confirmSale,
  createSale,
  fetchOpenCashSessions,
  fetchPaymentMethods,
  fetchProducts,
  fetchStockBalances,
  fetchCustomers,
  fetchWarehouses,
  registerSalePayment,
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
};

export default function POSPage() {
  const { companyId, branchId } = useAuth() as {
    companyId?: string;
    branchId?: string;
  };
  const [cart, setCart] = useState<CartLine[]>([]);
  const [barcode, setBarcode] = useState("");
  const [customerName, setCustomerName] = useState("Consumidor Final");
  const [payments, setPayments] = useState<PaymentLine[]>([]);
  const [status, setStatus] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [methods, setMethods] = useState<Record<string, unknown>[]>([]);
  const [cashSessionId, setCashSessionId] = useState<string | null>(null);
  const [cashSessionLabel, setCashSessionLabel] = useState("");
  const [stockByProduct, setStockByProduct] = useState<Record<string, number>>({});
  const [warehouseId, setWarehouseId] = useState<string | null>(null);
  const [customerId, setCustomerId] = useState<string | null>(null);
  const [payMethodId, setPayMethodId] = useState("");
  const [payAmount, setPayAmount] = useState("");
  const barcodeRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    barcodeRef.current?.focus();
  }, [cart]);

  useEffect(() => {
    if (!companyId) return;
    fetchPaymentMethods()
      .then((m) => {
        const list = m as Record<string, unknown>[];
        setMethods(list);
        if (list[0]?.id) setPayMethodId(String(list[0].id));
      })
      .catch(() => {});
    fetchCustomers()
      .then((list) => {
        const arr = list as Record<string, unknown>[];
        if (arr[0]?.id) setCustomerId(String(arr[0].id));
      })
      .catch(() => {});
    fetchWarehouses()
      .then((list) => {
        const arr = list as Record<string, unknown>[];
        if (arr[0]?.id) setWarehouseId(String(arr[0].id));
      })
      .catch(() => {});
    fetchStockBalances()
      .then((balances) => {
        const map: Record<string, number> = {};
        for (const b of balances as Record<string, unknown>[]) {
          const pid =
            typeof b.product === "object" && b.product
              ? String((b.product as Record<string, unknown>).id || "")
              : String(b.product || "");
          if (!pid) continue;
          map[pid] = (map[pid] || 0) + Number(b.quantity_on_hand ?? b.quantity ?? 0);
        }
        setStockByProduct(map);
        const firstWh = (balances as Record<string, unknown>[]).find((b) => b.warehouse);
        if (firstWh) {
          const w = firstWh.warehouse;
          setWarehouseId(
            typeof w === "object" && w
              ? String((w as Record<string, unknown>).id || "")
              : String(w || "")
          );
        }
      })
      .catch(() => {});
    fetchOpenCashSessions()
      .then((sessions) => {
        const list = sessions as Record<string, unknown>[];
        if (list[0]?.id) {
          setCashSessionId(String(list[0].id));
          setCashSessionLabel(
            String(
              (list[0] as { cash_register_code?: string }).cash_register_code ||
                list[0].id
            )
          );
        } else {
          setCashSessionId(null);
          setCashSessionLabel("");
        }
      })
      .catch(() => {
        setCashSessionId(null);
      });
  }, [companyId]);

  const subtotal = cart.reduce((acc, l) => {
    const gross = l.qty * l.unitPrice;
    const disc = gross * (l.discountPercent / 100);
    return acc + (gross - disc);
  }, 0);
  const tax = cart.reduce((acc, l) => {
    const gross = l.qty * l.unitPrice;
    const disc = gross * (l.discountPercent / 100);
    const net = gross - disc;
    return acc + net * (l.taxRate / 100);
  }, 0);
  const total = subtotal + tax;
  const paid = payments.reduce((a, p) => a + p.amount, 0);
  const due = Math.max(total - paid, 0);

  const addByBarcode = useCallback(async (code: string) => {
    if (!code.trim()) return;
    setStatus("Buscando…");
    setError(null);
    try {
      const products = (await fetchProducts({
        search: code,
        barcode: code,
      })) as Record<string, unknown>[];
      const p =
        products.find(
          (x) =>
            String(x.barcode || "") === code ||
            String(x.sku || "") === code
        ) || products[0];
      if (!p) {
        setStatus("Producto no encontrado");
        setBarcode("");
        return;
      }
      const productId = String(p.id);
      const name = String(p.name || p.sku || code);
      const sku = String(p.sku || code);
      const unitPrice = Number(p.price ?? p.sale_price ?? 0);
      const taxRate = Number(p.tax_rate ?? p.tax_percent ?? 16);
      const available =
        stockByProduct[productId] !== undefined
          ? stockByProduct[productId]
          : Number.POSITIVE_INFINITY;
      setCart((prev) => {
        const existing = prev.find((l) => l.productId === productId);
        const nextQty = existing ? existing.qty + 1 : 1;
        if (Number.isFinite(available) && nextQty > available) {
          setError(
            available <= 0
              ? `Sin stock disponible para ${sku || name}`
              : `Máximo disponible para ${sku || name}: ${available}`
          );
          setStatus("");
          return prev;
        }
        if (existing) {
          return prev.map((l) =>
            l.productId === productId ? { ...l, qty: l.qty + 1 } : l
          );
        }
        return [
          ...prev,
          {
            id: crypto.randomUUID(),
            productId,
            name,
            sku,
            qty: 1,
            unitPrice,
            discountPercent: 0,
            taxRate,
          },
        ];
      });
      setStatus("");
    } catch (e) {
      setStatus(getErrorMessage(e));
    }
    setBarcode("");
    barcodeRef.current?.focus();
  }, [stockByProduct]);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === "F2") {
        e.preventDefault();
        barcodeRef.current?.focus();
      }
      if (e.key === "F4") {
        e.preventDefault();
        document.getElementById("pos-checkout-btn")?.click();
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, []);

  const addPayment = () => {
    const amount = Number(payAmount);
    if (!payMethodId || !(amount > 0)) return;
    const method = methods.find((m) => String(m.id) === payMethodId);
    setPayments((prev) => [
      ...prev,
      {
        methodId: payMethodId,
        methodName: String(method?.name || method?.code || "Pago"),
        currency: String(method?.currency || "VES"),
        amount,
      },
    ]);
    setPayAmount("");
  };

  const checkout = async () => {
    if (cart.length === 0) {
      setError("Agregue productos al carrito");
      return;
    }
    if (due > 0.0001 && payments.length === 0) {
      setError("Registre al menos un pago o deje a crédito con cliente identificado");
      return;
    }
    setBusy(true);
    setError(null);
    setStatus("Validando stock…");
    try {
      // Pre-check de inventario: no iniciar cobro si no hay stock
      const balances = (await fetchStockBalances()) as Record<string, unknown>[];
      const byProduct = new Map<string, number>();
      for (const b of balances) {
        const pid =
          typeof b.product === "object" && b.product
            ? String((b.product as Record<string, unknown>).id || "")
            : String(b.product || "");
        if (!pid) continue;
        const qty = Number(b.quantity_on_hand ?? b.quantity ?? 0);
        byProduct.set(pid, (byProduct.get(pid) || 0) + qty);
      }
      const shortages: string[] = [];
      for (const line of cart) {
        const available = byProduct.get(line.productId) ?? 0;
        if (line.qty > available) {
          shortages.push(
            `${line.sku || line.name}: solicitado ${line.qty}, disponible ${available}`
          );
        }
      }
      if (shortages.length) {
        setError("Stock insuficiente:\n" + shortages.join("\n"));
        setStatus("");
        setBusy(false);
        return;
      }

      setStatus("Procesando venta…");
      const payload: Record<string, unknown> = {
        channel: "pos",
        currency: "VES",
        notes: `POS – ${customerName}`,
        lines: cart.map((l) => ({
          product: l.productId,
          quantity: l.qty,
          unit_price: l.unitPrice,
          discount_percent: l.discountPercent,
          tax_rate: l.taxRate,
        })),
      };
      if (cashSessionId) payload.cash_session = cashSessionId;
      if (branchId) payload.branch = branchId;

      if (warehouseId) payload.warehouse = warehouseId;
      if (customerId) payload.customer = customerId;

      // Bloqueo duro de stock (no continuar si hay faltante)
      const shortages: string[] = [];
      for (const line of cart) {
        const available = stockByProduct[line.productId] ?? 0;
        if (line.qty > available) {
          shortages.push(
            `${line.sku || line.name}: solicitado ${line.qty}, disponible ${available}`
          );
        }
      }
      if (shortages.length) {
        throw new Error("Stock insuficiente:\n" + shortages.join("\n"));
      }

      const sale = (await createSale(payload)) as { id: string; number?: string };
      // Pagos van en el mismo confirm (atómico con crédito/stock)
      await confirmSale(sale.id, {
        payments: payments.map((p) => ({
          payment_method: p.methodId,
          amount: p.amount,
          currency: p.currency,
        })),
      });
      await swal.toast(`Venta ${sale.number || sale.id} confirmada`);
      setCart([]);
      setPayments([]);
      setStatus("");
      setCustomerName("Consumidor Final");
      barcodeRef.current?.focus();
    } catch (e) {
      setError(getErrorMessage(e));
      setStatus("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <TopBar
        title="Punto de venta"
        subtitle={
          cashSessionId
            ? `Sesión de caja: ${cashSessionLabel}`
            : "Sin sesión de caja abierta"
        }
      />

      {error && (
        <Alert variant="error" onClose={() => setError(null)}>
          {error}
        </Alert>
      )}
      {!cashSessionId && (
        <Alert variant="warning">
          No hay sesión de caja abierta. Las ventas en efectivo no impactarán la
          caja hasta que abra una en el módulo Caja.
        </Alert>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        {/* Carrito */}
        <div className="space-y-3 lg:col-span-2">
          <div className="flex gap-2">
            <input
              ref={barcodeRef}
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
              placeholder="Código de barras / SKU (F2)"
              value={barcode}
              onChange={(e) => setBarcode(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") addByBarcode(barcode);
              }}
            />
            <button
              type="button"
              className="rounded-lg bg-slate-800 px-4 py-2 text-sm text-white"
              onClick={() => addByBarcode(barcode)}
            >
              Agregar
            </button>
          </div>
          {status && <p className="text-sm text-slate-500">{status}</p>}

          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b bg-slate-50 text-slate-500">
                <tr>
                  <th className="px-3 py-2">Producto</th>
                  <th className="px-3 py-2">Cant.</th>
                  <th className="px-3 py-2">Precio</th>
                  <th className="px-3 py-2">Total</th>
                  <th className="px-3 py-2" />
                </tr>
              </thead>
              <tbody>
                {cart.map((l) => {
                  const lineTotal =
                    l.qty * l.unitPrice * (1 - l.discountPercent / 100) *
                    (1 + l.taxRate / 100);
                  return (
                    <tr key={l.id} className="border-b border-slate-100">
                      <td className="px-3 py-2">
                        <div className="font-medium">{l.name}</div>
                        <div className="text-xs text-slate-400">{l.sku}</div>
                      </td>
                      <td className="px-3 py-2">
                        <input
                          type="number"
                          min={1}
                          className="w-16 rounded border border-slate-200 px-1 py-0.5"
                          value={l.qty}
                          min={1}
                          max={Math.max(1, stockByProduct[l.productId] ?? 1)}
                          onChange={(e) => {
                            let qty = Math.max(1, Number(e.target.value) || 1);
                            const available = stockByProduct[l.productId];
                            // Si conocemos el stock, no permitir superar lo disponible
                            if (available !== undefined && available >= 0 && qty > available) {
                              const maxQty = Math.max(0, available);
                              setError(
                                maxQty === 0
                                  ? `Sin stock disponible para ${l.sku || l.name}`
                                  : `Cantidad ajustada al máximo disponible: ${maxQty} (solicitó más de lo existente)`
                              );
                              qty = maxQty === 0 ? 1 : maxQty;
                              // Si no hay stock, dejar 1 pero el cobro fallará; preferible quitar línea si 0
                              if (maxQty === 0) {
                                setCart((prev) => prev.filter((x) => x.id !== l.id));
                                return;
                              }
                            } else {
                              setError(null);
                            }
                            setCart((prev) =>
                              prev.map((x) =>
                                x.id === l.id ? { ...x, qty } : x
                              )
                            );
                          }}
                        />
                        {stockByProduct[l.productId] !== undefined && (
                          <span className="text-[10px] text-slate-400">
                            disp. {stockByProduct[l.productId]}
                          </span>
                        )}
                        </div>
                      </td>
                      <td className="px-3 py-2">{l.unitPrice.toFixed(2)}</td>
                      <td className="px-3 py-2 font-medium">
                        {lineTotal.toFixed(2)}
                      </td>
                      <td className="px-3 py-2">
                        <button
                          type="button"
                          className="text-xs text-red-600"
                          onClick={() =>
                            setCart((prev) => prev.filter((x) => x.id !== l.id))
                          }
                        >
                          Quitar
                        </button>
                      </td>
                    </tr>
                  );
                })}
                {cart.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-3 py-8 text-center text-slate-400">
                      Escanee productos para comenzar
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Cobro */}
        <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
          <label className="block text-sm">
            <span className="text-slate-600">Cliente</span>
            <input
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
              value={customerName}
              onChange={(e) => setCustomerName(e.target.value)}
            />
          </label>

          <div className="space-y-1 rounded-lg bg-slate-50 p-3 text-sm">
            <div className="flex justify-between">
              <span>Subtotal</span>
              <span>{subtotal.toFixed(2)}</span>
            </div>
            <div className="flex justify-between">
              <span>Impuesto</span>
              <span>{tax.toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-base font-semibold">
              <span>Total</span>
              <span>{total.toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-emerald-700">
              <span>Pagado</span>
              <span>{paid.toFixed(2)}</span>
            </div>
            <div className="flex justify-between font-medium text-amber-700">
              <span>Pendiente</span>
              <span>{due.toFixed(2)}</span>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <select
              className="flex-1 rounded-lg border border-slate-300 px-2 py-2 text-sm"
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
              type="number"
              step="0.01"
              placeholder="Monto"
              className="w-28 rounded-lg border border-slate-300 px-2 py-2 text-sm"
              value={payAmount}
              onChange={(e) => setPayAmount(e.target.value)}
            />
            <button
              type="button"
              className="rounded-lg bg-slate-700 px-3 py-2 text-sm text-white"
              onClick={addPayment}
            >
              + Pago
            </button>
          </div>

          {payments.length > 0 && (
            <ul className="space-y-1 text-sm">
              {payments.map((p, i) => (
                <li key={i} className="flex justify-between text-slate-600">
                  <span>
                    {p.methodName} ({p.currency})
                  </span>
                  <span>
                    {p.amount.toFixed(2)}{" "}
                    <button
                      type="button"
                      className="text-xs text-red-500"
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
            className="w-full rounded-lg bg-[#EF7522] py-3 text-sm font-semibold text-white hover:bg-[#d9651a] disabled:opacity-50"
          >
            {busy ? "Procesando…" : "Cobrar (F4)"}
          </button>
        </div>
      </div>
    </div>
  );
}
