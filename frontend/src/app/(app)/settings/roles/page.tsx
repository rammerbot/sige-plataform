"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  createRole,
  fetchPermissionCatalog,
  fetchRole,
  fetchRoles,
  updateRole,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function RolesPage() {
  const { companyId } = useAuth();
  const [roles, setRoles] = useState<Record<string, unknown>[]>([]);
  const [catalog, setCatalog] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedCodes, setSelectedCodes] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");

  const byModule = useMemo(() => {
    const map: Record<string, Record<string, unknown>[]> = {};
    for (const p of catalog) {
      const mod = String(p.module || "general");
      if (!map[mod]) map[mod] = [];
      map[mod].push(p);
    }
    return Object.entries(map).sort(([a], [b]) => a.localeCompare(b));
  }, [catalog]);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([fetchRoles(), fetchPermissionCatalog()])
      .then(([r, c]) => {
        setRoles(r as Record<string, unknown>[]);
        setCatalog(c as Record<string, unknown>[]);
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const openRole = async (id: string) => {
    setBusy(true);
    try {
      const role = await fetchRole(id);
      setSelectedId(String(role.id));
      setSelectedCodes((role.permission_codes as string[]) || []);
      setCode(String(role.code || ""));
      setName(String(role.name || ""));
      setDescription(String(role.description || ""));
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const toggleCode = (c: string) => {
    setSelectedCodes((prev) =>
      prev.includes(c) ? prev.filter((x) => x !== c) : [...prev, c]
    );
  };

  const toggleModule = (modPerms: Record<string, unknown>[], on: boolean) => {
    const codes = modPerms.map((p) => String(p.code));
    setSelectedCodes((prev) => {
      if (on) return Array.from(new Set([...prev, ...codes]));
      return prev.filter((c) => !codes.includes(c));
    });
  };

  const onSave = async () => {
    if (!name.trim() || !code.trim()) {
      await swal.error("Código y nombre son obligatorios");
      return;
    }
    setBusy(true);
    try {
      if (selectedId) {
        await updateRole(selectedId, {
          name,
          description,
          permission_codes: selectedCodes,
        });
        await swal.toast("Rol actualizado", "success");
      } else {
        const role = await createRole({
          code: code.trim().toUpperCase(),
          name: name.trim(),
          description,
          permission_codes: selectedCodes,
        });
        await swal.success("Rol creado", String(role.code));
        setSelectedId(String(role.id));
      }
      load();
    } catch (e) {
      await swal.error("No se guardó", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onNew = () => {
    setSelectedId(null);
    setSelectedCodes([]);
    setCode("");
    setName("");
    setDescription("");
  };

  return (
    <>
      <TopBar title="Roles y permisos" />
      <div className="p-6 space-y-4 max-w-6xl">
        <div className="flex flex-wrap gap-2 justify-between items-center">
          <Link href="/settings/users" className="sige-btn-ghost text-sm">
            Membresías de usuarios →
          </Link>
          <button type="button" onClick={onNew} className="sige-btn-primary text-sm">
            Nuevo rol
          </button>
        </div>

        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-5 gap-4">
            <div className="lg:col-span-2 space-y-3">
              <DataTable
                columns={[
                  { key: "code", label: "Código" },
                  { key: "name", label: "Nombre" },
                  { key: "is_system", label: "Sistema" },
                ]}
                rows={roles.map((r) => ({
                  id: r.id,
                  code: r.code,
                  name: r.name,
                  is_system: r.is_system ? "Sí" : "No",
                }))}
                empty="Sin roles"
                onRowClick={(row) => openRole(String(row.id))}
              />
            </div>

            <div className="lg:col-span-3 sige-card p-5 space-y-4">
              <h2 className="sige-title text-base">
                {selectedId ? "Editar rol" : "Crear rol"}
              </h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="sige-label">Código *</label>
                  <input
                    className="sige-input font-bold uppercase"
                    value={code}
                    disabled={!!selectedId}
                    onChange={(e) => setCode(e.target.value)}
                  />
                </div>
                <div>
                  <label className="sige-label">Nombre *</label>
                  <input
                    className="sige-input font-semibold"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="sige-label">Descripción</label>
                  <input
                    className="sige-input"
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                  />
                </div>
              </div>

              <div>
                <div className="flex justify-between items-center mb-2">
                  <h3 className="font-bold text-sm">Permisos ({selectedCodes.length})</h3>
                  <button
                    type="button"
                    className="text-xs font-semibold text-[#EF7522]"
                    onClick={() =>
                      setSelectedCodes(catalog.map((p) => String(p.code)))
                    }
                  >
                    Seleccionar todos
                  </button>
                </div>
                <div className="max-h-[22rem] overflow-y-auto space-y-3 border border-gray-100 rounded-xl p-3">
                  {byModule.map(([mod, perms]) => {
                    const allOn = perms.every((p) =>
                      selectedCodes.includes(String(p.code))
                    );
                    return (
                      <div key={mod}>
                        <div className="flex items-center justify-between mb-1">
                          <div className="text-[11px] font-bold uppercase tracking-wide text-gray-500">
                            {mod}
                          </div>
                          <button
                            type="button"
                            className="text-[11px] font-semibold text-gray-500"
                            onClick={() => toggleModule(perms, !allOn)}
                          >
                            {allOn ? "Quitar módulo" : "Todo el módulo"}
                          </button>
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-1">
                          {perms.map((p) => {
                            const c = String(p.code);
                            const on = selectedCodes.includes(c);
                            return (
                              <label
                                key={c}
                                className={`flex items-start gap-2 text-xs p-2 rounded-lg cursor-pointer ${
                                  on ? "bg-orange-50 border border-orange-200" : "hover:bg-gray-50"
                                }`}
                              >
                                <input
                                  type="checkbox"
                                  className="mt-0.5"
                                  checked={on}
                                  onChange={() => toggleCode(c)}
                                />
                                <span>
                                  <span className="font-bold">{c}</span>
                                  <span className="block text-gray-500 font-medium">
                                    {String(p.name)}
                                  </span>
                                </span>
                              </label>
                            );
                          })}
                        </div>
                      </div>
                    );
                  })}
                  {!catalog.length && (
                    <div className="text-sm text-gray-400 py-6 text-center">
                      Sin catálogo de permisos (ejecuta seed_demo)
                    </div>
                  )}
                </div>
              </div>

              <button
                type="button"
                disabled={busy || !companyId}
                onClick={onSave}
                className="sige-btn-primary"
              >
                {busy ? "Guardando…" : "Guardar rol"}
              </button>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
