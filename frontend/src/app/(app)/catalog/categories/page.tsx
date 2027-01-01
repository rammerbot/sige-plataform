"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { EntityCardList, StatusBadge, CardAction } from "@/components/EntityCardList";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { useRouter } from "next/navigation";
import {
  fetchCategories,
  createCategory,
  updateCategory,
  deleteCategory,
  restoreCategory,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function CategoriesPage() {
  const { companyId, hasPermission } = useAuth();
  const router = useRouter();
  const canManage = hasPermission("catalog.manage");
  const canView = hasPermission(["catalog.view", "catalog.manage"]);

  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [showInactive, setShowInactive] = useState(false);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    fetchCategories(showInactive ? { active_only: "0" } : undefined)
      .then((list) => setRows((list as Record<string, unknown>[]) || []))
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, showInactive]);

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
      const payload: Record<string, unknown> = {
        name: name.trim(),
        code: code.trim() || name.trim().slice(0, 12).toUpperCase().replace(/\s+/g, "-"),
      };
      if (editingId) {
        await updateCategory(editingId, payload);
        await swal.success("Categoría actualizada");
      } else {
        await createCategory(payload);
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

  const onRestore = async (c: Record<string, unknown>) => {
    try {
      await restoreCategory(String(c.id));
      await swal.success("Categoría reactivada");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    }
  };

  const onDelete = async (c: Record<string, unknown>) => {
    const ok = await swal.confirm(
      "Desactivar categoría",
      `¿Desactivar «${c.name}»? Si tiene productos asociados solo se ocultará.`,
      "Desactivar"
    );
    if (!ok) return;
    try {
      await deleteCategory(String(c.id));
      await swal.success("Categoría desactivada");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    }
  };


  useEffect(() => {
    if (!canManage) {
      router.replace("/dashboard?forbidden=1");
    }
  }, [canManage, router]);

  if (!canManage) {
    return (
      <>
        <TopBar title="Acceso restringido" />
        <div className="sige-page">
          <div className="bg-white rounded-xl border border-gray-100 shadow-md p-8 text-center">
            <p className="font-bold text-lg">Sin permiso de catálogo</p>
            <p className="text-sm text-gray-500 mt-1">
              Se requiere el permiso <code className="font-mono">catalog.manage</code>.
            </p>
          </div>
        </div>
      </>
    );
  }

  return (
    <>
      <TopBar title="Categorías" />
      <div className="sige-page">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Categorías de producto</h2>
            <p className="sige-muted mt-0.5">Organiza el catálogo por categorías.</p>
          </div>
        </div>
        {!companyId && <Alert variant="warning">Selecciona una empresa.</Alert>}
        <div className="sige-toolbar">
          <button type="button" className="sige-btn-ghost" onClick={load}>
            Actualizar
          </button>
          <button type="button" className="sige-btn-primary" onClick={openCreate} disabled={!companyId}>
            Nueva categoría
          </button>
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-600 mb-3">
          <input
            type="checkbox"
            checked={showInactive}
            onChange={(e) => setShowInactive(e.target.checked)}
            className="rounded border-slate-300"
          />
          Mostrar inactivas
        </label>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <EntityCardList
            empty="Sin categorías"
            items={rows.map((c) => ({
              id: String(c.id),
              title: String(c.name || c.code),
              badge: (
                <StatusBadge tone={c.is_active === false ? "danger" : "success"}>
                  {c.is_active === false ? "Inactiva" : "Activa"}
                </StatusBadge>
              ),
              fields: [
                { label: "Código", value: String(c.code || "—") },
                { label: "Nombre", value: String(c.name || "—") },
              ],
              actions: (
                <>
                  {c.is_active !== false && (
                    <CardAction onClick={() => openEdit(c)}>Editar</CardAction>
                  )}
                  {c.is_active === false ? (
                    <CardAction tone="success" onClick={() => onRestore(c)}>
                      Reactivar
                    </CardAction>
                  ) : (
                    <CardAction tone="danger" onClick={() => onDelete(c)}>
                      Desactivar
                    </CardAction>
                  )}
                </>
              ),
            }))}
          />
        )}
      </div>

      {showForm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="bg-white rounded-xl border border-gray-100 shadow-xl w-full max-w-md p-5 space-y-3">
            <h3 className="text-lg font-bold text-[#20272B]">
              {editingId ? "Editar categoría" : "Nueva categoría"}
            </h3>
            <label className="block">
              <span className="sige-label">Código</span>
              <input className="sige-input font-semibold" value={code} onChange={(e) => setCode(e.target.value)} placeholder="Opcional" />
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
