"use client";

import { useCallback, useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { Alert } from "@/components/ui/Alert";
import { useAuth } from "@/context/AuthContext";
import {
  cancelReconciliation,
  completeReconciliation,
  createReconciliation,
  fetchFinancialAccounts,
  fetchReconciliationMovements,
  fetchReconciliationSummary,
  fetchReconciliations,
  markAllReconciliation,
  markReconciliationMovements,
  refreshReconciliation,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { useExchangeRate } from "@/lib/useExchangeRate";
import { DualAmount } from "@/components/ui/DualAmount";
import { FreezeRateBar } from "@/components/ui/FreezeRateBar";

type Account = { id: string; code?: string; name?: string; currency?: string; balance?: string };
type Movement = {
  id: string;
  movement_type: string;
  amount: string;
  movement_date: string;
  reference?: string;
  notes?: string;
  is_reconciled?: boolean;
};
type Rec = {
  id: string;
  account: string;
  period_start: string;
  period_end: string;
  statement_balance: string;
  system_balance: string;
  difference: string;
  status: string;
};

export default function ReconciliationsPage() {
  const { companyId } = useAuth() as { companyId?: string | null };
  const [accounts, setAccounts] = useState<Account[]>([]);
  const { rate, mode, setMode, setRate, loading: rateLoading, meta: rateMeta } = useExchangeRate();
  const [list, setList] = useState<Rec[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [summary, setSummary] = useState<Record<string, unknown> | null>(null);
  const [movements, setMovements] = useState<Movement[]>([]);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);

  // form nueva
  const [accountId, setAccountId] = useState("");
  const [periodStart, setPeriodStart] = useState("");
  const [periodEnd, setPeriodEnd] = useState("");
  const [statementBal, setStatementBal] = useState("");

  const reloadList = useCallback(() => {
    fetchReconciliations()
      .then((data) => setList((data as Rec[]) || []))
      .catch(() => setList([]));
  }, []);

  const loadActive = useCallback(async (id: string) => {
    setBusy(true);
    setError(null);
    try {
      const [sum, movs] = await Promise.all([
        fetchReconciliationSummary(id),
        fetchReconciliationMovements(id),
      ]);
      setSummary(sum as Record<string, unknown>);
      setMovements((movs as Movement[]) || []);
      setSelected(new Set());
      setActiveId(id);
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    if (!companyId) return;
    fetchFinancialAccounts()
      .then((a) => {
        const arr = (a as Account[]) || [];
        setAccounts(arr);
        if (arr[0]?.id) setAccountId(arr[0].id);
      })
      .catch(() => {});
    reloadList();
  }, [companyId, reloadList]);

  const startRec = async () => {
    if (!accountId || !periodStart || !periodEnd) {
      setError("Cuenta y período son requeridos");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const rec = (await createReconciliation({
        account: accountId,
        period_start: periodStart,
        period_end: periodEnd,
        statement_balance: statementBal || "0",
      })) as Rec;
      setStatus(`Conciliación ${rec.id.slice(0, 8)} iniciada`);
      reloadList();
      await loadActive(rec.id);
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const toggle = (id: string) => {
    setSelected((prev) => {
      const n = new Set(prev);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });
  };

  const markSelected = async (reconciled: boolean) => {
    if (!activeId || selected.size === 0) return;
    setBusy(true);
    try {
      await markReconciliationMovements(activeId, Array.from(selected), reconciled);
      await loadActive(activeId);
      setStatus(reconciled ? "Movimientos marcados" : "Movimientos desmarcados");
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const doMarkAll = async () => {
    if (!activeId) return;
    setBusy(true);
    try {
      await markAllReconciliation(activeId);
      await loadActive(activeId);
      setStatus("Todos marcados como conciliados");
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const doRefresh = async () => {
    if (!activeId) return;
    setBusy(true);
    try {
      await refreshReconciliation(activeId, statementBal || undefined);
      await loadActive(activeId);
      reloadList();
      setStatus("Saldos recalculados");
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const doComplete = async (force = false) => {
    if (!activeId) return;
    setBusy(true);
    try {
      await completeReconciliation(activeId, { force });
      await loadActive(activeId);
      reloadList();
      setStatus(force ? "Completada (forzada)" : "Conciliación completada");
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const doCancel = async () => {
    if (!activeId) return;
    setBusy(true);
    try {
      await cancelReconciliation(activeId, "Cancelada desde UI");
      setActiveId(null);
      setSummary(null);
      setMovements([]);
      reloadList();
      setStatus("Conciliación cancelada");
    } catch (e) {
      setError(getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <TopBar title="Conciliación bancaria" />
      <div className="px-6 pt-3 flex flex-wrap items-center gap-3 text-sm">
        <span className="font-semibold text-gray-600">Tasa:</span>
        <select className="sige-input !w-auto !py-1 text-sm font-semibold" value={mode} onChange={(e) => setMode(e.target.value as "bcv" | "manual")}>
          <option value="bcv">BCV</option>
          <option value="manual">Manual</option>
        </select>
        {mode === "manual" && (
          <FreezeRateBar />
        )}
        <span className="text-xs text-gray-500 font-medium">
          {rateLoading ? "Cargando…" : rate > 0 ? `1 USD = ${rate.toLocaleString("es-VE")} Bs` : rateMeta || "Sin tasa"}
        </span>
      </div>
      <div className="mx-auto grid w-full max-w-7xl flex-1 grid-cols-1 gap-4 p-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-1">
          {error && (
            <Alert variant="error" onClose={() => setError(null)}>
              {error}
            </Alert>
          )}
          {status && (
            <Alert variant="success" onClose={() => setStatus("")}>
              {status}
            </Alert>
          )}

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="mb-3 text-sm font-semibold text-slate-700">Nueva conciliación</h2>
            <label className="mb-2 block text-xs text-slate-500">
              Cuenta
              <select
                className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-2 text-sm"
                value={accountId}
                onChange={(e) => setAccountId(e.target.value)}
              >
                {accounts.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.code} – {a.name} ({a.currency})
                  </option>
                ))}
              </select>
            </label>
            <div className="mb-2 grid grid-cols-2 gap-2">
              <label className="text-xs text-slate-500">
                Desde
                <input
                  type="date"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-2 text-sm"
                  value={periodStart}
                  onChange={(e) => setPeriodStart(e.target.value)}
                />
              </label>
              <label className="text-xs text-slate-500">
                Hasta
                <input
                  type="date"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-2 text-sm"
                  value={periodEnd}
                  onChange={(e) => setPeriodEnd(e.target.value)}
                />
              </label>
            </div>
            <label className="mb-3 block text-xs text-slate-500">
              Saldo extracto bancario
              <input
                type="number"
                step="0.01"
                className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-2 text-sm"
                value={statementBal}
                onChange={(e) => setStatementBal(e.target.value)}
                placeholder="0.00"
              />
            </label>
            <button
              type="button"
              disabled={busy}
              onClick={startRec}
              className="w-full rounded-lg bg-[#EF7522] py-2 text-sm font-medium text-white hover:bg-[#d9651a] disabled:opacity-50"
            >
              Iniciar
            </button>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="mb-2 text-sm font-semibold text-slate-700">Sesiones</h2>
            <ul className="max-h-64 space-y-1 overflow-auto text-sm">
              {list.length === 0 && (
                <li className="text-slate-400">Sin conciliaciones</li>
              )}
              {list.map((r) => (
                <li key={r.id}>
                  <button
                    type="button"
                    onClick={() => loadActive(r.id)}
                    className={`w-full rounded-md px-2 py-1.5 text-left hover:bg-orange-50 ${
                      activeId === r.id ? "bg-orange-50 font-medium" : ""
                    }`}
                  >
                    <span className="text-xs text-slate-500">{r.status}</span>
                    <br />
                    {r.period_start} → {r.period_end}
                    <br />
                    <span className="text-xs">
                      Diff {r.difference}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <div className="space-y-4 lg:col-span-2">
          {summary && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                ["Extracto", <DualAmount amount={summary.statement_balance} currency={accounts.find((a) => a.id === accountId)?.currency || "USD"} rate={rate} compact />],
                ["Sistema", <DualAmount amount={summary.system_balance} currency={accounts.find((a) => a.id === accountId)?.currency || "USD"} rate={rate} compact />],
                ["Diferencia", summary.difference],
                ["Pendientes", summary.movements_unreconciled],
              ].map(([label, val]) => (
                <div
                  key={String(label)}
                  className="rounded-xl border border-slate-200 bg-white p-3 shadow-sm"
                >
                  <div className="text-[11px] uppercase text-slate-400">{label}</div>
                  <div className="text-lg font-semibold text-slate-800">{String(val ?? "—")}</div>
                </div>
              ))}
            </div>
          )}

          {activeId && (
            <div className="flex flex-wrap gap-2">
              <button type="button" className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs text-white" onClick={() => markSelected(true)} disabled={busy}>
                Marcar seleccionados
              </button>
              <button type="button" className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs" onClick={() => markSelected(false)} disabled={busy}>
                Desmarcar
              </button>
              <button type="button" className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs" onClick={doMarkAll} disabled={busy}>
                Marcar todos
              </button>
              <button type="button" className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs" onClick={doRefresh} disabled={busy}>
                Recalcular
              </button>
              <button type="button" className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs text-white" onClick={() => doComplete(false)} disabled={busy}>
                Completar
              </button>
              <button type="button" className="rounded-lg bg-amber-600 px-3 py-1.5 text-xs text-white" onClick={() => doComplete(true)} disabled={busy}>
                Completar forzado
              </button>
              <button type="button" className="rounded-lg border border-red-300 px-3 py-1.5 text-xs text-red-600" onClick={doCancel} disabled={busy}>
                Cancelar sesión
              </button>
            </div>
          )}

          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2" />
                  <th className="px-3 py-2">Fecha</th>
                  <th className="px-3 py-2">Tipo</th>
                  <th className="px-3 py-2">Ref</th>
                  <th className="px-3 py-2">Monto</th>
                  <th className="px-3 py-2">Estado</th>
                </tr>
              </thead>
              <tbody>
                {movements.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-3 py-8 text-center text-slate-400">
                      {activeId ? "Sin movimientos en el período" : "Seleccione o inicie una conciliación"}
                    </td>
                  </tr>
                )}
                {movements.map((m) => (
                  <tr key={m.id} className="border-t border-slate-100">
                    <td className="px-3 py-2">
                      <input
                        type="checkbox"
                        checked={selected.has(m.id)}
                        onChange={() => toggle(m.id)}
                      />
                    </td>
                    <td className="px-3 py-2">{m.movement_date}</td>
                    <td className="px-3 py-2">{m.movement_type}</td>
                    <td className="px-3 py-2 text-xs text-slate-500">{m.reference || "—"}</td>
                    <td className="px-3 py-2 font-medium">{m.amount}</td>
                    <td className="px-3 py-2">
                      {m.is_reconciled ? (
                        <span className="text-xs text-emerald-600">Conciliado</span>
                      ) : (
                        <span className="text-xs text-amber-600">Pendiente</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
