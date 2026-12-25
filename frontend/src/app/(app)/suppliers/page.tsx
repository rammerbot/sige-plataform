"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { createSupplier, fetchSuppliers } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function SuppliersPage() {
  const { companyId } = useAuth();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [legalName, setLegalName] = useState("");
  const [taxId, setTaxId] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    fetchSuppliers()
      .then((list) =>
        setRows(
          (list as Record<string, unknown>[]).map((s) => ({
            code: s.code,
            name: s.legal_name || s.trade_name,
            tax_id: s.tax_id || "—",
            phone: s.phone || "—",
            email: s.email || "—",
          }))
        )
      )
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const onCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!code.trim() || !legalName.trim()) {
      await swal.error("Datos incompletos", "Código y razón social son obligatorios.");
      return;
    }
    setBusy(true);
    try {
      await createSupplier({
        code: code.trim(),
        legal_name: legalName.trim(),
        tax_id: taxId.trim(),
        phone: phone.trim(),
        email: email.trim(),
        currency: "USD",
      });
      await swal.toast("Proveedor creado", "success");
      setCode("");
      setLegalName("");
      setTaxId("");
      setPhone("");
      setEmail("");
      load();
    } catch (err) {
      await swal.error("No se creó", getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Proveedores" />
      <div className="p-6 space-y-6 max-w-5xl">
        <form onSubmit={onCreate} className="sige-card p-5 space-y-3">
          <h2 className="sige-title text-base">Alta de proveedor</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="sige-label">Código *</label>
              <input className="sige-input font-semibold" value={code} onChange={(e) => setCode(e.target.value)} required />
            </div>
            <div>
              <label className="sige-label">Razón social *</label>
              <input className="sige-input font-semibold" value={legalName} onChange={(e) => setLegalName(e.target.value)} required />
            </div>
            <div>
              <label className="sige-label">RIF / Tax ID</label>
              <input className="sige-input" value={taxId} onChange={(e) => setTaxId(e.target.value)} />
            </div>
            <div>
              <label className="sige-label">Teléfono</label>
              <input className="sige-input" value={phone} onChange={(e) => setPhone(e.target.value)} />
            </div>
            <div className="sm:col-span-2">
              <label className="sige-label">Email</label>
              <input type="email" className="sige-input" value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
          </div>
          <button type="submit" disabled={busy || !companyId} className="sige-btn-primary">
            {busy ? "Guardando…" : "Crear proveedor"}
          </button>
        </form>

        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <DataTable
            columns={[
              { key: "code", label: "Código" },
              { key: "name", label: "Nombre" },
              { key: "tax_id", label: "RIF" },
              { key: "phone", label: "Teléfono" },
              { key: "email", label: "Email" },
            ]}
            rows={rows}
            empty="Sin proveedores"
          />
        )}
      </div>
    </>
  );
}
