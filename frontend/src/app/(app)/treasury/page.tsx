"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  fetchFinancialAccounts,
  fetchFinancialMovements,
  postFinancialMovement,
  transferBetweenAccounts,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";
import { useExchangeRate } from "@/lib/useExchangeRate";
import { DualAmount } from "@/components/ui/DualAmount";
import { FreezeRateBar } from "@/components/ui/FreezeRateBar";

export default function TreasuryPage() {
  const { companyId } = useAuth();
  const { rate, mode, setMode, setRate, loading: rateLoading, meta: rateMeta } = useExchangeRate();
  const [accounts, setAccounts] = useState<Record<string, unknown>[]>([]);
  const [movements, setMovements] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [accountId, setAccountId] = useState("");
  const [mtype, setMtype] = useState("deposit");
  const [amount, setAmount] = useState("");
  const [reference, setReference] = useState("");
  const [notes, setNotes] = useState("");

  const [fromAcc, setFromAcc] = useState("");
  const [toAcc, setToAcc] = useState("");
  const [transferAmt, setTransferAmt] = useState("");

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([fetchFinancialAccounts(), fetchFinancialMovements()])
      .then(([accs, movs]) => {
        const a = accs as Record<string, unknown>[];
        setAccounts(a);
        if (!accountId && a[0]) setAccountId(String(a[0].id));
        if (!fromAcc && a[0]) setFromAcc(String(a[0].id));
        if (!toAcc && a[1]) setToAcc(String(a[1].id));
        else if (!toAcc && a[0]) setToAcc(String(a[0].id));
        setMovements(
          (movs as Record<string, unknown>[]).map((m) => ({
            type: m.movement_type,
            amount: m.amount,
            currency: m.currency,
            reference: m.reference || "—",
            date: m.movement_date || m.created_at,
            account: m.account,
          }))
        );
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const onMovement = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accountId || !(parseFloat(amount) > 0)) {
      await swal.error("Cuenta y monto requeridos");
      return;
    }
    setBusy(true);
    try {
      await postFinancialMovement({
        account: accountId,
        movement_type: mtype,
        amount,
        reference,
        notes,
      });
      await swal.toast("Movimiento registrado", "success");
      setAmount("");
      setReference("");
      setNotes("");
      load();
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const onTransfer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fromAcc || !toAcc || fromAcc === toAcc || !(parseFloat(transferAmt) > 0)) {
      await swal.error("Cuentas distintas y monto válido");
      return;
    }
    const ok = await swal.confirm("Transferir entre cuentas", `Monto: ${transferAmt}`, "Transferir");
    if (!ok) return;
    setBusy(true);
    try {
      await transferBetweenAccounts({
        from_account: fromAcc,
        to_account: toAcc,
        amount: transferAmt,
      });
      await swal.success("Transferencia realizada");
      setTransferAmt("");
      load();
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Tesorería" />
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
      <div className="border-b border-slate-200 bg-white px-6 py-2 text-sm">
        <a href="/treasury/reconciliations" className="text-[#EF7522] hover:underline">
          Conciliación bancaria →
        </a>
      </div>
      <div className="p-6 space-y-6 max-w-4xl">
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <>
            <div className="sige-card overflow-hidden">
              <div className="sige-card-header">Cuentas financieras</div>
              <DataTable
                columns={[
                  { key: "code", label: "Código" },
                  { key: "name", label: "Nombre" },
                  { key: "account_type", label: "Tipo" },
                  { key: "currency", label: "Moneda" },
                  { key: "balance_dual", label: "Saldo (USD / Bs)" },
                ]}
                rows={accounts as Record<string, unknown>[]}
                empty="Sin cuentas (ejecuta seed_demo)"
              />
            </div>

            <form onSubmit={onMovement} className="sige-card p-5 space-y-3">
              <h2 className="sige-title text-base">Movimiento</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="sige-label">Cuenta</label>
                  <select className="sige-input font-semibold" value={accountId} onChange={(e) => setAccountId(e.target.value)}>
                    {accounts.map((a) => (
                      <option key={String(a.id)} value={String(a.id)}>
                        {String(a.code)} · {String(a.name)}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="sige-label">Tipo</label>
                  <select className="sige-input font-semibold" value={mtype} onChange={(e) => setMtype(e.target.value)}>
                    <option value="deposit">Depósito</option>
                    <option value="withdrawal">Retiro</option>
                    <option value="expense">Gasto</option>
                    <option value="income">Ingreso</option>
                  </select>
                </div>
                <div>
                  <label className="sige-label">Monto</label>
                  <input type="number" step="any" className="sige-input font-bold" value={amount} onChange={(e) => setAmount(e.target.value)} required />
                </div>
                <div>
                  <label className="sige-label">Referencia</label>
                  <input className="sige-input" value={reference} onChange={(e) => setReference(e.target.value)} />
                </div>
                <div className="sm:col-span-2">
                  <label className="sige-label">Notas</label>
                  <input className="sige-input" value={notes} onChange={(e) => setNotes(e.target.value)} />
                </div>
              </div>
              <button type="submit" disabled={busy} className="sige-btn-primary">
                Registrar movimiento
              </button>
            </form>

            <form onSubmit={onTransfer} className="sige-card p-5 space-y-3">
              <h2 className="sige-title text-base">Transferencia entre cuentas</h2>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="sige-label">Desde</label>
                  <select className="sige-input font-semibold" value={fromAcc} onChange={(e) => setFromAcc(e.target.value)}>
                    {accounts.map((a) => (
                      <option key={String(a.id)} value={String(a.id)}>{String(a.code)}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="sige-label">Hacia</label>
                  <select className="sige-input font-semibold" value={toAcc} onChange={(e) => setToAcc(e.target.value)}>
                    {accounts.map((a) => (
                      <option key={String(a.id)} value={String(a.id)}>{String(a.code)}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="sige-label">Monto</label>
                  <input type="number" step="any" className="sige-input font-bold" value={transferAmt} onChange={(e) => setTransferAmt(e.target.value)} required />
                </div>
              </div>
              <button type="submit" disabled={busy} className="sige-btn-dark">
                Transferir
              </button>
            </form>

            <div>
              <h2 className="sige-title text-base mb-2">Últimos movimientos</h2>
              <DataTable
                columns={[
                  { key: "date", label: "Fecha" },
                  { key: "type", label: "Tipo" },
                  { key: "amount", label: "Monto" },
                  { key: "currency", label: "Moneda" },
                  { key: "reference", label: "Ref." },
                ]}
                rows={movements}
                empty="Sin movimientos"
              />
            </div>
          </>
        )}
      </div>
    </>
  );
}
