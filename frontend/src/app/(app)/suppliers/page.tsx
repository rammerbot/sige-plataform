"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { EntityCardList, StatusBadge, CardAction } from "@/components/EntityCardList";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { createSupplier, updateSupplier, deleteSupplier, fetchSuppliers } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

type FormState = {
  code: string;
  legal_name: string;
  tax_id: string;
  phone: string;
  email: string;
};

const empty = (): FormState => ({
  code: "",
  legal_name: "",
  tax_id: "",
  phone: "",
  email: "",
});

export default function SuppliersPage() {
  const { companyId } = useAuth();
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
    fetchSuppliers()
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

  const openEdit = (s: Record<string, unknown>) => {
    setEditingId(String(s.id));
    setForm({
      code: String(s.code || ""),
      legal_name: String(s.legal_name || s.name || ""),
      tax_id: String(s.tax_id || ""),
      phone: String(s.phone || ""),
      email: String(s.email || ""),
    });
    setShowForm(true);
  };

  const onSave = async () => {
    if (!form.code.trim() || !form.legal_name.trim()) {
      await swal.error("Datos", "Código y razón social son obligatorios.");
      return;
    }
    setBusy(true);
    try {
      const payload = {
        code: form.code.trim(),
        legal_name: form.legal_name.trim(),
        tax_id: form.tax_id.trim(),
        phone: form.phone.trim(),
        email: form.email.trim(),
      };
      if (editingId) {
        await updateSupplier(editingId, payload);
        await swal.success("Proveedor actualizado");
      } else {
        await createSupplier(payload);
        await swal.success("Proveedor creado");
      }
      setShowForm(false);
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (s: Record<string, unknown>) => {
    const ok = await swal.confirm(
      "Eliminar proveedor",
      `¿Eliminar ${s.code} – ${s.legal_name || s.name}?`,
      "Eliminar"
    );
    if (!ok) return;
    try {
      await deleteSupplier(String(s.id));
      await swal.success("Proveedor eliminado");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    }
  };

  return (
    <>
      <TopBar title="Proveedores" />
      <div className="sige-page">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Proveedores</h2>
            <p className="sige-muted mt-0.5">Alta, edición y baja de proveedores.</p>
          </div>
        </div>
        {!companyId && <Alert variant="warning">Selecciona una empresa.</Alert>}
        <div className="sige-toolbar">
          <button type="button" className="sige-btn-ghost" onClick={load}>
            Actualizar
          </button>
          <button type="button" className="sige-btn-primary" onClick={openCreate} disabled={!companyId}>
            Nuevo proveedor
          </button>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <EntityCardList
            empty="Sin proveedores"
            items={rows.map((s) => ({
              id: String(s.id),
              title: String(s.legal_name || s.name || s.code),
              badge: (
                <StatusBadge tone={s.is_active === false ? "danger" : "success"}>
                  {s.is_active === false ? "Inactivo" : "Activo"}
                </StatusBadge>
              ),
              fields: [
                { label: "Código", value: String(s.code || "—") },
                { label: "RIF", value: String(s.tax_id || "—") },
                { label: "Teléfono", value: String(s.phone || "—") },
                { label: "Email", value: String(s.email || "—") },
              ],
              actions: (
                <>
                  <CardAction onClick={() => openEdit(s)}>Editar</CardAction>
                  <CardAction tone="danger" onClick={() => onDelete(s)}>
                    Eliminar
                  </CardAction>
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
              {editingId ? "Editar proveedor" : "Nuevo proveedor"}
            </h3>
            <label className="block">
              <span className="sige-label">Código *</span>
              <input className="sige-input font-semibold" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
            </label>
            <label className="block">
              <span className="sige-label">Razón social *</span>
              <input className="sige-input font-semibold" value={form.legal_name} onChange={(e) => setForm({ ...form, legal_name: e.target.value })} />
            </label>
            <label className="block">
              <span className="sige-label">RIF</span>
              <input className="sige-input" value={form.tax_id} onChange={(e) => setForm({ ...form, tax_id: e.target.value })} />
            </label>
            <label className="block">
              <span className="sige-label">Teléfono</span>
              <input className="sige-input" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </label>
            <label className="block">
              <span className="sige-label">Email</span>
              <input className="sige-input" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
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
