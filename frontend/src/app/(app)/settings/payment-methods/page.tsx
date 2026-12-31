"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { EntityCardList, StatusBadge, CardAction } from "@/components/EntityCardList";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  fetchPaymentMethods,
  createPaymentMethod,
  updatePaymentMethod,
  deletePaymentMethod,
  fetchFinancialAccounts,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

type FormState = {
  code: string;
  name: string;
  method_type: string;
  currency: string;
  requires_reference: boolean;
  financial_account: string;
  description: string;
  sort_order: number;
  is_default: boolean;
  is_active: boolean;
};

const METHOD_TYPES = [
  { value: "cash", label: "Efectivo" },
  { value: "transfer", label: "Transferencia" },
  { value: "card", label: "Tarjeta" },
  { value: "mobile", label: "Pago móvil" },
  { value: "zelle", label: "Zelle" },
  { value: "credit", label: "Crédito cliente" },
  { value: "other", label: "Otro" },
];

const CURRENCIES = ["USD", "VES"];

const empty = (): FormState => ({
  code: "",
  name: "",
  method_type: "cash",
  currency: "USD",
  requires_reference: false,
  financial_account: "",
  description: "",
  sort_order: 0,
  is_default: false,
  is_active: true,
});

export default function PaymentMethodsPage() {
  const { companyId, hasPermission } = useAuth();
  const canManage = hasPermission(["settings.manage", "sales.manage", "treasury.manage"]);
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [accounts, setAccounts] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<FormState>(empty());
  const [busy, setBusy] = useState(false);
  const [showInactive, setShowInactive] = useState(false);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    const params: Record<string, string> = { active_only: showInactive ? "0" : "1" };
    Promise.all([
      fetchPaymentMethods(params),
      fetchFinancialAccounts().catch(() => []),
    ])
      .then(([list, accs]) => {
        setRows((list as Record<string, unknown>[]) || []);
        setAccounts((accs as Record<string, unknown>[]) || []);
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, showInactive]);

  const openCreate = () => {
    setEditingId(null);
    setForm(empty());
    setShowForm(true);
  };

  const openEdit = (row: Record<string, unknown>) => {
    setEditingId(String(row.id));
    setForm({
      code: String(row.code || ""),
      name: String(row.name || ""),
      method_type: String(row.method_type || "cash"),
      currency: String(row.currency || "USD"),
      requires_reference: Boolean(row.requires_reference),
      financial_account: row.financial_account ? String(row.financial_account) : "",
      description: String(row.description || ""),
      sort_order: Number(row.sort_order || 0),
      is_default: Boolean(row.is_default),
      is_active: row.is_active !== false,
    });
    setShowForm(true);
  };

  const onSave = async () => {
    if (!form.code.trim() || !form.name.trim()) {
      await swal.error("Datos", "Código y nombre son obligatorios.");
      return;
    }
    setBusy(true);
    try {
      const payload: Record<string, unknown> = {
        code: form.code.trim().toUpperCase(),
        name: form.name.trim(),
        method_type: form.method_type,
        currency: form.currency,
        requires_reference: form.requires_reference,
        financial_account: form.financial_account || null,
        description: form.description.trim(),
        sort_order: form.sort_order,
        is_default: form.is_default,
        is_active: form.is_active,
      };
      if (editingId) {
        await updatePaymentMethod(editingId, payload);
        await swal.success("Método de pago actualizado");
      } else {
        await createPaymentMethod(payload);
        await swal.success("Método de pago creado");
      }
      setShowForm(false);
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (row: Record<string, unknown>) => {
    const ok = await swal.confirm(
      "Desactivar método",
      `¿Desactivar «${row.name}»? Los pagos históricos se conservan.`
    );
    if (!ok) return;
    try {
      await deletePaymentMethod(String(row.id));
      await swal.success("Método desactivado");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    }
  };

  const typeLabel = (t: string) => METHOD_TYPES.find((x) => x.value === t)?.label || t;

  return (
    <>
      <TopBar
        title="Métodos de pago"
        subtitle="Efectivo, transferencias, pago móvil, Zelle y crédito por empresa"
      />

      <div className="p-4 md:p-6 space-y-4">
        {!companyId && (
          <Alert variant="warning">Seleccione una empresa para administrar métodos de pago.</Alert>
        )}

        <div className="flex flex-wrap items-center gap-3 justify-between">
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <input
              type="checkbox"
              checked={showInactive}
              onChange={(e) => setShowInactive(e.target.checked)}
              className="rounded border-slate-300"
            />
            Mostrar inactivos
          </label>
          <button
            type="button"
            className="sige-btn-primary"
            onClick={openCreate}
            disabled={!companyId || !canManage}
          >
            Nuevo método
          </button>
        </div>

        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <EntityCardList
            empty="Sin métodos de pago. Cree efectivo USD/VES, transferencia, pago móvil, etc."
            items={rows.map((r) => ({
              id: String(r.id),
              title: String(r.name || r.code),
              badge: (
                <span className="flex gap-1 flex-wrap">
                  <StatusBadge tone={r.is_active !== false ? "success" : "danger"}>
                    {r.is_active !== false ? "Activo" : "Inactivo"}
                  </StatusBadge>
                  {Boolean(r.is_default) && <StatusBadge tone="info">Predeterminado</StatusBadge>}
                  {Boolean(r.requires_reference) && (
                    <StatusBadge tone="warning">Ref. obligatoria</StatusBadge>
                  )}
                </span>
              ),
              fields: [
                { label: "Código", value: String(r.code || "—") },
                { label: "Tipo", value: typeLabel(String(r.method_type)) },
                { label: "Moneda", value: String(r.currency || "—") },
                {
                  label: "Cuenta destino",
                  value: String(r.financial_account_name || "—"),
                },
                {
                  label: "Descripción",
                  value: String(r.description || "—"),
                },
              ],
              actions: canManage ? (
                <>
                  <CardAction onClick={() => openEdit(r)}>Editar</CardAction>
                  {r.is_active !== false && (
                    <CardAction tone="danger" onClick={() => onDelete(r)}>
                      Desactivar
                    </CardAction>
                  )}
                </>
              ) : undefined,
            }))}
          />
        )}
      </div>

      {showForm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="bg-white rounded-xl border shadow-xl w-full max-w-md p-5 space-y-3 max-h-[90vh] overflow-y-auto">
            <h3 className="text-lg font-bold">
              {editingId ? "Editar método de pago" : "Nuevo método de pago"}
            </h3>

            <div className="grid grid-cols-2 gap-3">
              <label className="block">
                <span className="sige-label">Código *</span>
                <input
                  className="sige-input"
                  value={form.code}
                  onChange={(e) => setForm({ ...form, code: e.target.value })}
                  placeholder="CASH-USD"
                  disabled={!!editingId}
                />
              </label>
              <label className="block">
                <span className="sige-label">Moneda *</span>
                <select
                  className="sige-input"
                  value={form.currency}
                  onChange={(e) => setForm({ ...form, currency: e.target.value })}
                >
                  {CURRENCIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block col-span-2">
                <span className="sige-label">Nombre *</span>
                <input
                  className="sige-input"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  placeholder="Efectivo USD"
                />
              </label>
              <label className="block">
                <span className="sige-label">Tipo *</span>
                <select
                  className="sige-input"
                  value={form.method_type}
                  onChange={(e) => setForm({ ...form, method_type: e.target.value })}
                >
                  {METHOD_TYPES.map((t) => (
                    <option key={t.value} value={t.value}>
                      {t.label}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="sige-label">Orden</span>
                <input
                  type="number"
                  className="sige-input"
                  value={form.sort_order}
                  min={0}
                  onChange={(e) =>
                    setForm({ ...form, sort_order: parseInt(e.target.value || "0", 10) })
                  }
                />
              </label>
              <label className="block col-span-2">
                <span className="sige-label">Cuenta financiera destino</span>
                <select
                  className="sige-input"
                  value={form.financial_account}
                  onChange={(e) => setForm({ ...form, financial_account: e.target.value })}
                >
                  <option value="">— Sin vincular —</option>
                  {accounts
                    .filter(
                      (a) =>
                        !form.currency ||
                        String(a.currency) === form.currency ||
                        !a.currency
                    )
                    .map((a) => (
                      <option key={String(a.id)} value={String(a.id)}>
                        {String(a.code)} — {String(a.name)} ({String(a.currency)})
                      </option>
                    ))}
                </select>
                <span className="text-xs text-gray-500">
                  Opcional. Caja o banco donde se acredita el cobro.
                </span>
              </label>
              <label className="block col-span-2">
                <span className="sige-label">Descripción</span>
                <input
                  className="sige-input"
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                />
              </label>
              <label className="flex items-center gap-2 col-span-2 text-sm font-semibold">
                <input
                  type="checkbox"
                  checked={form.requires_reference}
                  onChange={(e) =>
                    setForm({ ...form, requires_reference: e.target.checked })
                  }
                />
                Requiere referencia / comprobante
              </label>
              <label className="flex items-center gap-2 col-span-2 text-sm font-semibold">
                <input
                  type="checkbox"
                  checked={form.is_default}
                  onChange={(e) => setForm({ ...form, is_default: e.target.checked })}
                />
                Predeterminado para esta moneda
              </label>
              {editingId && (
                <label className="flex items-center gap-2 col-span-2 text-sm font-semibold">
                  <input
                    type="checkbox"
                    checked={form.is_active}
                    onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
                  />
                  Activo
                </label>
              )}
            </div>

            <div className="flex gap-2 pt-2">
              <button
                type="button"
                className="sige-btn-ghost flex-1"
                onClick={() => setShowForm(false)}
                disabled={busy}
              >
                Cancelar
              </button>
              <button
                type="button"
                className="sige-btn-primary flex-1"
                disabled={busy}
                onClick={onSave}
              >
                {busy ? "Guardando…" : "Guardar"}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
