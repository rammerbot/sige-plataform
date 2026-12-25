"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { TopBar } from "@/components/TopBar";
import { LoadingState } from "@/components/ui/PageState";
import {
  approveStockCount,
  fetchStockCount,
  recordStockCountLine,
  submitStockCount,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function StockCountDetailPage() {
  const { id } = useParams();
  const cid = String(id || "");
  const router = useRouter();
  const [session, setSession] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [counts, setCounts] = useState<Record<string, string>>({});

  const load = useCallback(() => {
    if (!cid) return;
    setLoading(true);
    fetchStockCount(cid)
      .then((s) => {
        setSession(s);
        const map: Record<string, string> = {};
        for (const ln of (s.lines as Record<string, unknown>[]) || []) {
          map[String(ln.id)] =
            ln.counted_quantity != null ? String(ln.counted_quantity) : "";
        }
        setCounts(map);
      })
      .catch(async (e) => swal.error("Error", getErrorMessage(e)))
      .finally(() => setLoading(false));
  }, [cid]);

  useEffect(() => {
    load();
  }, [load]);

  const saveLine = async (lineId: string) => {
    const qty = counts[lineId];
    if (qty === "" || qty === undefined) {
      await swal.error("Indica cantidad contada");
      return;
    }
    setBusy(true);
    try {
      const s = await recordStockCountLine(cid, {
        line_id: lineId,
        counted_quantity: qty,
      });
      setSession(s);
      await swal.toast("Línea registrada", "success");
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onSubmit = async () => {
    const ok = await swal.confirm("Enviar a revisión", "La sesión pasará a estado revisión.", "Enviar");
    if (!ok) return;
    setBusy(true);
    try {
      await submitStockCount(cid);
      await swal.toast("Enviado a revisión", "success");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onApprove = async () => {
    const ok = await swal.confirm(
      "Aprobar y ajustar inventario",
      "Se generarán ajustes por diferencias (sobrantes/faltantes).",
      "Aprobar",
      true
    );
    if (!ok) return;
    setBusy(true);
    try {
      await approveStockCount(cid);
      await swal.success("Conteo aprobado", "Inventario ajustado.");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <>
        <TopBar title="Conteo físico" />
        <div className="p-6"><LoadingState /></div>
      </>
    );
  }
  if (!session) {
    return (
      <>
        <TopBar title="Conteo físico" />
        <div className="p-6 text-sm text-red-600">No encontrado</div>
      </>
    );
  }

  const status = String(session.status || "");
  const lines = (session.lines as Record<string, unknown>[]) || [];
  const canCount = ["open", "counting", "draft"].includes(status);
  const canSubmit = ["open", "counting"].includes(status);
  const canApprove = status === "review" || status === "counting";

  return (
    <>
      <TopBar title={`Conteo ${session.number || ""}`} />
      <div className="p-6 max-w-3xl space-y-4">
        <button type="button" className="text-sm font-semibold text-gray-500" onClick={() => router.push("/inventory/counts")}>
          ← Sesiones
        </button>
        <div className="sige-card p-4 flex flex-wrap gap-4 text-sm">
          <div><span className="sige-label">Estado</span><div className="font-bold">{status}</div></div>
          <div><span className="sige-label">Almacén</span><div className="font-bold">{String(session.warehouse_code || session.warehouse)}</div></div>
          <div><span className="sige-label">Fecha</span><div className="font-bold">{String(session.count_date)}</div></div>
        </div>

        <div className="sige-card overflow-hidden">
          <div className="sige-card-header">Líneas de conteo</div>
          <div className="divide-y divide-gray-100 max-h-[28rem] overflow-y-auto">
            {lines.map((ln) => (
              <div key={String(ln.id)} className="px-4 py-3 flex flex-wrap gap-3 items-center justify-between">
                <div className="min-w-0">
                  <div className="font-bold text-sm">{String(ln.product_sku)} · {String(ln.product_name || "")}</div>
                  <div className="text-xs font-medium text-gray-500">
                    Sistema: {String(ln.system_quantity)}
                    {ln.difference != null && ln.counted_quantity != null
                      ? ` · Dif: ${String(ln.difference)}`
                      : ""}
                  </div>
                </div>
                <div className="flex gap-2 items-center">
                  <input
                    type="number"
                    step="any"
                    className="sige-input !py-1.5 w-28 font-bold"
                    placeholder="Contado"
                    value={counts[String(ln.id)] ?? ""}
                    disabled={!canCount}
                    onChange={(e) =>
                      setCounts((prev) => ({ ...prev, [String(ln.id)]: e.target.value }))
                    }
                  />
                  {canCount && (
                    <button
                      type="button"
                      disabled={busy}
                      className="sige-btn-ghost text-xs"
                      onClick={() => saveLine(String(ln.id))}
                    >
                      Guardar
                    </button>
                  )}
                </div>
              </div>
            ))}
            {!lines.length && (
              <div className="p-8 text-center text-sm text-gray-400">Sin líneas (almacén vacío)</div>
            )}
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {canSubmit && (
            <button type="button" disabled={busy} onClick={onSubmit} className="sige-btn-ghost">
              Enviar a revisión
            </button>
          )}
          {canApprove && (
            <button type="button" disabled={busy} onClick={onApprove} className="sige-btn-primary">
              Aprobar y ajustar
            </button>
          )}
        </div>
      </div>
    </>
  );
}
