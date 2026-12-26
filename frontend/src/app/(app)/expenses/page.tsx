"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  confirmExpense,
  createExpense,
  fetchExpenseCategories,
  fetchExpenses,
  fetchFinancialAccounts,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";
import { useExchangeRate } from "@/lib/useExchangeRate";
import { DualAmount } from "@/components/ui/DualAmount";
import { FreezeRateBar } from "@/components/ui/FreezeRateBar";

export default function ExpensesPage() {
  const { companyId, branchId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [categories, setCategories] = useState<Record<string, unknown>[]>([]);
  const [accounts, setAccounts] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [category, setCategory] = useState("");
  const [description, setDescription] = useState("");
  const [amount, setAmount] = useState("");
  const [currency, setCurrency] = useState("VES");
  const [account, setAccount] = useState("");

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([
      fetchExpenses(),
      fetchExpenseCategories(),
      fetchFinancialAccounts(),
    ])
      .then(([ex, cats, accs]) => {
        setRows(
          (ex as Record<string, unknown>[]).map((e) => {
          const cur = String(e.currency || "USD").toUpperCase();
          const amt = Number(e.amount || 0);
          const usd = cur === "VES" || cur === "BS" ? (rate > 0 ? amt / rate : 0) : amt;
          const bs = cur === "USD" ? (rate > 0 ? amt * rate : 0) : amt;
          return {
            id: e.id,
            number: e.number,
            description: e.description,
            amount: e.amount,
            amount_dual: rate > 0 ? `${usd.toFixed(2)} USD / ${bs.toFixed(2)} Bs` : String(e.amount),
            currency: e.currency,
            status: e.status,
            date: e.expense_date,
          }))
        );
        const c = cats as Record<string, unknown>[];
        setCategories(c);
        if (!category && c[0]) setCategory(String(c[0].id));
        const a = accs as Record<string, unknown>[];
        setAccounts(a);
        if (!account && a[0]) setAccount(String(a[0].id));
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const onCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!branchId) {
      await swal.error("Sucursal", "Selecciona sucursal en la barra superior.");
      return;
    }
    if (!category || !description || !(parseFloat(amount) > 0)) {
      await swal.error("Datos incompletos");
      return;
    }
    setBusy(true);
    try {
      const today = new Date().toISOString().slice(0, 10);
      const exp = await createExpense({
        category,
        branch: branchId,
        expense_date: today,
        description,
        amount,
        currency,
        financial_account: account || null,
      });
      await swal.toast(`Gasto ${exp.number || ""} creado`, "success");
      setDescription("");
      setAmount("");
      load();
    } catch (err) {
      await swal.error("No se creó", getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const onConfirm = async (id: string) => {
    const ok = await swal.confirm(
      "Confirmar gasto",
      "Si tiene cuenta financiera, se registrará el movimiento de tesorería.",
      "Confirmar"
    );
    if (!ok) return;
    setBusy(true);
    try {
      await confirmExpense(id);
      await swal.toast("Gasto confirmado", "success");
      load();
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Gastos operativos" />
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
      <div className="p-6 space-y-5 max-w-4xl">
        <form onSubmit={onCreate} className="sige-card p-5 space-y-3">
          <h2 className="sige-title text-base">Nuevo gasto</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="sige-label">Categoría *</label>
              <select className="sige-input font-semibold" value={category} onChange={(e) => setCategory(e.target.value)}>
                {categories.map((c) => (
                  <option key={String(c.id)} value={String(c.id)}>{String(c.name)}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="sige-label">Cuenta (opcional)</label>
              <select className="sige-input" value={account} onChange={(e) => setAccount(e.target.value)}>
                <option value="">—</option>
                {accounts.map((a) => (
                  <option key={String(a.id)} value={String(a.id)}>
                    {String(a.code)} · {String(a.name)}
                  </option>
                ))}
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="sige-label">Descripción *</label>
              <input className="sige-input font-semibold" value={description} onChange={(e) => setDescription(e.target.value)} required />
            </div>
            <div>
              <label className="sige-label">Monto *</label>
              <input type="number" step="any" className="sige-input font-bold" value={amount} onChange={(e) => setAmount(e.target.value)} required />
            </div>
            <div>
              <label className="sige-label">Moneda</label>
              <select className="sige-input font-semibold" value={currency} onChange={(e) => setCurrency(e.target.value)}>
                <option value="VES">VES</option>
                <option value="USD">USD</option>
              </select>
            </div>
          </div>
          <button type="submit" disabled={busy || !companyId} className="sige-btn-primary">
            {busy ? "…" : "Crear borrador"}
          </button>
        </form>

        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <DataTable
            columns={[
              { key: "number", label: "Número" },
              { key: "description", label: "Descripción" },
              { key: "amount_dual", label: "Monto (USD / Bs)" },
              { key: "currency", label: "Moneda" },
              { key: "status", label: "Estado" },
              { key: "date", label: "Fecha" },
            ]}
            rows={rows}
            empty="Sin gastos"
            onRowClick={(row) => {
              if (String(row.status) === "draft") onConfirm(String(row.id));
            }}
          />
        )}
        <p className="text-xs font-medium text-gray-400">
          Clic en un gasto en borrador para confirmarlo.
        </p>
      </div>
    </>
  );
}
