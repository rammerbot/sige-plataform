"use client";

import { useCallback, useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  approveExpense,
  confirmExpense,
  createExpense,
  fetchExpenseCategories,
  fetchExpenses,
  fetchFinancialAccounts,
  rejectExpense,
  submitExpense,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";
import { useExchangeRate } from "@/lib/useExchangeRate";

type ExpenseRow = {
  id: string;
  number: string;
  description: string;
  amount: string | number;
  amount_dual: string;
  currency: string;
  status: string;
  date: string;
};

const STATUS_LABEL: Record<string, string> = {
  draft: "Borrador",
  pending_approval: "Pendiente aprobación",
  approved: "Aprobado",
  rejected: "Rechazado",
  confirmed: "Confirmado",
  voided: "Anulado",
};

export default function ExpensesPage() {
  const { companyId, branchId } = useAuth();
  const { rate, mode, setMode, loading: rateLoading, meta: rateMeta } = useExchangeRate();

  const [rows, setRows] = useState<ExpenseRow[]>([]);
  const [categories, setCategories] = useState<Record<string, unknown>[]>([]);
  const [accounts, setAccounts] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const [category, setCategory] = useState("");
  const [description, setDescription] = useState("");
  const [amount, setAmount] = useState("");
  const [currency, setCurrency] = useState("USD");
  const [account, setAccount] = useState("");

  const load = useCallback(() => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([fetchExpenses(), fetchExpenseCategories(), fetchFinancialAccounts()])
      .then(([ex, cats, accs]) => {
        const list = (ex as Record<string, unknown>[]) || [];
        setRows(
          list.map((e) => {
            const cur = String(e.currency || "USD").toUpperCase();
            const amt = Number(e.amount || 0);
            const usd = cur === "VES" || cur === "BS" ? (rate > 0 ? amt / rate : 0) : amt;
            const bs = cur === "USD" ? (rate > 0 ? amt * rate : 0) : amt;
            return {
              id: String(e.id),
              number: String(e.number || ""),
              description: String(e.description || ""),
              amount: e.amount as string | number,
              amount_dual:
                rate > 0 ? `${usd.toFixed(2)} USD / ${bs.toFixed(2)} Bs` : String(e.amount ?? ""),
              currency: String(e.currency || ""),
              status: String(e.status || ""),
              date: String(e.expense_date || ""),
            };
          })
        );
        const c = (cats as Record<string, unknown>[]) || [];
        setCategories(c);
        setCategory((prev) => prev || (c[0] ? String(c[0].id) : ""));
        const a = (accs as Record<string, unknown>[]) || [];
        setAccounts(a);
        setAccount((prev) => prev || (a[0] ? String(a[0].id) : ""));
      })
      .catch((e) => setError(getErrorMessage(e, "No se pudieron cargar los gastos")))
      .finally(() => setLoading(false));
  }, [companyId, rate]);

  useEffect(() => {
    load();
  }, [load]);

  const runAction = async (
    label: string,
    fn: () => Promise<unknown>,
    okMsg: string
  ) => {
    setBusy(true);
    setActionMsg(null);
    setError(null);
    try {
      await fn();
      setActionMsg(okMsg);
      await swal.success(label, okMsg);
      load();
    } catch (e) {
      const msg = getErrorMessage(e, `No se pudo completar: ${label}`);
      setError(msg);
      await swal.error(label, msg);
    } finally {
      setBusy(false);
    }
  };

  const onCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!companyId) {
      const msg = "Selecciona una empresa en la barra superior.";
      setError(msg);
      await swal.error("Empresa", msg);
      return;
    }
    if (!branchId) {
      const msg =
        "Selecciona una sucursal válida en la barra superior. Si acabas de recrear la base de datos, recarga la página para limpiar la selección anterior.";
      setError(msg);
      await swal.error("Sucursal", msg);
      return;
    }
    if (!category) {
      await swal.error("Datos", "Selecciona una categoría de gasto.");
      return;
    }
    if (!description.trim()) {
      await swal.error("Datos", "Indica una descripción.");
      return;
    }
    const amt = parseFloat(amount);
    if (!(amt > 0)) {
      await swal.error("Datos", "El monto debe ser mayor que cero.");
      return;
    }

    await runAction(
      "Crear gasto",
      async () => {
        await createExpense({
          category,
          branch: branchId,
          expense_date: new Date().toISOString().slice(0, 10),
          description: description.trim(),
          amount: amt,
          currency,
          financial_account: account || null,
        });
        setDescription("");
        setAmount("");
      },
      "Gasto creado en borrador. Si supera el umbral, envíalo a aprobación."
    );
  };

  const nextAction = (status: string): { label: string; run: (id: string) => Promise<void> } | null => {
    if (status === "draft" || status === "rejected") {
      return {
        label: "Enviar a aprobación",
        run: (id) =>
          runAction("Aprobación", () => submitExpense(id), "Gasto enviado (o auto-aprobado si no hay umbral)."),
      };
    }
    if (status === "pending_approval") {
      return {
        label: "Aprobar",
        run: (id) => runAction("Aprobar", () => approveExpense(id), "Gasto aprobado. Ya puedes confirmarlo."),
      };
    }
    if (status === "approved") {
      return {
        label: "Confirmar",
        run: (id) =>
          runAction(
            "Confirmar",
            () => confirmExpense(id),
            "Gasto confirmado. Si tenía cuenta, se registró el egreso en tesorería."
          ),
      };
    }
    return null;
  };

  return (
    <>
      <div className="border-b border-amber-100 bg-amber-50 px-4 py-2 text-xs text-amber-900">
        Flujo: <strong>Borrador</strong> → Enviar aprobación → <strong>Aprobado</strong> → Confirmar.
        Si el monto no supera la política de la empresa, al enviar se auto-aprueba.
      </div>
      <TopBar title="Gastos operativos" />

      <div className="flex flex-wrap items-center gap-3 px-6 pt-3 text-sm">
        <span className="font-semibold text-gray-600">Tasa:</span>
        <select
          className="sige-input !w-auto !py-1 text-sm font-semibold"
          value={mode}
          onChange={(e) => setMode(e.target.value as "bcv" | "manual")}
        >
          <option value="bcv">BCV</option>
          <option value="manual">Manual</option>
        </select>
        <span className="text-gray-500">
          {rateLoading
            ? "Cargando…"
            : rate > 0
              ? `1 USD = ${rate.toLocaleString("es-VE")} Bs`
              : rateMeta || "Sin tasa"}
        </span>
      </div>

      <div className="sige-page">
        {!companyId && (
          <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
            Selecciona una empresa en la barra superior para gestionar gastos.
          </div>
        )}

        {error && <ErrorState message={error} onRetry={load} />}
        {actionMsg && !error && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
            {actionMsg}
          </div>
        )}

        <form
          onSubmit={onCreate}
          className="grid grid-cols-1 gap-3 rounded-xl border border-gray-100 bg-white p-4 shadow-sm md:grid-cols-6"
        >
          <label className="text-xs text-gray-500 md:col-span-2">
            Categoría
            <select
              className="sige-input mt-1 w-full"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              required
            >
              <option value="">—</option>
              {categories.map((c) => (
                <option key={String(c.id)} value={String(c.id)}>
                  {String(c.name || c.code)}
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs text-gray-500 md:col-span-2">
            Descripción
            <input
              className="sige-input mt-1 w-full"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Ej. Pago de servicios"
              required
            />
          </label>
          <label className="text-xs text-gray-500">
            Monto
            <input
              type="number"
              step="0.01"
              min="0.01"
              className="sige-input mt-1 w-full"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              required
            />
          </label>
          <label className="text-xs text-gray-500">
            Moneda
            <select
              className="sige-input mt-1 w-full"
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
            >
              <option value="USD">USD</option>
              <option value="VES">VES</option>
            </select>
          </label>
          <label className="text-xs text-gray-500 md:col-span-2">
            Cuenta (tesorería)
            <select
              className="sige-input mt-1 w-full"
              value={account}
              onChange={(e) => setAccount(e.target.value)}
            >
              <option value="">— Sin cuenta —</option>
              {accounts.map((a) => (
                <option key={String(a.id)} value={String(a.id)}>
                  {String(a.code || "")} {String(a.name || "")}
                </option>
              ))}
            </select>
          </label>
          <div className="flex items-end md:col-span-2">
            <button
              type="submit"
              disabled={busy || !companyId}
              className="w-full rounded-lg bg-[#EF7522] px-4 py-2 text-sm font-medium text-white hover:bg-[#d9651a] disabled:opacity-50"
            >
              {busy ? "Procesando…" : "Crear borrador"}
            </button>
          </div>
        </form>

        {loading ? (
          <LoadingState label="Cargando gastos…" />
        ) : (
          <DataTable
            columns={[
              { key: "number", label: "Número" },
              { key: "description", label: "Descripción" },
              { key: "amount_dual", label: "Monto" },
              { key: "currency", label: "Moneda" },
              {
                key: "status",
                label: "Estado",
                render: (row: ExpenseRow) => STATUS_LABEL[row.status] || row.status,
              },
              { key: "date", label: "Fecha" },
              {
                key: "id",
                label: "Acción",
                render: (row: ExpenseRow) => {
                  const next = nextAction(row.status);
                  if (!next) {
                    return <span className="text-xs text-gray-400">—</span>;
                  }
                  return (
                    <button
                      type="button"
                      disabled={busy}
                      className="rounded-md bg-slate-800 px-2 py-1 text-xs text-white hover:bg-slate-700 disabled:opacity-50"
                      onClick={(ev) => {
                        ev.stopPropagation();
                        next.run(row.id);
                      }}
                    >
                      {next.label}
                    </button>
                  );
                },
              },
            ]}
            rows={rows}
            empty="Sin gastos registrados"
          />
        )}

        <p className="text-xs text-gray-400">
          Umbrales y recurrentes: API <code className="text-gray-500">/expenses/policies/</code> y{" "}
          <code className="text-gray-500">/expenses/recurring/</code>. Seed:{" "}
          <code className="text-gray-500">python manage.py seed_expenses_fase1</code>
        </p>
      </div>
    </>
  );
}
