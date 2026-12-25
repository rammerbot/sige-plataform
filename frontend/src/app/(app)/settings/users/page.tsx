"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchMemberships, fetchRoles, updateMembership } from "@/lib/api";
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

  return (
    <>
      <TopBar title="Usuarios y membresías" />
      <div className="p-6 space-y-4 max-w-4xl">
        <div className="flex justify-between items-center">
          <p className="text-sm font-medium text-gray-500">
            Asigna roles por empresa. Los permisos efectivos salen del rol.
          </p>
          <Link href="/settings/roles" className="sige-btn-ghost text-sm">
            ← Roles y permisos
          </Link>
        </div>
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
