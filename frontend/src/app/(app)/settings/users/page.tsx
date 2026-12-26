"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchMemberships, fetchRoles, updateMembership, createUserWithMembership } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function MembershipsPage() {
  const { companyId, tenantId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [roles, setRoles] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Record<string, unknown> | null>(null);
  const [roleId, setRoleId] = useState("");
  const [active, setActive] = useState(true);
  const [busy, setBusy] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [newEmail, setNewEmail] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newFirst, setNewFirst] = useState("");
  const [newLast, setNewLast] = useState("");
  const [newRole, setNewRole] = useState("");

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    const params: Record<string, string> = { company: companyId };
    Promise.all([fetchMemberships(params), fetchRoles()])
      .then(([ms, rs]) => {
        setRows(
          (ms as Record<string, unknown>[]).map((m) => ({
            id: m.id,
            email: m.user_email || m.user,
            role: m.role_name || m.role_code || "—",
            role_id: m.role,
            active: m.is_active ? "Sí" : "No",
            owner: m.is_owner ? "Sí" : "No",
            perms: Array.isArray(m.permission_codes)
              ? (m.permission_codes as string[]).length
              : "—",
            raw: m,
          }))
        );
        setRoles(rs as Record<string, unknown>[]);
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, tenantId]);

  const onSelect = (row: Record<string, unknown>) => {
    setSelected(row);
    setRoleId(String(row.role_id || ""));
    setActive(String(row.active) === "Sí");
  };

  const onSave = async () => {
    if (!selected?.id) return;
    setBusy(true);
    try {
      await updateMembership(String(selected.id), {
        role: roleId || null,
        is_active: active,
      });
      await swal.toast("Membresía actualizada", "success");
      setSelected(null);
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newEmail.trim() || !newPassword) {
      await swal.error("Email y contraseña son obligatorios");
      return;
    }
    setBusy(true);
    try {
      await createUserWithMembership({
        email: newEmail.trim(),
        password: newPassword,
        first_name: newFirst.trim(),
        last_name: newLast.trim(),
        role: newRole || null,
      });
      await swal.success("Usuario creado", newEmail);
      setShowCreate(false);
      setNewEmail("");
      setNewPassword("");
      setNewFirst("");
      setNewLast("");
      setNewRole("");
      load();
    } catch (err) {
      await swal.error("Error", getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Usuarios y membresías" />
      <div className="p-6 space-y-4 max-w-4xl">
        <div className="flex flex-wrap justify-between items-center gap-2">
          <p className="text-sm font-medium text-gray-500">
            Asigna roles por empresa. Los permisos efectivos salen del rol.
          </p>
          <div className="flex gap-2">
            <button type="button" onClick={() => setShowCreate(true)} className="sige-btn-primary text-sm">
              + Nuevo usuario
            </button>
            <Link href="/settings/roles" className="sige-btn-ghost text-sm">
              ← Roles y permisos
            </Link>
          </div>
        </div>

        {showCreate && (
          <form onSubmit={onCreate} className="sige-card p-5 space-y-3">
            <h3 className="font-bold">Crear usuario y membresía</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="sige-label">Email *</label>
                <input className="sige-input" type="email" value={newEmail} onChange={(e) => setNewEmail(e.target.value)} required />
              </div>
              <div>
                <label className="sige-label">Contraseña *</label>
                <input className="sige-input" type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required />
              </div>
              <div>
                <label className="sige-label">Nombre</label>
                <input className="sige-input" value={newFirst} onChange={(e) => setNewFirst(e.target.value)} />
              </div>
              <div>
                <label className="sige-label">Apellido</label>
                <input className="sige-input" value={newLast} onChange={(e) => setNewLast(e.target.value)} />
              </div>
              <div className="sm:col-span-2">
                <label className="sige-label">Rol</label>
                <select className="sige-input font-semibold" value={newRole} onChange={(e) => setNewRole(e.target.value)}>
                  <option value="">— Sin rol —</option>
                  {roles.map((r) => (
                    <option key={String(r.id)} value={String(r.id)}>
                      {String(r.code)} · {String(r.name)}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div className="flex gap-2">
              <button type="submit" disabled={busy} className="sige-btn-primary">
                {busy ? "Creando…" : "Crear usuario"}
              </button>
              <button type="button" className="sige-btn-ghost" onClick={() => setShowCreate(false)}>
                Cancelar
              </button>
            </div>
          </form>
        )}
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <DataTable
            columns={[
              { key: "email", label: "Usuario" },
              { key: "role", label: "Rol" },
              { key: "perms", label: "# Permisos" },
              { key: "active", label: "Activo" },
              { key: "owner", label: "Owner" },
            ]}
            rows={rows}
            empty="Sin membresías"
            onRowClick={onSelect}
          />
        )}

        {selected && (
          <div className="sige-card p-5 space-y-3">
            <h3 className="font-bold">Editar · {String(selected.email)}</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="sige-label">Rol</label>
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
              </div>
              <div className="flex items-end">
                <label className="flex items-center gap-2 text-sm font-semibold">
                  <input
                    type="checkbox"
                    checked={active}
                    onChange={(e) => setActive(e.target.checked)}
                  />
                  Membresía activa
                </label>
              </div>
            </div>
            <div className="flex gap-2">
              <button type="button" disabled={busy} onClick={onSave} className="sige-btn-primary">
                Guardar
              </button>
              <button type="button" className="sige-btn-ghost" onClick={() => setSelected(null)}>
                Cancelar
              </button>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
