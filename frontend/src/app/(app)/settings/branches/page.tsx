"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { EntityCardList, StatusBadge, CardAction } from "@/components/EntityCardList";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  fetchBranches,
  createBranch,
  updateBranch,
  deleteBranch,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

type FormState = {
  code: string;
  name: string;
  address: string;
  city: string;
  state: string;
  phone: string;
  manager_name: string;
  is_main: boolean;
};

const empty = (): FormState => ({
  code: "",
  name: "",
  address: "",
  city: "",
  state: "",
  phone: "",
  manager_name: "",
  is_main: false,
});

export default function BranchesPage() {
  const { companyId, hasPermission, setBranchId, branchId } = useAuth();
  const canManage = hasPermission(["settings.manage", "branches.create", "branches.edit"]);
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<FormState>(empty());
  const [busy, setBusy] = useState(false);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    fetchBranches(companyId)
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
    setForm(empty());
    setShowForm(true);
  };

  const openEdit = (b: Record<string, unknown>) => {
    setEditingId(String(b.id));
    setForm({
      code: String(b.code || ""),
      name: String(b.name || ""),
      address: String(b.address || ""),
      city: String(b.city || ""),
      state: String(b.state || ""),
      phone: String(b.phone || ""),
      manager_name: String(b.manager_name || ""),
      is_main: Boolean(b.is_main),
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
      const payload = {
        code: form.code.trim().toUpperCase(),
        name: form.name.trim(),
        address: form.address.trim(),
        city: form.city.trim(),
        state: form.state.trim(),
        phone: form.phone.trim(),
        manager_name: form.manager_name.trim(),
        is_main: form.is_main,
      };
      if (editingId) {
        await updateBranch(editingId, payload);
        await swal.success("Sucursal actualizada");
      } else {
        const created = (await createBranch(payload)) as Record<string, unknown>;
        await swal.success(
          "Sucursal creada",
          "Se generó un almacén por defecto para esta sucursal."
        );
        if (created?.id && !branchId) {
          setBranchId?.(String(created.id));
        }
      }
      setShowForm(false);
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (b: Record<string, unknown>) => {
    const ok = await swal.confirm(
      "Desactivar sucursal",
      `¿Desactivar ${b.name}?`,
      "Confirmar"
    );
    if (!ok) return;
    try {
      await deleteBranch(String(b.id));
      await swal.success("Sucursal desactivada");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    }
  };

  return (
    <>
      <TopBar title="Sucursales" />
      <div className="sige-page">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Sucursales</h2>
            <p className="sige-muted mt-0.5">
              Cada sucursal crea un almacén principal para inventario y ventas.
            </p>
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
            Nueva sucursal
          </button>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <EntityCardList
            empty="Sin sucursales"
            items={rows.map((b) => ({
              id: String(b.id),
              title: String(b.name || b.code),
              badge: (
                <StatusBadge tone={b.is_main ? "info" : "success"}>
                  {b.is_main ? "Principal" : "Activa"}
                </StatusBadge>
              ),
              fields: [
                { label: "Código", value: String(b.code || "—") },
                { label: "Ciudad", value: String(b.city || "—") },
                { label: "Teléfono", value: String(b.phone || "—") },
                { label: "Responsable", value: String(b.manager_name || "—") },
                {
                  label: "Almacenes",
                  value: Array.isArray(b.warehouses)
                    ? String((b.warehouses as unknown[]).length)
                    : "—",
                },
              ],
              actions: canManage ? (
                <>
                  <CardAction
                    onClick={() => {
                      setBranchId?.(String(b.id));
                      swal.toast("Sucursal seleccionada", "success");
                    }}
                  >
                    Usar
                  </CardAction>
                  <CardAction onClick={() => openEdit(b)}>Editar</CardAction>
                  <CardAction tone="danger" onClick={() => onDelete(b)}>
                    Desactivar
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
            <h3 className="text-lg font-bold">
              {editingId ? "Editar sucursal" : "Nueva sucursal"}
            </h3>
            <div className="grid grid-cols-2 gap-3">
              <label className="block">
                <span className="sige-label">Código *</span>
                <input
                  className="sige-input font-semibold"
                  value={form.code}
                  onChange={(e) => setForm({ ...form, code: e.target.value })}
                  placeholder="SUC-01"
                />
              </label>
              <label className="block col-span-1">
                <span className="sige-label">Nombre *</span>
                <input
                  className="sige-input font-semibold"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                />
              </label>
              <label className="block col-span-2">
                <span className="sige-label">Dirección</span>
                <input
                  className="sige-input"
                  value={form.address}
                  onChange={(e) => setForm({ ...form, address: e.target.value })}
                />
              </label>
              <label className="block">
                <span className="sige-label">Estado</span>
                <input
                  className="sige-input"
                  value={form.state}
                  onChange={(e) => setForm({ ...form, state: e.target.value })}
                />
              </label>
              <label className="block">
                <span className="sige-label">Ciudad</span>
                <input
                  className="sige-input"
                  value={form.city}
                  onChange={(e) => setForm({ ...form, city: e.target.value })}
                />
              </label>
              <label className="block">
                <span className="sige-label">Teléfono</span>
                <input
                  className="sige-input"
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                />
              </label>
              <label className="block">
                <span className="sige-label">Responsable</span>
                <input
                  className="sige-input"
                  value={form.manager_name}
                  onChange={(e) => setForm({ ...form, manager_name: e.target.value })}
                />
              </label>
              <label className="flex items-center gap-2 col-span-2 text-sm font-semibold">
                <input
                  type="checkbox"
                  checked={form.is_main}
                  onChange={(e) => setForm({ ...form, is_main: e.target.checked })}
                />
                Sucursal principal
              </label>
            </div>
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
