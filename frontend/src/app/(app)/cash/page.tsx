"use client";

import { useCallback, useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { Alert } from "@/components/ui/Alert";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  approveCashSession,
  cashSessionMovement,
  closeCashSession,
  fetchCashRegisters,
  fetchCashSessions,
  openCashSession,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function CashPage() {
  const { companyId } = useAuth();
  const [registers, setRegisters] = useState<Record<string, unknown>[]>([]);
  const [sessions, setSessions] = useState<Record<string, unknown>[]>([]);
  const [registerId, setRegisterId] = useState("");
  const [openingAmount, setOpeningAmount] = useState("0");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [movType, setMovType] = useState("in");
  const [movAmount, setMovAmount] = useState("");
  const [movNotes, setMovNotes] = useState("");

  const [closeOpen, setCloseOpen] = useState(false);
  const [countedCash, setCountedCash] = useState("0");
  const [diffReason, setDiffReason] = useState("");
  const [sessionToClose, setSessionToClose] = useState<string | null>(null);

  const load = useCallback(() => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([fetchCashRegisters(), fetchCashSessions()])
      .then(([regs, sess]) => {
        const r = regs as Record<string, unknown>[];
        setRegisters(r);
        if (!registerId && r[0]?.id) setRegisterId(String(r[0].id));
        setSessions(sess as Record<string, unknown>[]);
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  }, [companyId, registerId]);

  useEffect(() => {
    load();
  }, [load]);

  const openSession = sessions.find((s) => String(s.status) === "open") as
    | Record<string, unknown>
    | undefined;

  const onOpen = async () => {
    setBusy(true);
    setError(null);
    setSuccess(null);
    try {
      await openCashSession({
        cash_register: registerId,
        opening_amount: openingAmount,
        currency: "VES",
      });
      await swal.toast("Sesión de caja abierta", "success");
      load();
    } catch (e) {
      await swal.error("No se pudo abrir la caja", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onMovement = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!openSession?.id) return;
    setBusy(true);
    setError(null);
    try {
      await cashSessionMovement(String(openSession.id), {
        movement_type: movType,
        amount: movAmount,
        notes: movNotes,
      });
      await swal.toast("Movimiento registrado", "success");
      setMovAmount("");
      setMovNotes("");
      load();
    } catch (err) {
      await swal.error("Movimiento fallido", getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const onClose = async () => {
    if (!sessionToClose) return;
    setBusy(true);
    setError(null);
    try {
      const s = await closeCashSession(sessionToClose, {
        counted_cash: countedCash,
        difference_reason: diffReason,
      });
      await swal.success(
        "Caja cerrada",
        `Diferencia: ${s.difference ?? "—"} · Esperado: ${s.expected_cash ?? "—"}`
      );
      setCloseOpen(false);
      setSessionToClose(null);
      load();
    } catch (e) {
      await swal.error("No se pudo cerrar", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onApprove = async (id: string) => {
    setBusy(true);
    setError(null);
    try {
      await approveCashSession(id);
      setSuccess("Sesión aprobada.");
      load();
    } catch (e) {
      setError(getErrorMessage(e, "No se pudo aprobar"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Caja" />
      <div className="p-6 space-y-4 max-w-4xl">
        {!companyId && (
          <Alert variant="warning">Selecciona una empresa para operar caja.</Alert>
        )}
        {error && <ErrorState message={error} onRetry={load} />}
        {success && (
          <Alert variant="success" onClose={() => setSuccess(null)}>
            {success}
          </Alert>
        )}
        {loading && <LoadingState />}

        {!loading && companyId && (
          <>
            {/* Abrir */}
            <div className="bg-white border border-gray-100 rounded-xl p-5 shadow-sm space-y-3">
              <h2 className="text-sm font-semibold text-gray-700">Abrir sesión</h2>
              {openSession ? (
                <Alert variant="info">
                  Ya hay una sesión abierta ({String(openSession.id).slice(0, 8)}…). Cierra
                  antes de abrir otra.
                </Alert>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
                  <div>
                    <label className="text-xs text-gray-600">Caja</label>
                    <select
                      className="mt-1 w-full border rounded-lg px-3 py-2 text-sm"
                      value={registerId}
                      onChange={(e) => setRegisterId(e.target.value)}
                    >
                      {registers.map((r) => (
                        <option key={String(r.id)} value={String(r.id)}>
                          {String(r.code || r.name)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="text-xs text-gray-600">Monto apertura</label>
                    <input
                      type="number"
                      step="any"
                      className="mt-1 w-full border rounded-lg px-3 py-2 text-sm"
                      value={openingAmount}
                      onChange={(e) => setOpeningAmount(e.target.value)}
                    />
                  </div>
                  <button
                    type="button"
                    disabled={busy || !registerId}
                    onClick={onOpen}
                    className="px-4 py-2 text-sm rounded-lg bg-[#EF7522] text-white hover:bg-[#d9651a] disabled:opacity-60"
                  >
                    Abrir caja
                  </button>
                </div>
              )}
            </div>

            {/* Sesión abierta */}
            {openSession && (
              <div className="bg-white border border-gray-100 rounded-xl p-5 shadow-sm space-y-4">
                <div className="flex flex-wrap gap-4 text-sm">
                  <div>
                    <span className="text-gray-500">Apertura:</span>{" "}
                    <strong>{String(openSession.opening_amount)}</strong>
                  </div>
                  <div>
                    <span className="text-gray-500">Esperado:</span>{" "}
                    <strong>{String(openSession.expected_cash ?? "—")}</strong>
                  </div>
                  <div>
                    <span className="text-gray-500">Moneda:</span>{" "}
                    {String(openSession.currency || "—")}
                  </div>
                </div>

                <form onSubmit={onMovement} className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end border-t pt-4">
                  <div>
                    <label className="text-xs text-gray-600">Tipo movimiento</label>
                    <select
                      className="mt-1 w-full border rounded-lg px-3 py-2 text-sm"
                      value={movType}
                      onChange={(e) => setMovType(e.target.value)}
                    >
                      <option value="in">Entrada</option>
                      <option value="out">Salida</option>
                      <option value="withdrawal">Retiro</option>
                      <option value="expense">Gasto</option>
                      <option value="adjustment">Ajuste</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-xs text-gray-600">Monto</label>
                    <input
                      type="number"
                      step="any"
                      required
                      className="mt-1 w-full border rounded-lg px-3 py-2 text-sm"
                      value={movAmount}
                      onChange={(e) => setMovAmount(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="text-xs text-gray-600">Notas</label>
                    <input
                      className="mt-1 w-full border rounded-lg px-3 py-2 text-sm"
                      value={movNotes}
                      onChange={(e) => setMovNotes(e.target.value)}
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={busy}
                    className="px-4 py-2 text-sm rounded-lg border border-gray-200 hover:bg-gray-50 disabled:opacity-60"
                  >
                    Registrar
                  </button>
                </form>

                <button
                  type="button"
                  className="px-4 py-2 text-sm rounded-lg bg-[#20272B] text-white"
                  onClick={() => {
                    setSessionToClose(String(openSession.id));
                    setCountedCash(String(openSession.expected_cash ?? openSession.opening_amount ?? "0"));
                    setCloseOpen(true);
                  }}
                >
                  Cerrar caja…
                </button>
              </div>
            )}

            {/* Historial */}
            <div className="bg-white border border-gray-100 rounded-xl overflow-hidden shadow-sm">
              <div className="px-4 py-3 border-b text-sm font-medium text-gray-600">
                Sesiones recientes
              </div>
              <table className="min-w-full text-sm">
                <thead className="bg-gray-50 text-left text-gray-500">
                  <tr>
                    <th className="px-4 py-2">Estado</th>
                    <th className="px-4 py-2">Apertura</th>
                    <th className="px-4 py-2">Esperado</th>
                    <th className="px-4 py-2">Contado</th>
                    <th className="px-4 py-2">Diferencia</th>
                    <th className="px-4 py-2">Acción</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {sessions.map((s) => (
                    <tr key={String(s.id)}>
                      <td className="px-4 py-2">{String(s.status)}</td>
                      <td className="px-4 py-2">{String(s.opening_amount)}</td>
                      <td className="px-4 py-2">{String(s.expected_cash ?? "—")}</td>
                      <td className="px-4 py-2">{String(s.counted_cash ?? "—")}</td>
                      <td className="px-4 py-2">{String(s.difference ?? "—")}</td>
                      <td className="px-4 py-2">
                        {String(s.status) === "closed" && (
                          <button
                            type="button"
                            className="text-xs text-[#EF7522] hover:underline"
                            onClick={() => onApprove(String(s.id))}
                          >
                            Aprobar
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                  {!sessions.length && (
                    <tr>
                      <td colSpan={6} className="px-4 py-8 text-center text-gray-400">
                        Sin sesiones
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>

      {closeOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-black/40" onClick={() => setCloseOpen(false)} />
          <div className="relative bg-white rounded-xl shadow-xl max-w-md w-full p-6 space-y-4">
            <h3 className="text-lg font-semibold">Cerrar caja</h3>
            <p className="text-sm text-gray-600">
              Ingresa el efectivo contado. El sistema calculará la diferencia (CA-09).
            </p>
            <div>
              <label className="text-xs text-gray-600">Efectivo contado *</label>
              <input
                type="number"
                step="any"
                className="mt-1 w-full border rounded-lg px-3 py-2 text-sm"
                value={countedCash}
                onChange={(e) => setCountedCash(e.target.value)}
              />
            </div>
            <div>
              <label className="text-xs text-gray-600">Motivo diferencia</label>
              <input
                className="mt-1 w-full border rounded-lg px-3 py-2 text-sm"
                value={diffReason}
                onChange={(e) => setDiffReason(e.target.value)}
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                className="px-4 py-2 text-sm border rounded-lg"
                onClick={() => setCloseOpen(false)}
              >
                Cancelar
              </button>
              <button
                type="button"
                className="px-4 py-2 text-sm rounded-lg bg-[#20272B] text-white"
                onClick={onClose}
                disabled={busy}
              >
                Cerrar sesión
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
