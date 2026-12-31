"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { EntityCardList, StatusBadge, CardAction } from "@/components/EntityCardList";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import {
  fetchCashRegisters,
  createCashRegister,
  updateCashRegister,
  deleteCashRegister,
  fetchBranches,
} from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function CashRegistersPage() {
  const { companyId, branchId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [branches, setBranches] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [branch, setBranch] = useState("");
  const [currency, setCurrency] = useState("VES");
  const [busy, setBusy] = useState(false);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    Promise.all([fetchCashRegisters(), fetchBranches(companyId)])
      .then(([regs, br]) => {
        setRows((regs as Record<string, unknown>[]) || []);
        const bl = (br as Record<string, unknown>[]) || [];
        setBranches(bl);
        if (!branch && (branchId || bl[0])) setBranch(String(branchId || bl[0].id));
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
    setCode("");
    setName("");
    setCurrency("VES");
    setBranch(String(branchId || branches[0]?.id || ""));
    setShowForm(true);
  };

  const openEdit = (r: Record<string, unknown>) => {
    setEditingId(String(r.id));
    setCode(String(r.code || ""));
    setName(String(r.name || ""));
    setBranch(String(r.branch || ""));
    setCurrency(String(r.currency || "VES"));
    setShowForm(true);
  };

  const onSave = async () => {
    if (!code.trim() || !name.trim() || !branch) {
      await swal.error("Datos", "Código, nombre y sucursal son obligatorios.");
      return;
    }
    setBusy(true);
    try {
      const payload = {
        code: code.trim().toUpperCase(),
        name: name.trim(),
        branch,
        currency: currency.toUpperCase(),
      };
      if (editingId) {
        await updateCashRegister(editingId, payload);
        await swal.success("Caja actualizada");
      } else {
        await createCashRegister(payload);
        await swal.success("Caja creada");
      }
      setShowForm(false);
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const onDelete = async (r: Record<string, unknown>) => {
    const ok = await swal.confirm("Eliminar", `¿Eliminar caja ${r.code}?`, "Eliminar");
    if (!ok) return;
    try {
      await deleteCashRegister(String(r.id));
      await swal.success("Caja eliminada");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    }
  };

  const branchName = (id: unknown) => {
    const b = branches.find((x) => String(x.id) === String(id));
    return b ? String(b.name || b.code || id) : String(id || "—");
  };

  return (
    <>
      <TopBar title="Cajas" />
      <div className="sige-page">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Cajas registradoras</h2>
            <p className="sige-muted mt-0.5">Alta de cajas por sucursal para abrir sesiones de caja.</p>
          </div>
        </div>
        {!companyId && <Alert variant="warning">Selecciona una empresa.</Alert>}
        <div className="sige-toolbar">
          <button type="button" className="sige-btn-ghost" onClick={load}>
            Actualizar
          </button>
          <button type="button" className="sige-btn-primary" onClick={openCreate} disabled={!companyId}>
            Nueva caja
          </button>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <EntityCardList
            empty="Sin cajas configuradas"
            items={rows.map((r) => ({
              id: String(r.id),
              title: String(r.name || r.code),
              badge: (
                <StatusBadge tone={r.is_active === false ? "danger" : "success"}>
                  {r.is_active === false ? "Inactiva" : "Activa"}
                </StatusBadge>
              ),
              fields: [
                { label: "Código", value: String(r.code || "—") },
                { label: "Sucursal", value: branchName(r.branch) },
                { label: "Moneda", value: String(r.currency || "—") },
              ],
              actions: (
                <>
                  <CardAction onClick={() => openEdit(r)}>Editar</CardAction>
                  <CardAction tone="danger" onClick={() => onDelete(r)}>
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
          <div className="bg-white rounded-xl border shadow-xl w-full max-w-md p-5 space-y-3">
            <h3 className="text-lg font-bold">{editingId ? "Editar caja" : "Nueva caja"}</h3>
            <label className="block">
              <span className="sige-label">Código *</span>
              <input className="sige-input font-semibold" value={code} onChange={(e) => setCode(e.target.value)} placeholder="CAJA-01" />
            </label>
            <label className="block">
              <span className="sige-label">Nombre *</span>
              <input className="sige-input font-semibold" value={name} onChange={(e) => setName(e.target.value)} />
            </label>
            <label className="block">
              <span className="sige-label">Sucursal *</span>
              <select className="sige-input font-semibold" value={branch} onChange={(e) => setBranch(e.target.value)}>
                <option value="">—</option>
                {branches.map((b) => (
                  <option key={String(b.id)} value={String(b.id)}>
                    {String(b.name || b.code || b.id)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="sige-label">Moneda</span>
              <select className="sige-input font-semibold" value={currency} onChange={(e) => setCurrency(e.target.value)}>
                <option value="VES">VES (Bs)</option>
                <option value="USD">USD</option>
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
