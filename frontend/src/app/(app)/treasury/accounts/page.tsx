"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { EntityCardList, StatusBadge, CardAction } from "@/components/EntityCardList";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  fetchFinancialAccounts,
  createFinancialAccount,
  updateFinancialAccount,
  deleteFinancialAccount,
  fetchBranches,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

const ACCOUNT_TYPES = [
  { value: "cash", label: "Efectivo / Caja" },
  { value: "bank", label: "Cuenta bancaria" },
  { value: "wallet", label: "Billetera digital" },
  { value: "other", label: "Otro" },
];

export default function TreasuryAccountsPage() {
  const { companyId, hasPermission } = useAuth();
  const canManage = hasPermission(["treasury.view", "treasury.move", "settings.manage"]);
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [branches, setBranches] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState({
    code: "",
    name: "",
    account_type: "bank",
    currency: "VES",
    bank_name: "",
    account_number: "",
    branch: "",
  });
  const [busy, setBusy] = useState(false);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([fetchFinancialAccounts(), fetchBranches(companyId)])
      .then(([acc, br]) => {
        setRows((acc as Record<string, unknown>[]) || []);
        setBranches((br as Record<string, unknown>[]) || []);
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const openCreate = () => {
    setEditingId(null);
    setForm({
      code: "",
      name: "",
      account_type: "bank",
      currency: "VES",
      bank_name: "",
      account_number: "",
      branch: "",
    });
    setShowForm(true);
  };

  const openEdit = (a: Record<string, unknown>) => {
    setEditingId(String(a.id));
    setForm({
      code: String(a.code || ""),
      name: String(a.name || ""),
      account_type: String(a.account_type || "bank"),
      currency: String(a.currency || "VES"),
      bank_name: String(a.bank_name || ""),
      account_number: String(a.account_number || ""),
      branch: String(a.branch || ""),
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
        account_type: form.account_type,
        currency: form.currency.toUpperCase(),
        bank_name: form.bank_name.trim(),
        account_number: form.account_number.trim(),
      };
      if (form.branch) payload.branch = form.branch;
      if (editingId) {
        await updateFinancialAccount(editingId, payload);
        await swal.success("Cuenta actualizada");
      } else {
        await createFinancialAccount(payload);
        await swal.success("Cuenta creada");
      }
      setShowForm(false);
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (a: Record<string, unknown>) => {
    const ok = await swal.confirm("Eliminar", `¿Eliminar cuenta ${a.code}?`, "Eliminar");
    if (!ok) return;
    try {
      await deleteFinancialAccount(String(a.id));
      await swal.success("Cuenta eliminada");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    }
  };

  const typeLabel = (v: unknown) =>
    ACCOUNT_TYPES.find((t) => t.value === String(v))?.label || String(v || "—");

  return (
    <>
      <TopBar title="Cuentas de tesorería" />
      <div className="sige-page">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Cuentas financieras</h2>
            <p className="sige-muted mt-0.5">Bancos, cajas y billeteras para movimientos y conciliación.</p>
          </div>
        </div>
        {!companyId && <Alert variant="warning">Selecciona una empresa.</Alert>}
        <div className="sige-toolbar">
          <button type="button" className="sige-btn-ghost" onClick={load}>
            Actualizar
          </button>
          <button
            type="button"
            className="sige-btn-primary"
            onClick={openCreate}
            disabled={!companyId || !canManage}
          >
            Nueva cuenta
          </button>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <EntityCardList
            empty="Sin cuentas financieras"
            items={rows.map((a) => ({
              id: String(a.id),
              title: String(a.name || a.code),
              badge: (
                <StatusBadge tone={a.is_active === false ? "danger" : "success"}>
                  {String(a.currency || "—")}
                </StatusBadge>
              ),
              fields: [
                { label: "Código", value: String(a.code || "—") },
                { label: "Tipo", value: typeLabel(a.account_type) },
                { label: "Banco", value: String(a.bank_name || "—") },
                { label: "Número", value: String(a.account_number || "—") },
                { label: "Saldo", value: String(a.balance ?? "0") },
              ],
              actions: canManage ? (
                <>
                  <CardAction onClick={() => openEdit(a)}>Editar</CardAction>
                  <CardAction tone="danger" onClick={() => onDelete(a)}>
                    Eliminar
                  </CardAction>
                </>
              ) : undefined,
            }))}
          />
        )}
      </div>

      {showForm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="bg-white rounded-xl border shadow-xl w-full max-w-md p-5 space-y-3 max-h-[90vh] overflow-y-auto">
            <h3 className="text-lg font-bold">{editingId ? "Editar cuenta" : "Nueva cuenta"}</h3>
            <label className="block">
              <span className="sige-label">Código *</span>
              <input className="sige-input font-semibold" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
            </label>
            <label className="block">
              <span className="sige-label">Nombre *</span>
              <input className="sige-input font-semibold" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </label>
            <label className="block">
              <span className="sige-label">Tipo</span>
              <select className="sige-input font-semibold" value={form.account_type} onChange={(e) => setForm({ ...form, account_type: e.target.value })}>
                {ACCOUNT_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="sige-label">Moneda</span>
              <select className="sige-input font-semibold" value={form.currency} onChange={(e) => setForm({ ...form, currency: e.target.value })}>
                <option value="VES">VES</option>
                <option value="USD">USD</option>
              </select>
            </label>
            <label className="block">
              <span className="sige-label">Banco</span>
              <input className="sige-input" value={form.bank_name} onChange={(e) => setForm({ ...form, bank_name: e.target.value })} />
            </label>
            <label className="block">
              <span className="sige-label">Nº cuenta</span>
              <input className="sige-input" value={form.account_number} onChange={(e) => setForm({ ...form, account_number: e.target.value })} />
            </label>
            <label className="block">
              <span className="sige-label">Sucursal</span>
              <select className="sige-input font-semibold" value={form.branch} onChange={(e) => setForm({ ...form, branch: e.target.value })}>
                <option value="">—</option>
                {branches.map((b) => (
                  <option key={String(b.id)} value={String(b.id)}>
                    {String(b.name || b.code || b.id)}
                  </option>
                ))}
              </select>
            </label>
            <div className="flex gap-2 pt-2">
              <button type="button" className="sige-btn-ghost flex-1" onClick={() => setShowForm(false)}>
                Cancelar
              </button>
              <button type="button" className="sige-btn-primary flex-1" disabled={busy} onClick={onSave}>
                {busy ? "Guardando…" : "Guardar"}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
