"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { EntityCardList, StatusBadge, CardAction } from "@/components/EntityCardList";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  fetchExpenseCategories,
  createExpenseCategory,
  updateExpenseCategory,
  deleteExpenseCategory,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function ExpenseCategoriesPage() {
  const { companyId, hasPermission } = useAuth();
  const canManage = hasPermission(["expenses.manage", "expenses.view"]);
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    fetchExpenseCategories()
      .then((list) => setRows((list as Record<string, unknown>[]) || []))
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const openCreate = () => {
    setEditingId(null);
    setCode("");
    setName("");
    setShowForm(true);
  };

  const openEdit = (c: Record<string, unknown>) => {
    setEditingId(String(c.id));
    setCode(String(c.code || ""));
    setName(String(c.name || ""));
    setShowForm(true);
  };

  const onSave = async () => {
    if (!name.trim()) {
      await swal.error("Datos", "El nombre es obligatorio.");
      return;
    }
    setBusy(true);
    try {
      const payload = {
        name: name.trim(),
        code: code.trim() || name.trim().slice(0, 12).toUpperCase().replace(/\s+/g, "-"),
      };
      if (editingId) {
        await updateExpenseCategory(editingId, payload);
        await swal.success("Categoría actualizada");
      } else {
        await createExpenseCategory(payload);
        await swal.success("Categoría creada");
      }
      setShowForm(false);
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (c: Record<string, unknown>) => {
    const ok = await swal.confirm("Eliminar", `¿Eliminar ${c.name}?`, "Eliminar");
    if (!ok) return;
    try {
      await deleteExpenseCategory(String(c.id));
      await swal.success("Categoría eliminada");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    }
  };

  return (
    <>
      <TopBar title="Categorías de gasto" />
      <div className="sige-page">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Categorías de gasto</h2>
            <p className="sige-muted mt-0.5">Clasificación de gastos operativos y administrativos.</p>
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
            disabled={!companyId || !hasPermission("expenses.manage")}
          >
            Nueva categoría
          </button>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <EntityCardList
            empty="Sin categorías de gasto"
            items={rows.map((c) => ({
              id: String(c.id),
              title: String(c.name || c.code),
              badge: (
                <StatusBadge tone={c.is_active === false ? "danger" : "success"}>
                  {c.is_active === false ? "Inactiva" : "Activa"}
                </StatusBadge>
              ),
              fields: [{ label: "Código", value: String(c.code || "—") }],
              actions: hasPermission("expenses.manage") ? (
                <>
                  <CardAction onClick={() => openEdit(c)}>Editar</CardAction>
                  <CardAction tone="danger" onClick={() => onDelete(c)}>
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
          <div className="bg-white rounded-xl border shadow-xl w-full max-w-md p-5 space-y-3">
            <h3 className="text-lg font-bold">{editingId ? "Editar categoría" : "Nueva categoría"}</h3>
            <label className="block">
              <span className="sige-label">Código</span>
              <input className="sige-input font-semibold" value={code} onChange={(e) => setCode(e.target.value)} placeholder="OPCIONAL" />
            </label>
            <label className="block">
              <span className="sige-label">Nombre *</span>
              <input className="sige-input font-semibold" value={name} onChange={(e) => setName(e.target.value)} />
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
