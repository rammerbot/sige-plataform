"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { EntityCardList, StatusBadge, CardAction } from "@/components/EntityCardList";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { Alert } from "@/components/ui/Alert";
import { useAuth } from "@/context/AuthContext";
import {
  fetchMemberships,
  fetchRoles,
  updateMembership,
  createUserWithMembership,
  deleteMembership,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function MembershipsPage() {
  const { companyId, tenantId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [roles, setRoles] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<Record<string, unknown> | null>(null);
  const [busy, setBusy] = useState(false);

  // create
  const [newEmail, setNewEmail] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newFirst, setNewFirst] = useState("");
  const [newLast, setNewLast] = useState("");
  const [newRole, setNewRole] = useState("");

  // edit
  const [roleId, setRoleId] = useState("");
  const [active, setActive] = useState(true);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([fetchMemberships({ company: companyId }), fetchRoles()])
      .then(([ms, rs]) => {
        setRows((ms as Record<string, unknown>[]) || []);
        setRoles((rs as Record<string, unknown>[]) || []);
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, tenantId]);

  const openCreate = () => {
    setEditing(null);
    setNewEmail("");
    setNewPassword("");
    setNewFirst("");
    setNewLast("");
    setNewRole(roles[0] ? String(roles[0].id) : "");
    setShowForm(true);
  };

  const openEdit = (m: Record<string, unknown>) => {
    setEditing(m);
    setRoleId(String(m.role || ""));
    setActive(Boolean(m.is_active !== false));
    setShowForm(true);
  };

  const onCreate = async () => {
    if (!newEmail.trim() || !newPassword.trim()) {
      await swal.error("Datos", "Email y contraseña son obligatorios.");
      return;
    }
    setBusy(true);
    try {
      await createUserWithMembership({
        email: newEmail.trim(),
        password: newPassword,
        first_name: newFirst.trim(),
        last_name: newLast.trim(),
        role: newRole || undefined,
        company: companyId || undefined,
      });
      await swal.success("Usuario creado");
      setShowForm(false);
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onUpdate = async () => {
    if (!editing) return;
    setBusy(true);
    try {
      await updateMembership(String(editing.id), {
        role: roleId || null,
        is_active: active,
      });
      await swal.success("Membresía actualizada");
      setShowForm(false);
      setEditing(null);
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (m: Record<string, unknown>) => {
    const ok = await swal.confirm(
      "Quitar acceso",
      `¿Desactivar membresía de ${m.user_email || m.user}?`,
      "Confirmar"
    );
    if (!ok) return;
    try {
      // Prefer soft: is_active false; hard delete if API allows
      await updateMembership(String(m.id), { is_active: false });
      try {
        await deleteMembership(String(m.id));
      } catch {
        /* soft enough */
      }
      await swal.success("Acceso actualizado");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    }
  };

  return (
    <>
      <TopBar title="Usuarios" />
      <div className="sige-page">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Usuarios y membresías</h2>
            <p className="sige-muted mt-0.5">
              Alta de usuarios, roles y activación por empresa.
            </p>
          </div>
        </div>
        {!companyId && <Alert variant="warning">Selecciona una empresa.</Alert>}
        <div className="sige-toolbar">
          <button type="button" className="sige-btn-ghost" onClick={load}>
            Actualizar
          </button>
          <button type="button" className="sige-btn-primary" onClick={openCreate} disabled={!companyId}>
            Nuevo usuario
          </button>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <EntityCardList
            empty="Sin usuarios / membresías"
            items={rows.map((m) => ({
              id: String(m.id),
              title: String(m.user_email || m.user || "Usuario"),
              badge: (
                <StatusBadge tone={m.is_active === false ? "danger" : "success"}>
                  {m.is_active === false ? "Inactivo" : "Activo"}
                </StatusBadge>
              ),
              fields: [
                { label: "Rol", value: String(m.role_name || m.role_code || "—") },
                {
                  label: "Permisos",
                  value: Array.isArray(m.permission_codes)
                    ? String((m.permission_codes as string[]).length)
                    : "—",
                },
                { label: "Owner", value: m.is_owner ? "Sí" : "No" },
              ],
              actions: (
                <>
                  <CardAction onClick={() => openEdit(m)}>Editar</CardAction>
                  <CardAction tone="danger" onClick={() => onDelete(m)}>
                    Desactivar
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
            {editing ? (
              <>
                <h3 className="text-lg font-bold text-[#20272B]">
                  Editar · {String(editing.user_email || editing.user)}
                </h3>
                <label className="block">
                  <span className="sige-label">Rol</span>
                  <select
                    className="sige-input font-semibold"
                    value={roleId}
                    onChange={(e) => setRoleId(e.target.value)}
                  >
                    <option value="">— Sin rol —</option>
                    {roles.map((r) => (
                      <option key={String(r.id)} value={String(r.id)}>
                        {String(r.code)} · {String(r.name)}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="flex items-center gap-2 text-sm font-semibold">
                  <input
                    type="checkbox"
                    checked={active}
                    onChange={(e) => setActive(e.target.checked)}
                  />
                  Membresía activa
                </label>
                <div className="flex gap-2 pt-2">
                  <button type="button" className="sige-btn-ghost flex-1" onClick={() => setShowForm(false)}>
                    Cancelar
                  </button>
                  <button type="button" className="sige-btn-primary flex-1" disabled={busy} onClick={onUpdate}>
                    {busy ? "Guardando…" : "Guardar"}
                  </button>
                </div>
              </>
            ) : (
              <>
                <h3 className="text-lg font-bold text-[#20272B]">Nuevo usuario</h3>
                <label className="block">
                  <span className="sige-label">Email *</span>
                  <input className="sige-input font-semibold" value={newEmail} onChange={(e) => setNewEmail(e.target.value)} />
                </label>
                <label className="block">
                  <span className="sige-label">Contraseña *</span>
                  <input type="password" className="sige-input font-semibold" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <label className="block">
                    <span className="sige-label">Nombre</span>
                    <input className="sige-input" value={newFirst} onChange={(e) => setNewFirst(e.target.value)} />
                  </label>
                  <label className="block">
                    <span className="sige-label">Apellido</span>
                    <input className="sige-input" value={newLast} onChange={(e) => setNewLast(e.target.value)} />
                  </label>
                </div>
                <label className="block">
                  <span className="sige-label">Rol</span>
                  <select className="sige-input font-semibold" value={newRole} onChange={(e) => setNewRole(e.target.value)}>
                    <option value="">—</option>
                    {roles.map((r) => (
                      <option key={String(r.id)} value={String(r.id)}>
                        {String(r.code)} · {String(r.name)}
                      </option>
                    ))}
                  </select>
                </label>
                <div className="flex gap-2 pt-2">
                  <button type="button" className="sige-btn-ghost flex-1" onClick={() => setShowForm(false)}>
                    Cancelar
                  </button>
                  <button type="button" className="sige-btn-primary flex-1" disabled={busy} onClick={onCreate}>
                    {busy ? "Creando…" : "Crear"}
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </>
  );
}
