"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { EntityCardList, StatusBadge, CardAction } from "@/components/EntityCardList";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { useRouter } from "next/navigation";
import { fetchUnits, createUnit, updateUnit, deleteUnit, restoreUnit } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function UnitsPage() {
  const { companyId, hasPermission } = useAuth();
  const router = useRouter();
  const canManage = hasPermission("catalog.manage");
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [symbol, setSymbol] = useState("");
  const [isBase, setIsBase] = useState(false);
  const [busy, setBusy] = useState(false);
  const [showInactive, setShowInactive] = useState(false);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    const params: Record<string, string> = {};
    if (showInactive) params.active_only = "0";
    fetchUnits(params)
      .then((list) => setRows((list as Record<string, unknown>[]) || []))
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, showInactive]);

  useEffect(() => {
    if (!canManage) router.replace("/dashboard?forbidden=1");
  }, [canManage, router]);

  if (!canManage) {
    return (
      <>
        <TopBar title="Acceso restringido" />
        <div className="sige-page">
          <div className="bg-white rounded-xl border shadow-md p-8 text-center">
            <p className="font-bold">Se requiere catalog.manage</p>
          </div>
        </div>
      </>
    );
  }

  const openCreate = () => {
    setEditingId(null);
    setCode("");
    setName("");
    setSymbol("");
    setIsBase(false);
    setShowForm(true);
  };

  const openEdit = (u: Record<string, unknown>) => {
    setEditingId(String(u.id));
    setCode(String(u.code || ""));
    setName(String(u.name || ""));
    setSymbol(String(u.symbol || ""));
    setIsBase(Boolean(u.is_base));
    setShowForm(true);
  };

  const onRestore = async (u: Record<string, unknown>) => {
    try {
      await restoreUnit(String(u.id));
      await swal.success("Unidad reactivada");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    }
  };

  const onSave = async () => {
    if (!code.trim() || !name.trim()) {
      await swal.error("Datos", "Código y nombre son obligatorios.");
      return;
    }
    setBusy(true);
    try {
      const payload = {
        code: code.trim().toUpperCase(),
        name: name.trim(),
        symbol: symbol.trim(),
        is_base: isBase,
      };
      if (editingId) {
        await updateUnit(editingId, payload);
        await swal.success("Unidad actualizada");
      } else {
        await createUnit(payload);
        await swal.success("Unidad creada");
      }
      setShowForm(false);
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (u: Record<string, unknown>) => {
    const ok = await swal.confirm(
      "Desactivar unidad",
      `¿Desactivar la unidad ${u.code}? Si está en uso por productos no se borrará de la base, solo se ocultará.`,
      "Desactivar"
    );
    if (!ok) return;
    try {
      await deleteUnit(String(u.id));
      await swal.success("Unidad desactivada");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    }
  };

  return (
    <>
      <TopBar title="Unidades de medida" />
      <div className="sige-page">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Unidades de medida</h2>
            <p className="sige-muted mt-0.5">UND, KG, LT, etc. usadas en productos y compras.</p>
          </div>
        </div>
        {!companyId && <Alert variant="warning">Selecciona una empresa.</Alert>}
        <div className="sige-toolbar">
          <button type="button" className="sige-btn-ghost" onClick={load}>
            Actualizar
          </button>
          <button type="button" className="sige-btn-primary" onClick={openCreate} disabled={!companyId}>
            Nueva unidad
          </button>
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-600">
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
            empty="Sin unidades"
            items={rows.map((u) => ({
              id: String(u.id),
              title: String(u.name || u.code),
              badge: (
                <StatusBadge tone={u.is_active === false ? "danger" : "success"}>
                  {u.is_base ? "Base" : u.is_active === false ? "Inactiva" : "Activa"}
                </StatusBadge>
              ),
              fields: [
                { label: "Código", value: String(u.code || "—") },
                { label: "Símbolo", value: String(u.symbol || "—") },
              ],
              actions: (
                <>
                  {u.is_active !== false && (
                    <CardAction onClick={() => openEdit(u)}>Editar</CardAction>
                  )}
                  {u.is_active === false ? (
                    <CardAction tone="success" onClick={() => onRestore(u)}>
                      Reactivar
                    </CardAction>
                  ) : (
                    <CardAction tone="danger" onClick={() => onDelete(u)}>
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
          <div className="bg-white rounded-xl border shadow-xl w-full max-w-md p-5 space-y-3">
            <h3 className="text-lg font-bold">{editingId ? "Editar unidad" : "Nueva unidad"}</h3>
            <label className="block">
              <span className="sige-label">Código *</span>
              <input className="sige-input font-semibold" value={code} onChange={(e) => setCode(e.target.value)} placeholder="UND" />
            </label>
            <label className="block">
              <span className="sige-label">Nombre *</span>
              <input className="sige-input font-semibold" value={name} onChange={(e) => setName(e.target.value)} placeholder="Unidad" />
            </label>
            <label className="block">
              <span className="sige-label">Símbolo</span>
              <input className="sige-input" value={symbol} onChange={(e) => setSymbol(e.target.value)} placeholder="u" />
            </label>
            <label className="flex items-center gap-2 text-sm font-semibold">
              <input type="checkbox" checked={isBase} onChange={(e) => setIsBase(e.target.checked)} />
              Unidad base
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
