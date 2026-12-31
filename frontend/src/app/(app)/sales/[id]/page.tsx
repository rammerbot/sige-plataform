"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { TopBar } from "@/components/TopBar";
import { LoadingState } from "@/components/ui/PageState";
import {
  confirmSale,
  createSalesReturn,
  confirmSalesReturn,
  fetchBcvRate,
  fetchPaymentMethods,
  fetchSale,
  paySale,
  voidSale,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

function money(n: unknown) {
  const v = parseFloat(String(n ?? 0)) || 0;
  return v.toLocaleString("es-VE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export default function SaleDetailPage() {
  const params = useParams();
  const id = String(params.id || "");
  const router = useRouter();
  const [sale, setSale] = useState<Record<string, unknown> | null>(null);
  const [methods, setMethods] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [payLines, setPayLines] = useState<
    { id: string; method: string; currency: "USD" | "VES"; amount: string; reference: string }[]
  >([{ id: "1", method: "", currency: "USD", amount: "", reference: "" }]);
  const [rate, setRate] = useState(0);

  const load = useCallback(() => {
    if (!id) return;
    setLoading(true);
    Promise.all([fetchSale(id), fetchPaymentMethods(), fetchBcvRate(false).catch(() => null)])
      .then(([s, m, bcv]) => {
        setSale(s);
        const methods = m as Record<string, unknown>[];
        setMethods(methods);
        const first = methods.find((x) => String(x.method_type) !== "credit") || methods[0];
        if (first?.id) {
          setPayLines([
            {
              id: "1",
              method: String(first.id),
              currency: String(first.currency || "USD").toUpperCase() === "VES" ? "VES" : "USD",
              amount: s.amount_due != null ? String(s.amount_due) : "",
              reference: "",
            },
          ]);
        }
        if (bcv && (bcv as { rate?: string }).rate) {
          setRate(parseFloat(String((bcv as { rate: string }).rate)));
        }
      })
      .catch(async (e) => {
        await swal.error("Error", getErrorMessage(e));
      })
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const onConfirm = async () => {
    const ok = await swal.confirm(
      "Confirmar venta",
      "Se descontará inventario. ¿Continuar?",
      "Confirmar"
    );
    if (!ok) return;
    setBusy(true);
    try {
      const s = await confirmSale(id);
      setSale(s);
      await swal.success("Confirmada", "Inventario actualizado.");
    } catch (e) {
      await swal.error("No se confirmó", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const toUsd = (amount: number, currency: "USD" | "VES") => {
    if (currency === "USD") return amount;
    if (rate <= 0) return 0;
    return amount / rate;
  };

  const onPay = async (e: React.FormEvent) => {
    e.preventDefault();
    const due = parseFloat(String(sale?.amount_due || 0)) || 0;
    const valid = payLines.filter((l) => l.method && (parseFloat(l.amount || "0") || 0) > 0);
    if (!valid.length) {
      await swal.error("Datos incompletos", "Agrega método y monto en al menos una línea.");
      return;
    }
    if (rate <= 0 && valid.some((l) => l.currency === "VES")) {
      await swal.error("Tasa requerida", "Define tasa BCV para cobros en bolívares.");
      return;
    }
    const paidUsd = valid.reduce(
      (a, l) => a + toUsd(parseFloat(l.amount || "0") || 0, l.currency),
      0
    );
    const ok = await swal.confirm(
      "Registrar cobros",
      `${valid.length} pago(s) · Total ≈ $ ${money(paidUsd)}\nPendiente actual: $ ${money(due)}`,
      "Registrar"
    );
    if (!ok) return;
    setBusy(true);
    try {
      for (const line of valid) {
        const raw = parseFloat(line.amount || "0") || 0;
        const amountUsd = toUsd(raw, line.currency);
        await paySale(id, {
          payment_method: line.method,
          amount: String(amountUsd.toFixed(4)),
          currency: "USD",
          reference:
            line.reference ||
            (line.currency === "VES" ? `Bs ${raw} @ tasa ${rate}` : ""),
        });
      }
      const s = await fetchSale(id);
      setSale(s);
      setPayLines((prev) =>
        prev.map((l, i) =>
          i === 0 ? { ...l, amount: String(s.amount_due ?? "0"), reference: "" } : l
        )
      );
      await swal.toast("Pagos registrados", "success");
    } catch (err) {
      await swal.error("Pago fallido", getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const onVoid = async () => {
    const reason = await swal.prompt("Anular venta", "Motivo de anulación");
    if (reason === null) return;
    if (!reason.trim()) {
      await swal.error("Motivo requerido");
      return;
    }
    const ok = await swal.confirm("¿Anular esta venta?", reason, "Anular", true);
    if (!ok) return;
    setBusy(true);
    try {
      const s = await voidSale(id, reason.trim());
      setSale(s);
      await swal.success("Anulada");
    } catch (e) {
      await swal.error("No se anuló", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onCreateReturn = async () => {
    if (!sale) return;
    const lines = ((sale.lines as Record<string, unknown>[]) || []).filter(
      (ln) => {
        const q = parseFloat(String(ln.quantity || 0)) || 0;
        const ret = parseFloat(String(ln.quantity_returned || 0)) || 0;
        return q - ret > 0;
      }
    );
    if (!lines.length) {
      await swal.error("Nada por devolver", "Todas las líneas ya fueron devueltas.");
      return;
    }
    const ok = await swal.confirm(
      "Crear devolución",
      `Se devolverán ${lines.length} línea(s) al almacén de la venta (reingreso).`,
      "Crear y confirmar"
    );
    if (!ok) return;
    setBusy(true);
    try {
      const payload = {
        sale: id,
        warehouse: sale.warehouse,
        resolution: "credit_note",
        reason: "Devolución desde POS / detalle",
        restock: true,
        lines: lines.map((ln) => {
          const q = parseFloat(String(ln.quantity || 0)) || 0;
          const ret = parseFloat(String(ln.quantity_returned || 0)) || 0;
          return {
            sale_line: ln.id,
            product: ln.product,
            quantity: String(q - ret),
            unit_price: String(ln.unit_price || 0),
            condition: "good",
          };
        }),
      };
      const created = await createSalesReturn(payload);
      await confirmSalesReturn(String(created.id));
      await swal.success("Devolución confirmada", `Nº ${created.number || created.id}`);
      load();
    } catch (e) {
      await swal.error("Devolución fallida", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <>
        <TopBar title="Venta" />
        <div className="p-6">
          <LoadingState />
        </div>
      </>
    );
  }

  if (!sale) {
    return (
      <>
        <TopBar title="Venta" />
        <div className="p-6 text-sm font-medium text-red-600">Venta no encontrada</div>
      </>
    );
  }

  const status = String(sale.status || "");
  const payStatus = String(sale.payment_status || "");
  const lines = (sale.lines as Record<string, unknown>[]) || [];
  const payments = (sale.payments as Record<string, unknown>[]) || [];
  const canConfirm = status === "draft";
  const canPay = status === "confirmed" && payStatus !== "paid";
  const canVoid = status !== "voided";


  const printReceipt = () => {
    const receipt = document.getElementById("sale-receipt");
    if (!receipt) return;
    const win = window.open("", "_blank", "width=800,height=600");
    if (!win) return;
    win.document.write(`
      <html>
        <head>
          <title>Factura ${sale?.number || ""}</title>
          <style>
            body { font-family: Arial, sans-serif; padding: 20px; }
            table { width: 100%; border-collapse: collapse; }
            th, td { padding: 4px 8px; text-align: left; }
            .right { text-align: right; }
            .bold { font-weight: bold; }
            .center { text-align: center; }
            .border-t { border-top: 1px solid #000; }
            .border-b { border-bottom: 1px solid #000; }
            .mt-4 { margin-top: 16px; }
            .text-xs { font-size: 11px; color: #666; }
          </style>
        </head>
        <body>
          ${receipt.innerHTML}
        </body>
      </html>
    `);
    win.document.close();
    win.focus();
    setTimeout(() => { win.print(); win.close(); }, 300);
  };

  return (
    <>
      <TopBar title={`Venta ${sale.number || ""}`} />
      <div className="p-6 max-w-4xl space-y-4">
        <button
          type="button"
          className="text-sm font-semibold text-gray-500 hover:text-[#EF7522]"
          onClick={() => router.push("/sales")}
        >
          ← Historial de ventas
        </button>

        <div className="sige-card p-5 grid grid-cols-2 sm:grid-cols-4 gap-4">
          <div>
            <div className="sige-label">Estado</div>
            <div className="font-bold text-base">{status}</div>
          </div>
          <div>
            <div className="sige-label">Pago</div>
            <div className="font-bold text-base capitalize">{payStatus}</div>
          </div>
          <div>
            <div className="sige-label">Total</div>
            <div className="font-bold text-base">$ {money(sale.total)}</div>
          </div>
          <div>
            <div className="sige-label">Pendiente</div>
            <div className="font-bold text-base text-[#EF7522]">$ {money(sale.amount_due)}</div>
          </div>
          {sale.exchange_rate != null && parseFloat(String(sale.exchange_rate)) > 0 && (
            <div>
              <div className="sige-label">Tasa USD/Bs</div>
              <div className="font-bold text-base">{String(sale.exchange_rate)}</div>
            </div>
          )}
        </div>

        {payStatus === "credit" || payStatus === "partial" ? (
          <div className="rounded-2xl border border-amber-100 bg-amber-50 px-4 py-3 text-sm font-medium text-amber-800 shadow-sm">
            Esta venta tiene saldo a crédito / parcial. Los abonos siguientes reducen el pendiente y
            actualizan la CxC del cliente vinculado.
          </div>
        ) : null}

        <div className="sige-card overflow-hidden">
          <div className="sige-card-header">Líneas</div>
          <table className="min-w-full text-sm">
            <thead className="bg-gray-50 text-left text-gray-500">
              <tr>
                <th className="px-4 py-2 font-bold">Producto</th>
                <th className="px-4 py-2 font-bold">Cant.</th>
                <th className="px-4 py-2 font-bold">Precio</th>
                <th className="px-4 py-2 font-bold">Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {lines.map((ln, i) => (
                <tr key={i}>
                  <td className="px-4 py-2.5 font-semibold">
                    {String(ln.description || ln.product || "—")}
                  </td>
                  <td className="px-4 py-2.5 font-medium">{String(ln.quantity)}</td>
                  <td className="px-4 py-2.5 font-medium">{String(ln.unit_price)}</td>
                  <td className="px-4 py-2.5 font-bold">{String(ln.line_total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {payments.length > 0 && (
          <div className="sige-card overflow-hidden">
            <div className="sige-card-header">Pagos registrados</div>
            <table className="min-w-full text-sm">
              <thead className="bg-gray-50 text-left text-gray-500">
                <tr>
                  <th className="px-4 py-2 font-bold">Método</th>
                  <th className="px-4 py-2 font-bold">Monto</th>
                  <th className="px-4 py-2 font-bold">Ref.</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {payments.map((p, i) => (
                  <tr key={i}>
                    <td className="px-4 py-2 font-medium">{String(p.payment_method)}</td>
                    <td className="px-4 py-2 font-bold">$ {money(p.amount)}</td>
                    <td className="px-4 py-2 text-gray-500">{String(p.reference || "—")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex flex-wrap gap-2">
          {canConfirm && (
            <button type="button" onClick={onConfirm} disabled={busy} className="sige-btn-primary">
              Confirmar venta
            </button>
          )}
          {canVoid && (
            <button type="button" onClick={onVoid} disabled={busy} className="sige-btn-danger">
              Anular
            </button>
          )}
          {status === "confirmed" || status === "partial_return" ? (
            <button type="button" onClick={onCreateReturn} disabled={busy} className="sige-btn-ghost">
              Devolver mercancía
            </button>
          ) : null}
          <button
            type="button"
            className="sige-btn-ghost"
            onClick={printReceipt}
          >
            Imprimir comprobante
          </button>
        </div>

        {canPay && (
          <form onSubmit={onPay} className="sige-card p-5 space-y-3">
            <h3 className="font-bold text-[#20272B]">Registrar abono / cobro mixto</h3>
            <p className="text-xs font-medium text-gray-500">
              Combina efectivo USD, bolívares y transferencia. Tasa: {rate > 0 ? rate : "—"}.
            </p>
            {payLines.map((line) => (
              <div key={line.id} className="grid grid-cols-1 sm:grid-cols-4 gap-2 items-end">
                <div className="sm:col-span-2">
                  <label className="sige-label">Método</label>
                  <select
                    className="sige-input font-semibold"
                    value={line.method}
                    onChange={(e) =>
                      setPayLines((prev) =>
                        prev.map((l) =>
                          l.id === line.id ? { ...l, method: e.target.value } : l
                        )
                      )
                    }
                  >
                    {methods
                      .filter((m) => String(m.method_type) !== "credit")
                      .map((m) => (
                        <option key={String(m.id)} value={String(m.id)}>
                          {String(m.name || m.id)}
                        </option>
                      ))}
                  </select>
                </div>
                <div>
                  <label className="sige-label">Moneda</label>
                  <select
                    className="sige-input font-bold"
                    value={line.currency}
                    onChange={(e) =>
                      setPayLines((prev) =>
                        prev.map((l) =>
                          l.id === line.id
                            ? { ...l, currency: e.target.value as "USD" | "VES" }
                            : l
                        )
                      )
                    }
                  >
                    <option value="USD">USD</option>
                    <option value="VES">Bs</option>
                  </select>
                </div>
                <div>
                  <label className="sige-label">Monto</label>
                  <input
                    type="number"
                    step="any"
                    min="0"
                    className="sige-input font-bold"
                    value={line.amount}
                    onChange={(e) =>
                      setPayLines((prev) =>
                        prev.map((l) =>
                          l.id === line.id ? { ...l, amount: e.target.value } : l
                        )
                      )
                    }
                  />
                </div>
                <div className="sm:col-span-3">
                  <label className="sige-label">Referencia / transferencia</label>
                  <input
                    className="sige-input"
                    value={line.reference}
                    onChange={(e) =>
                      setPayLines((prev) =>
                        prev.map((l) =>
                          l.id === line.id ? { ...l, reference: e.target.value } : l
                        )
                      )
                    }
                  />
                </div>
                {payLines.length > 1 && (
                  <button
                    type="button"
                    className="text-xs font-bold text-red-500"
                    onClick={() =>
                      setPayLines((prev) => prev.filter((l) => l.id !== line.id))
                    }
                  >
                    Quitar
                  </button>
                )}
              </div>
            ))}
            <button
              type="button"
              className="text-xs font-bold text-[#EF7522]"
              onClick={() =>
                setPayLines((prev) => [
                  ...prev,
                  {
                    id: String(Date.now()),
                    method: String(methods.find((m) => String(m.method_type) !== "credit")?.id || ""),
                    currency: "USD",
                    amount: "",
                    reference: "",
                  },
                ])
              }
            >
              + Agregar método
            </button>
            <button type="submit" disabled={busy} className="sige-btn-dark">
              {busy ? "Procesando…" : "Registrar cobros"}
            </button>
          </form>
        )}
        {/* Ticket imprimible */}
        <div className="hidden print:block p-6 text-black bg-white" id="sale-receipt">
          <div className="text-center mb-4">
            <h1 className="text-2xl font-bold">FACTURA</h1>
            <p className="text-xs text-gray-600">Documento fiscal conforme SENIAT</p>
          </div>
          <div className="grid grid-cols-2 gap-4 text-sm mb-4">
            <div>
              <p className="font-semibold">Emisor</p>
              <p>{String(sale.company_name || sale.company || "Empresa")}</p>
              <p>RIF: {String(sale.company_tax_id || "—")}</p>
              <p className="text-xs">{String(sale.company_address || "")}</p>
            </div>
            <div className="text-right">
              <p>N° Factura: <strong>{String(sale.number)}</strong></p>
              <p>N° Control: <strong>{String(sale.control_number || "—")}</strong></p>
              <p>Fecha: {sale.confirmed_at ? new Date(String(sale.confirmed_at)).toLocaleString("es-VE") : new Date().toLocaleString("es-VE")}</p>
            </div>
          </div>
          <div className="border-t border-b py-2 mb-4 text-sm">
            <p className="font-semibold">Adquirente</p>
            <p>{String(sale.customer_name || "Consumidor final")}</p>
            <p>RIF/Cédula: {String(sale.customer_tax_id || "—")}</p>
          </div>
          <table className="w-full text-sm mb-4">
            <thead className="border-b">
              <tr>
                <th className="text-left py-1">Descripción</th>
                <th className="text-right">Cant.</th>
                <th className="text-right">P. Unit.</th>
                <th className="text-right">Total</th>
              </tr>
            </thead>
            <tbody>
              {lines.map((ln, i) => (
                <tr key={i} className="border-b">
                  <td className="py-1">{String(ln.description || ln.product)}{ln.is_exempt ? " (E)" : ""}</td>
                  <td className="text-right">{String(ln.quantity)}</td>
                  <td className="text-right">{money(ln.unit_price)}</td>
                  <td className="text-right">{money(ln.line_total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="text-right text-sm space-y-1">
            <p>Subtotal: {money(sale.subtotal)} {sale.currency || "USD"}</p>
            <p>IVA: {money(sale.tax_total)} {sale.currency || "USD"}</p>
            <p className="font-bold text-base">Total: {money(sale.total)} {sale.currency || "USD"}</p>
            {sale.exchange_rate && Number(sale.exchange_rate) > 0 && (
              <p className="text-xs text-gray-600">
                Equivalente Bs: {money(Number(sale.total) * Number(sale.exchange_rate))} 
                (Tasa: {money(sale.exchange_rate)})
              </p>
            )}
          </div>
          <div className="mt-6 pt-4 border-t text-xs text-gray-500">
            <p>N° de Control desde el N° {sale.control_from || "—"} hasta el N° {sale.control_to || "—"}</p>
            <p>Imprenta digital: {sale.imprenta_name || "—"} · RIF: {sale.imprenta_tax_id || "—"}</p>
          </div>
        </div>
      </div>
      <style jsx global>{`
        @media print {
          body * { visibility: hidden !important; }
          #sale-receipt, #sale-receipt * { visibility: visible !important; }
          #sale-receipt { 
            display: block !important; 
            position: absolute; 
            left: 0; 
            top: 0; 
            width: 100%; 
            background: white;
          }
        }
      `}</style>
    </>
  );
}
