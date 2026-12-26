"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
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
  rejectCashSession,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";
import { useExchangeRate } from "@/lib/useExchangeRate";
import { DualAmount } from "@/components/ui/DualAmount";
import { FreezeRateBar } from "@/components/ui/FreezeRateBar";

type Session = Record<string, unknown> & {
  id?: string;
  status?: string;
  summary?: Record<string, unknown>;
  movements?: Record<string, unknown>[];
  difference?: string | number | null;
  expected_cash?: string | number;
  counted_cash?: string | number | null;
  difference_reason?: string;
  cash_register_code?: string;
  currency?: string;
  opening_amount?: string | number;
  opened_at?: string;
  closed_at?: string;
  opened_by_name?: string;
  closed_by_name?: string;
  approved_by_name?: string;
  notes?: string;
};

const STATUS_LABEL: Record<string, string> = {
  open: "Abierta",
  closed: "Cerrada",
  approved: "Aprobada",
};

const STATUS_COLOR: Record<string, string> = {
  open: "bg-emerald-100 text-emerald-800",
  closed: "bg-amber-100 text-amber-800",
  approved: "bg-sky-100 text-sky-800",
};

const MOV_LABELS: Record<string, string> = {
  sale_cash: "Venta efectivo",
  sale_other: "Cobro no efectivo",
  in: "Entrada",
  out: "Salida",
  withdrawal: "Retiro",
  expense: "Gasto",
  refund: "Reembolso",
  adjustment: "Ajuste",
};

function money(v: unknown, currency = "VES") {
  const n = Number(v ?? 0);
  return `${n.toLocaleString("es-VE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${currency}`;
}

export default function CashPage() {
  const { companyId } = useAuth();
  const { rate, mode, setMode, setRate, loading: rateLoading, meta: rateMeta, loadBcv } = useExchangeRate();
  const [registers, setRegisters] = useState<Record<string, unknown>[]>([]);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [registerId, setRegisterId] = useState("");
  const [openingAmount, setOpeningAmount] = useState("0");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [movType, setMovType] = useState("in");
  const [movAmount, setMovAmount] = useState("");
  const [movNotes, setMovNotes] = useState("");

  // Cierre
  const [closeOpen, setCloseOpen] = useState(false);
  const [countedCash, setCountedCash] = useState("0");
  const [diffReason, setDiffReason] = useState("");
  const [sessionToClose, setSessionToClose] = useState<string | null>(null);

  // Aprobación / rechazo
  const [approveOpen, setApproveOpen] = useState(false);
  const [rejectOpen, setRejectOpen] = useState(false);
  const [sessionToReview, setSessionToReview] = useState<string | null>(null);
  const [approveNotes, setApproveNotes] = useState("");
  const [rejectReason, setRejectReason] = useState("");

  const [selectedId, setSelectedId] = useState<string | null>(null);

  const load = useCallback(() => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([fetchCashRegisters(), fetchCashSessions()])
      .then(([regs, sess]) => {
        const r = regs as Record<string, unknown>[];
        setRegisters(r);
        if (!registerId && r[0]?.id) setRegisterId(String(r[0].id));
        setSessions(sess as Session[]);
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  }, [companyId, registerId]);

  useEffect(() => {
    load();
  }, [load]);

  const openSession = useMemo(
    () => sessions.find((s) => String(s.status) === "open"),
    [sessions]
  );

  const selected = useMemo(
    () => sessions.find((s) => String(s.id) === selectedId) || openSession,
    [sessions, selectedId, openSession]
  );

  const expectedPreview = useMemo(() => {
    if (!selected) return null;
    const summary = selected.summary as Record<string, unknown> | undefined;
    if (summary?.expected_cash != null) return Number(summary.expected_cash);
    return Number(selected.expected_cash ?? 0);
  }, [selected]);

  const diffPreview = useMemo(() => {
    if (expectedPreview == null) return null;
    const counted = Number(countedCash || 0);
    return counted - expectedPreview;
  }, [countedCash, expectedPreview]);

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
      await swal.toast("Sesión de caja abierta");
      setSuccess("Sesión abierta correctamente");
      load();
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onMovement = async () => {
    if (!openSession?.id) return;
    setBusy(true);
    setError(null);
    try {
      await cashSessionMovement(String(openSession.id), {
        movement_type: movType,
        amount: movAmount,
        notes: movNotes,
      });
      await swal.toast("Movimiento registrado");
      setMovAmount("");
      setMovNotes("");
      load();
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const startClose = (id: string) => {
    setSessionToClose(id);
    const sess = sessions.find((s) => String(s.id) === id);
    const exp =
      Number((sess?.summary as Record<string, unknown>)?.expected_cash) ||
      Number(sess?.expected_cash) ||
      0;
    setCountedCash(String(exp));
    setDiffReason("");
    setCloseOpen(true);
  };

  const onClose = async () => {
    if (!sessionToClose) return;
    setBusy(true);
    setError(null);
    try {
      await closeCashSession(sessionToClose, {
        counted_cash: countedCash,
        difference_reason: diffReason,
      });
      await swal.toast("Sesión cerrada");
      setCloseOpen(false);
      setSuccess("Cierre registrado. Pendiente de aprobación si hay diferencia.");
      load();
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const startApprove = (id: string) => {
    setSessionToReview(id);
    setApproveNotes("");
    setApproveOpen(true);
  };

  const onApprove = async () => {
    if (!sessionToReview) return;
    setBusy(true);
    setError(null);
    try {
      await approveCashSession(sessionToReview, { notes: approveNotes });
      await swal.toast("Sesión aprobada");
      setApproveOpen(false);
      setSuccess("Cierre de caja aprobado");
      load();
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const startReject = (id: string) => {
    setSessionToReview(id);
    setRejectReason("");
    setRejectOpen(true);
  };

  const onReject = async () => {
    if (!sessionToReview) return;
    if (!rejectReason.trim()) {
      setError("Debe indicar el motivo del rechazo");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await rejectCashSession(sessionToReview, rejectReason);
      await swal.toast("Cierre rechazado – sesión reabierta");
      setRejectOpen(false);
      setSuccess("Cierre rechazado. La sesión volvió a estado abierto.");
      load();
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  if (loading && sessions.length === 0) {
    return (
      <div>
        <TopBar title="Caja" />
      <div className="px-6 pt-4">
        <FreezeRateBar />
      </div>
        <LoadingState message="Cargando cajas y sesiones…" />
      </div>
    );
  }

  if (error && sessions.length === 0 && registers.length === 0) {
    return (
      <div>
        <TopBar title="Caja" />
        <ErrorState message={error} onRetry={load} />
      </div>
    );
  }

  const currency = String(selected?.currency || openSession?.currency || "VES");

  return (
    <div className="space-y-6">
      <TopBar title="Control de caja" subtitle="Apertura, movimientos, cierre y aprobación" />

      {error && <Alert variant="error" onClose={() => setError(null)}>{error}</Alert>}
      {success && <Alert variant="success" onClose={() => setSuccess(null)}>{success}</Alert>}

      {/* Apertura */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-lg font-semibold text-slate-800">Apertura de sesión</h2>
        {openSession ? (
          <p className="text-sm text-emerald-700">
            Hay una sesión <strong>abierta</strong>
            {openSession.cash_register_code ? ` en ${openSession.cash_register_code}` : ""}.
            Esperado actual:{" "}
            <DualAmount
              amount={(openSession.summary as Record<string, unknown>)?.expected_cash ?? openSession.expected_cash}
              currency={currency}
              rate={rate}
              className="inline-block"
              compact
            />
          </p>
        ) : (
          <div className="flex flex-wrap items-end gap-3">
            <label className="flex flex-col text-sm">
              <span className="mb-1 text-slate-600">Caja</span>
              <select
                className="rounded-lg border border-slate-300 px-3 py-2"
                value={registerId}
                onChange={(e) => setRegisterId(e.target.value)}
              >
                {registers.map((r) => (
                  <option key={String(r.id)} value={String(r.id)}>
                    {String(r.code)} – {String(r.name)}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col text-sm">
              <span className="mb-1 text-slate-600">Monto apertura</span>
              <input
                type="number"
                step="0.01"
                className="w-36 rounded-lg border border-slate-300 px-3 py-2"
                value={openingAmount}
                onChange={(e) => setOpeningAmount(e.target.value)}
              />
            </label>
            <button
              type="button"
              disabled={busy || !registerId}
              onClick={onOpen}
              className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              Abrir caja
            </button>
          </div>
        )}
      </section>

      {/* Movimientos (solo sesión abierta) */}
      {openSession && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 text-lg font-semibold text-slate-800">Movimientos de jornada</h2>
          <div className="flex flex-wrap items-end gap-3">
            <label className="flex flex-col text-sm">
              <span className="mb-1 text-slate-600">Tipo</span>
              <select
                className="rounded-lg border border-slate-300 px-3 py-2"
                value={movType}
                onChange={(e) => setMovType(e.target.value)}
              >
                <option value="in">Entrada</option>
                <option value="out">Salida</option>
                <option value="withdrawal">Retiro</option>
                <option value="expense">Gasto</option>
                <option value="refund">Reembolso</option>
                <option value="adjustment">Ajuste</option>
              </select>
            </label>
            <label className="flex flex-col text-sm">
              <span className="mb-1 text-slate-600">Monto</span>
              <input
                type="number"
                step="0.01"
                className="w-36 rounded-lg border border-slate-300 px-3 py-2"
                value={movAmount}
                onChange={(e) => setMovAmount(e.target.value)}
              />
            </label>
            <label className="flex flex-col text-sm">
              <span className="mb-1 text-slate-600">Notas</span>
              <input
                className="w-56 rounded-lg border border-slate-300 px-3 py-2"
                value={movNotes}
                onChange={(e) => setMovNotes(e.target.value)}
              />
            </label>
            <button
              type="button"
              disabled={busy || !movAmount}
              onClick={onMovement}
              className="rounded-lg bg-slate-800 px-4 py-2 text-sm font-medium text-white hover:bg-slate-900 disabled:opacity-50"
            >
              Registrar
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => startClose(String(openSession.id))}
              className="rounded-lg bg-amber-600 px-4 py-2 text-sm font-medium text-white hover:bg-amber-700 disabled:opacity-50"
            >
              Cerrar caja
            </button>
          </div>
        </section>
      )}

      {/* Detalle de sesión seleccionada / abierta */}
      {selected && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold text-slate-800">
              Detalle de sesión
              <span
                className={`ml-2 rounded-full px-2.5 py-0.5 text-xs font-medium ${
                  STATUS_COLOR[String(selected.status)] || "bg-slate-100"
                }`}
              >
                {STATUS_LABEL[String(selected.status)] || String(selected.status)}
              </span>
            </h2>
            <div className="flex gap-2">
              {String(selected.status) === "closed" && (
                <>
                  <button
                    type="button"
                    className="rounded-lg bg-sky-600 px-3 py-1.5 text-sm text-white hover:bg-sky-700"
                    onClick={() => startApprove(String(selected.id))}
                  >
                    Aprobar cierre
                  </button>
                  <button
                    type="button"
                    className="rounded-lg border border-red-300 px-3 py-1.5 text-sm text-red-700 hover:bg-red-50"
                    onClick={() => startReject(String(selected.id))}
                  >
                    Rechazar cierre
                  </button>
                </>
              )}
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Kpi label="Apertura" value={money(selected.opening_amount, currency)} />
            <Kpi
              label="Esperado"
              value={money(
                (selected.summary as Record<string, unknown>)?.expected_cash ??
                  selected.expected_cash,
                currency
              )}
            />
            <Kpi
              label="Contado"
              value={
                selected.counted_cash != null
                  ? money(selected.counted_cash, currency)
                  : "—"
              }
            />
            <Kpi
              label="Diferencia"
              value={
                selected.difference != null
                  ? money(selected.difference, currency)
                  : "—"
              }
              accent={
                selected.difference != null && Number(selected.difference) !== 0
                  ? "text-amber-700"
                  : undefined
              }
            />
          </div>

          {selected.difference_reason && (
            <p className="mt-3 text-sm text-slate-600">
              <span className="font-medium">Motivo diferencia:</span>{" "}
              {selected.difference_reason}
            </p>
          )}

          <div className="mt-4 overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-slate-500">
                <tr>
                  <th className="py-2 pr-3">Tipo</th>
                  <th className="py-2 pr-3">Monto</th>
                  <th className="py-2 pr-3">Ref.</th>
                  <th className="py-2 pr-3">Notas</th>
                  <th className="py-2">Fecha</th>
                </tr>
              </thead>
              <tbody>
                {(selected.movements || []).map((m) => (
                  <tr key={String(m.id)} className="border-b border-slate-100">
                    <td className="py-2 pr-3">
                      {MOV_LABELS[String(m.movement_type)] ||
                        String(m.movement_type_display || m.movement_type)}
                      {!m.affects_cash && (
                        <span className="ml-1 text-xs text-slate-400">(no efectivo)</span>
                      )}
                    </td>
                    <td className="py-2 pr-3 font-medium">
                      {money(m.amount, String(m.currency || currency))}
                    </td>
                    <td className="py-2 pr-3 text-slate-500">{String(m.reference || "—")}</td>
                    <td className="py-2 pr-3 text-slate-500">{String(m.notes || "—")}</td>
                    <td className="py-2 text-slate-500">
                      {m.created_at
                        ? new Date(String(m.created_at)).toLocaleString("es-VE")
                        : "—"}
                    </td>
                  </tr>
                ))}
                {(selected.movements || []).length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-4 text-center text-slate-400">
                      Sin movimientos
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Historial de sesiones */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-lg font-semibold text-slate-800">Historial de sesiones</h2>
        <div className="overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-slate-500">
              <tr>
                <th className="py-2 pr-3">Caja</th>
                <th className="py-2 pr-3">Estado</th>
                <th className="py-2 pr-3">Apertura</th>
                <th className="py-2 pr-3">Esperado</th>
                <th className="py-2 pr-3">Contado</th>
                <th className="py-2 pr-3">Diferencia</th>
                <th className="py-2 pr-3">Abierta</th>
                <th className="py-2">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {sessions.map((s) => (
                <tr
                  key={String(s.id)}
                  className={`border-b border-slate-100 ${
                    selectedId === String(s.id) ? "bg-slate-50" : ""
                  }`}
                >
                  <td className="py-2 pr-3">{String(s.cash_register_code || s.cash_register || "—")}</td>
                  <td className="py-2 pr-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                        STATUS_COLOR[String(s.status)] || "bg-slate-100"
                      }`}
                    >
                      {STATUS_LABEL[String(s.status)] || String(s.status)}
                    </span>
                  </td>
                  <td className="py-2 pr-3">{money(s.opening_amount, String(s.currency || "VES"))}</td>
                  <td className="py-2 pr-3">
                    {money(
                      (s.summary as Record<string, unknown>)?.expected_cash ?? s.expected_cash,
                      String(s.currency || "VES")
                    )}
                  </td>
                  <td className="py-2 pr-3">
                    {s.counted_cash != null
                      ? money(s.counted_cash, String(s.currency || "VES"))
                      : "—"}
                  </td>
                  <td className="py-2 pr-3">
                    {s.difference != null ? (
                      <span
                        className={
                          Number(s.difference) !== 0 ? "font-medium text-amber-700" : ""
                        }
                      >
                        {money(s.difference, String(s.currency || "VES"))}
                      </span>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="py-2 pr-3 text-slate-500">
                    {s.opened_at
                      ? new Date(String(s.opened_at)).toLocaleString("es-VE")
                      : "—"}
                  </td>
                  <td className="py-2">
                    <button
                      type="button"
                      className="text-sm text-sky-700 hover:underline"
                      onClick={() => setSelectedId(String(s.id))}
                    >
                      Ver
                    </button>
                    {String(s.status) === "open" && (
                      <button
                        type="button"
                        className="ml-2 text-sm text-amber-700 hover:underline"
                        onClick={() => startClose(String(s.id))}
                      >
                        Cerrar
                      </button>
                    )}
                    {String(s.status) === "closed" && (
                      <>
                        <button
                          type="button"
                          className="ml-2 text-sm text-sky-700 hover:underline"
                          onClick={() => startApprove(String(s.id))}
                        >
                          Aprobar
                        </button>
                        <button
                          type="button"
                          className="ml-2 text-sm text-red-600 hover:underline"
                          onClick={() => startReject(String(s.id))}
                        >
                          Rechazar
                        </button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
              {sessions.length === 0 && (
                <tr>
                  <td colSpan={8} className="py-6 text-center text-slate-400">
                    No hay sesiones registradas
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Dialog cierre */}
      <ConfirmDialog
        open={closeOpen}
        title="Cerrar sesión de caja"
        confirmLabel={busy ? "Cerrando…" : "Confirmar cierre"}
        onConfirm={onClose}
        onCancel={() => setCloseOpen(false)}
        confirmDisabled={busy}
      >
        <div className="space-y-3 text-sm">
          <p>
            Efectivo esperado (sistema):{" "}
            <strong>{money(expectedPreview, currency)}</strong>
          </p>
          <label className="flex flex-col">
            <span className="mb-1 text-slate-600">Efectivo contado *</span>
            <input
              type="number"
              step="0.01"
              className="rounded-lg border border-slate-300 px-3 py-2"
              value={countedCash}
              onChange={(e) => setCountedCash(e.target.value)}
            />
          </label>
          {diffPreview != null && (
            <p
              className={
                diffPreview !== 0 ? "font-medium text-amber-700" : "text-emerald-700"
              }
            >
              Diferencia: {money(diffPreview, currency)}
              {diffPreview !== 0 ? " — se requiere motivo" : " (cuadrada)"}
            </p>
          )}
          <label className="flex flex-col">
            <span className="mb-1 text-slate-600">
              Motivo de la diferencia {diffPreview !== 0 ? "*" : "(opcional)"}
            </span>
            <textarea
              className="rounded-lg border border-slate-300 px-3 py-2"
              rows={2}
              value={diffReason}
              onChange={(e) => setDiffReason(e.target.value)}
              placeholder="Obligatorio si hay sobrante o faltante"
            />
          </label>
        </div>
      </ConfirmDialog>

      {/* Dialog aprobar */}
      <ConfirmDialog
        open={approveOpen}
        title="Aprobar cierre de caja"
        confirmLabel={busy ? "Aprobando…" : "Aprobar"}
        onConfirm={onApprove}
        onCancel={() => setApproveOpen(false)}
        confirmDisabled={busy}
      >
        <div className="space-y-3 text-sm">
          <p>Confirma la aprobación del cierre. Quedará registrado en auditoría.</p>
          <label className="flex flex-col">
            <span className="mb-1 text-slate-600">Notas (opcional)</span>
            <textarea
              className="rounded-lg border border-slate-300 px-3 py-2"
              rows={2}
              value={approveNotes}
              onChange={(e) => setApproveNotes(e.target.value)}
            />
          </label>
        </div>
      </ConfirmDialog>

      {/* Dialog rechazar */}
      <ConfirmDialog
        open={rejectOpen}
        title="Rechazar cierre"
        confirmLabel={busy ? "Rechazando…" : "Rechazar y reabrir"}
        onConfirm={onReject}
        onCancel={() => setRejectOpen(false)}
        confirmDisabled={busy}
        danger
      >
        <div className="space-y-3 text-sm">
          <p>
            La sesión volverá a estado <strong>abierta</strong> para corregir el conteo o
            los movimientos.
          </p>
          <label className="flex flex-col">
            <span className="mb-1 text-slate-600">Motivo del rechazo *</span>
            <textarea
              className="rounded-lg border border-slate-300 px-3 py-2"
              rows={2}
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              placeholder="Obligatorio"
            />
          </label>
        </div>
      </ConfirmDialog>
    </div>
  );
}

function Kpi({
  label,
  value,
  accent,
}: {
  label: string;
  value: string;
  accent?: string;
}) {
  return (
    <div className="rounded-lg border border-slate-100 bg-slate-50 px-3 py-2">
      <div className="text-xs uppercase tracking-wide text-slate-500">{label}</div>
      <div className={`mt-0.5 text-base font-semibold ${accent || "text-slate-800"}`}>
        {value}
      </div>
    </div>
  );
}
