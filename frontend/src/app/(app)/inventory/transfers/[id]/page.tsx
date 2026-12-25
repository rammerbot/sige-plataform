"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { TopBar } from "@/components/TopBar";
import { LoadingState } from "@/components/ui/PageState";
import { confirmStockTransfer, fetchStockTransfer } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function TransferDetailPage() {
  const { id } = useParams();
  const tid = String(id || "");
  const router = useRouter();
  const [tr, setTr] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    if (!tid) return;
    setLoading(true);
    fetchStockTransfer(tid)
      .then(setTr)
      .catch(async (e) => swal.error("Error", getErrorMessage(e)))
      .finally(() => setLoading(false));
  }, [tid]);

  useEffect(() => {
    load();
  }, [load]);

  const onConfirm = async () => {
    const ok = await swal.confirm(
      "Confirmar transferencia",
      "Descontará stock del origen e ingresará en destino (no es compra ni venta).",
      "Confirmar"
    );
    if (!ok) return;
    setBusy(true);
    try {
      await confirmStockTransfer(tid);
      await swal.success("Transferencia confirmada");
      load();
    } catch (e) {
      await swal.error("Falló", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <>
        <TopBar title="Transferencia" />
        <div className="p-6"><LoadingState /></div>
      </>
    );
  }
  if (!tr) {
    return (
      <>
        <TopBar title="Transferencia" />
        <div className="p-6 text-sm text-red-600 font-medium">No encontrada</div>
      </>
    );
  }

  const lines = (tr.lines as Record<string, unknown>[]) || [];
  const status = String(tr.status || "");

  return (
    <>
      <TopBar title={`Transferencia ${tr.number || ""}`} />
      <div className="p-6 max-w-2xl space-y-4">
        <button type="button" className="text-sm font-semibold text-gray-500" onClick={() => router.push("/inventory/transfers")}>
          ← Listado
        </button>
        <div className="sige-card p-5 grid grid-cols-2 gap-3">
          <div>
            <div className="sige-label">Estado</div>
            <div className="font-bold">{status}</div>
          </div>
          <div>
            <div className="sige-label">Fecha</div>
            <div className="font-bold text-sm">{String(tr.transfer_date)}</div>
          </div>
          <div>
            <div className="sige-label">Origen</div>
            <div className="font-bold text-sm">{String(tr.warehouse_from)}</div>
          </div>
          <div>
            <div className="sige-label">Destino</div>
            <div className="font-bold text-sm">{String(tr.warehouse_to)}</div>
          </div>
        </div>
        <div className="sige-card overflow-hidden">
          <div className="sige-card-header">Líneas</div>
          <table className="min-w-full text-sm">
            <thead className="bg-gray-50 text-left text-gray-500">
              <tr>
                <th className="px-4 py-2 font-bold">Producto</th>
                <th className="px-4 py-2 font-bold">Cant.</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {lines.map((ln, i) => (
                <tr key={i}>
                  <td className="px-4 py-2 font-semibold">{String(ln.product)}</td>
                  <td className="px-4 py-2">{String(ln.quantity)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {status === "draft" && (
          <button type="button" disabled={busy} onClick={onConfirm} className="sige-btn-primary">
            Confirmar transferencia
          </button>
        )}
      </div>
    </>
  );
}
