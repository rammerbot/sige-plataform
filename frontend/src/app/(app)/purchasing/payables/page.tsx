"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchPayables, payPayable } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";
import { useExchangeRate } from "@/lib/useExchangeRate";
import { DualAmount } from "@/components/ui/DualAmount";

export default function PayablesPage() {
  const { companyId } = useAuth();
  const { rate, mode, setMode, setRate, loading: rateLoading, meta: rateMeta } = useExchangeRate();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Record<string, unknown> | null>(null);
  const [amount, setAmount] = useState("");
  const [reference, setReference] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    fetchPayables()
      .then((list) => {
        const mapped = (list as Record<string, unknown>[]).map((p) => {
          const cur = String(p.currency || "USD").toUpperCase();
          const bal = Number(p.balance || 0);
          const usd = cur === "VES" || cur === "BS" ? (rate > 0 ? bal / rate : 0) : bal;
          const bs = cur === "USD" ? (rate > 0 ? bal * rate : 0) : bal;
          return {
          id: p.id,
          number: p.number,
          status: p.status,
          balance: p.balance,
          balance_dual: rate > 0 ? `${usd.toFixed(2)} USD / ${bs.toFixed(2)} Bs` : String(p.balance),
          original: p.original_amount,
          currency: p.currency || "USD",
          due: p.due_date || "—",
          supplier: p.supplier,
          };
        })
        setRows(mapped);
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const onPay = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected?.id) return;
    const amt = parseFloat(amount || "0");
    if (!(amt > 0)) {
      await swal.error("Monto inválido");
      return;
    }
    const ok = await swal.confirm(
      "Registrar pago CxP",
      `Monto: ${selected.currency} ${amt}`,
      "Pagar"
    );
    if (!ok) return;
    setBusy(true);
    try {
      await payPayable(String(selected.id), {
        amount: String(amt),
        currency: selected.currency,
        reference,
      });
      await swal.toast("Pago registrado", "success");
      setSelected(null);
      setAmount("");
      setReference("");
      load();
    } catch (err) {
      await swal.error("Pago fallido", getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Cuentas por pagar" />
      <div className="px-6 pt-3 flex flex-wrap items-center gap-3 text-sm">
        <span className="font-semibold text-gray-600">Tasa:</span>
        <select className="sige-input !w-auto !py-1 text-sm font-semibold" value={mode} onChange={(e) => setMode(e.target.value as "bcv" | "manual")}>
          <option value="bcv">BCV</option>
          <option value="manual">Manual</option>
        </select>
        {mode === "manual" && (
          <input type="number" className="sige-input !w-28 !py-1 text-sm font-bold" value={rate || ""} onChange={(e) => setRate(parseFloat(e.target.value) || 0)} placeholder="Tasa" />
        )}
        <span className="text-xs text-gray-500 font-medium">
          {rateLoading ? "Cargando…" : rate > 0 ? `1 USD = ${rate.toLocaleString("es-VE")} Bs` : rateMeta || "Sin tasa"}
        </span>
      </div>
      <div className="p-6 space-y-4 max-w-4xl">
        <div className="flex justify-between items-center">
          <p className="text-sm font-medium text-gray-500">
            Obligaciones con proveedores (CA-04).
          </p>
          <Link href="/purchasing" className="sige-btn-ghost text-sm">
            ← Órdenes de compra
          </Link>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <DataTable
            columns={[
              { key: "number", label: "Número" },
              { key: "status", label: "Estado" },
              { key: "original", label: "Original" },
              { key: "balance_dual", label: "Saldo (USD / Bs)" },
              { key: "currency", label: "Moneda" },
              { key: "due", label: "Vence" },
            ]}
            rows={rows}
            empty="Sin cuentas por pagar"
            onRowClick={(row) => {
              setSelected(row);
              setAmount(String(row.balance || ""));
            }}
          />
        )}

        {selected && (
          <form onSubmit={onPay} className="sige-card p-5 space-y-3">
            <h3 className="font-bold">
              Pagar {String(selected.number)} · saldo {String(selected.balance)}
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="sige-label">Monto</label>
                <input
                  type="number"
                  step="any"
                  min="0.01"
                  className="sige-input font-bold"
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="sige-label">Referencia</label>
                <input
                  className="sige-input"
                  value={reference}
                  onChange={(e) => setReference(e.target.value)}
                />
              </div>
            </div>
            <div className="flex gap-2">
              <button type="submit" disabled={busy} className="sige-btn-primary">
                {busy ? "…" : "Registrar pago"}
              </button>
              <button type="button" className="sige-btn-ghost" onClick={() => setSelected(null)}>
                Cancelar
              </button>
            </div>
          </form>
        )}
      </div>
    </>
  );
}
