"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { TopBar } from "@/components/TopBar";
import { LoadingState } from "@/components/ui/PageState";
import {
  approvePurchaseOrder,
  confirmGoodsReceipt,
  createGoodsReceipt,
  createSupplierInvoice,
  fetchPurchaseOrder,
  postSupplierInvoice,
  sendPurchaseOrder,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function PurchaseOrderDetailPage() {
  const { id } = useParams();
  const orderId = String(id || "");
  const router = useRouter();
  const [order, setOrder] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    if (!orderId) return;
    setLoading(true);
    fetchPurchaseOrder(orderId)
      .then(setOrder)
      .catch(async (e) => swal.error("Error", getErrorMessage(e)))
      .finally(() => setLoading(false));
  }, [orderId]);

  useEffect(() => {
    load();
  }, [load]);

  const run = async (fn: () => Promise<void>, okMsg: string) => {
    setBusy(true);
    try {
      await fn();
      await swal.toast(okMsg, "success");
      load();
    } catch (e) {
      await swal.error("Operación fallida", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onApprove = () =>
    run(async () => {
      await approvePurchaseOrder(orderId);
    }, "Orden aprobada");

  const onSend = () =>
    run(async () => {
      await sendPurchaseOrder(orderId);
    }, "Marcada como enviada");

  const onReceive = async () => {
    if (!order) return;
    const lines = (order.lines as Record<string, unknown>[]) || [];
    const ok = await swal.confirm(
      "Recibir mercancía",
      "Se registrará recepción de las cantidades pendientes y se actualizará el inventario.",
      "Recibir y confirmar"
    );
    if (!ok) return;
    setBusy(true);
    try {
      const receiptLines = lines
        .map((ln) => {
          const q = parseFloat(String(ln.quantity || 0)) || 0;
          const rec = parseFloat(String(ln.quantity_received || 0)) || 0;
          const pending = q - rec;
          if (pending <= 0) return null;
          return {
            purchase_order_line: ln.id,
            product: ln.product,
            quantity_ordered: String(q),
            quantity_received: String(pending),
            unit_cost: String(ln.unit_cost || 0),
          };
        })
        .filter(Boolean);
      if (!receiptLines.length) {
        await swal.info("Nada pendiente", "No hay cantidades por recibir.");
        return;
      }
      const today = new Date().toISOString().slice(0, 10);
      const receipt = await createGoodsReceipt({
        purchase_order: orderId,
        warehouse: order.warehouse,
        receipt_date: today,
        lines: receiptLines,
      });
      await confirmGoodsReceipt(String(receipt.id));
      await swal.success("Recepción confirmada", "Inventario actualizado.");
      load();
    } catch (e) {
      await swal.error("Recepción fallida", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onInvoice = async () => {
    if (!order) return;
    const ok = await swal.confirm(
      "Registrar factura proveedor",
      "Se creará y contabilizará la factura (genera CxP).",
      "Contabilizar"
    );
    if (!ok) return;
    setBusy(true);
    try {
      const today = new Date().toISOString().slice(0, 10);
      const inv = await createSupplierInvoice({
        supplier: order.supplier,
        purchase_order: orderId,
        number: `FAC-${String(order.number || orderId).slice(0, 20)}`,
        issue_date: today,
        currency: order.currency || "USD",
        subtotal: order.subtotal || order.total,
        tax_total: order.tax_total || 0,
        total: order.total,
        notes: `Factura OC ${order.number}`,
      });
      await postSupplierInvoice(String(inv.id));
      await swal.success("Factura contabilizada", "Revisa Cuentas por pagar.");
      load();
    } catch (e) {
      await swal.error("Factura fallida", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <>
        <TopBar title="Orden de compra" />
        <div className="p-6">
          <LoadingState />
        </div>
      </>
    );
  }
  if (!order) {
    return (
      <>
        <TopBar title="Orden de compra" />
        <div className="p-6 text-sm font-medium text-red-600">No encontrada</div>
      </>
    );
  }

  const status = String(order.status || "");
  const lines = (order.lines as Record<string, unknown>[]) || [];
  const canApprove = status === "draft" || status === "pending_approval";
  const canSend = status === "approved";
  const canReceive = ["approved", "sent", "partially_received"].includes(status);
  const canInvoice = ["received", "partially_received", "sent", "approved"].includes(status);

  return (
    <>
      <TopBar title={`OC ${order.number || ""}`} />
      <div className="p-6 max-w-3xl space-y-4">
        <button type="button" className="text-sm font-semibold text-gray-500" onClick={() => router.push("/purchasing")}>
          ← Órdenes
        </button>

        <div className="sige-card p-5 grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div>
            <div className="sige-label">Estado</div>
            <div className="font-bold">{status}</div>
          </div>
          <div>
            <div className="sige-label">Proveedor</div>
            <div className="font-bold text-sm">{String(order.supplier_name || order.supplier)}</div>
          </div>
          <div>
            <div className="sige-label">Total</div>
            <div className="font-bold">
              {String(order.currency || "USD")} {String(order.total)}
            </div>
          </div>
          <div>
            <div className="sige-label">Fecha</div>
            <div className="font-bold text-sm">{String(order.order_date)}</div>
          </div>
        </div>

        <div className="sige-card overflow-hidden">
          <div className="sige-card-header">Líneas</div>
          <table className="min-w-full text-sm">
            <thead className="bg-gray-50 text-left text-gray-500">
              <tr>
                <th className="px-4 py-2 font-bold">SKU</th>
                <th className="px-4 py-2 font-bold">Cant.</th>
                <th className="px-4 py-2 font-bold">Recibido</th>
                <th className="px-4 py-2 font-bold">Costo</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {lines.map((ln, i) => (
                <tr key={i}>
                  <td className="px-4 py-2 font-semibold">{String(ln.product_sku || ln.product)}</td>
                  <td className="px-4 py-2">{String(ln.quantity)}</td>
                  <td className="px-4 py-2">{String(ln.quantity_received || 0)}</td>
                  <td className="px-4 py-2 font-bold">{String(ln.unit_cost)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="flex flex-wrap gap-2">
          {canApprove && (
            <button type="button" disabled={busy} onClick={onApprove} className="sige-btn-primary">
              Aprobar
            </button>
          )}
          {canSend && (
            <button type="button" disabled={busy} onClick={onSend} className="sige-btn-ghost">
              Marcar enviada
            </button>
          )}
          {canReceive && (
            <button type="button" disabled={busy} onClick={onReceive} className="sige-btn-dark">
              Recibir mercancía
            </button>
          )}
          {canInvoice && (
            <button type="button" disabled={busy} onClick={onInvoice} className="sige-btn-ghost">
              Factura proveedor → CxP
            </button>
          )}
        </div>
      </div>
    </>
  );
}
