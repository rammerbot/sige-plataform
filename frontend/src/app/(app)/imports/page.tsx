"use client";

import { useEffect, useRef, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { confirmImportJob, fetchImportJobs, uploadImportJob } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";
import { swal } from "@/lib/swal";

export default function ImportsPage() {
  const { companyId } = useAuth();
  const [jobs, setJobs] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [resource, setResource] = useState("products");
  const inputRef = useRef<HTMLInputElement>(null);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    fetchImportJobs()
      .then((list) =>
        setJobs(
          (list as Record<string, unknown>[]).map((j) => ({
            id: j.id,
            file: j.original_filename,
            resource: j.resource,
            status: j.status,
            total: j.total_rows,
            valid: j.valid_rows,
            invalid: j.invalid_rows,
            dup: j.duplicate_rows,
            created: j.created_at,
            raw: j,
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

  const onUpload = async (file: File) => {
    setBusy(true);
    try {
      const job = await uploadImportJob(file, resource);
      await swal.success(
        "Archivo validado",
        `Válidos: ${job.valid_rows} · Inválidos: ${job.invalid_rows} · Duplicados: ${job.duplicate_rows}`
      );
      load();
    } catch (e) {
      await swal.error("Error de importación", getErrorMessage(e));
    } finally {
      setBusy(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  const onConfirm = async (id: string) => {
    const ok = await swal.confirm(
      "Confirmar importación",
      "Se crearán los registros válidos en el catálogo.",
      "Confirmar"
    );
    if (!ok) return;
    setBusy(true);
    try {
      await confirmImportJob(id);
      await swal.toast("Importación confirmada", "success");
      load();
    } catch (e) {
      await swal.error("Error", getErrorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <TopBar title="Importaciones" />
      <div className="p-6 space-y-4 max-w-4xl">
        <div className="sige-card p-5 space-y-3">
          <h2 className="sige-title text-base">Subir archivo (CSV / XLSX)</h2>
          <p className="text-sm font-medium text-gray-500">
            Productos: sku, name, cost, sale_price. Clientes: code, name, tax_id, email, phone. Proveedores: code, legal_name, tax_id, email, phone. Inventario inicial: sku, warehouse, quantity, unit_cost.
            Flujo: subir → validar → confirmar.
          </p>
          <div className="flex flex-wrap gap-3 items-end">
            <div>
              <label className="sige-label">Recurso</label>
              <select
                className="sige-input font-semibold"
                value={resource}
                onChange={(e) => setResource(e.target.value)}
              >
                <option value="products">Productos</option>
                <option value="customers">Clientes</option>
                <option value="suppliers">Proveedores</option>
                <option value="inventory_initial">Inventario inicial</option>
              </select>
            </div>
            <div>
              <label className="sige-label">Archivo</label>
              <input
                ref={inputRef}
                type="file"
                accept=".csv,.xlsx,.xls"
                className="block text-sm font-medium"
                disabled={busy || !companyId}
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) void onUpload(f);
                }}
              />
            </div>
          </div>
        </div>

        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <DataTable
            columns={[
              { key: "file", label: "Archivo" },
              { key: "resource", label: "Recurso" },
              { key: "status", label: "Estado" },
              { key: "valid", label: "Válidos" },
              { key: "invalid", label: "Inválidos" },
              { key: "dup", label: "Dup." },
            ]}
            rows={jobs}
            empty="Sin trabajos de importación"
            onRowClick={async (row) => {
              if (String(row.status) === "validated") {
                await onConfirm(String(row.id));
              } else {
                const raw = row.raw as Record<string, unknown>;
                await swal.info(
                  `Job ${row.status}`,
                  `Errores: ${JSON.stringify((raw?.errors || []).slice?.(0, 3) || raw?.errors || [])}`
                );
              }
            }}
          />
        )}
        <p className="text-xs font-medium text-gray-400">
          Clic en un job <strong>validated</strong> para confirmar la carga.
        </p>
      </div>
    </>
  );
}
