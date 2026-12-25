"use client";

import { useEffect, useState } from "react";
import { TopBar } from "@/components/TopBar";
import { KpiCard } from "@/components/KpiCard";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchSalesSummary } from "@/lib/api";
import { downloadAuthenticated } from "@/lib/download";
import { getErrorMessage } from "@/lib/errors";

export default function ReportsPage() {
  const { companyId } = useAuth();
  const [summary, setSummary] = useState<Record<string, string | number>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [exportMsg, setExportMsg] = useState<string | null>(null);

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    fetchSalesSummary()
      .then((data) => setSummary(data || {}))
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId]);

  const onExport = async (path: string, filename: string) => {
    setExportMsg(null);
    try {
      await downloadAuthenticated(path, filename);
      setExportMsg(`Descarga iniciada: ${filename}`);
    } catch (e) {
      setError(getErrorMessage(e, "No se pudo exportar"));
    }
  };

  return (
    <>
      <TopBar title="Reportes · Ventas" />
      <div className="p-6 space-y-4">
        {!companyId && (
          <Alert variant="warning">Selecciona una empresa para ver reportes.</Alert>
        )}
        {exportMsg && (
          <Alert variant="success" onClose={() => setExportMsg(null)}>
            {exportMsg}
          </Alert>
        )}
        {error && <ErrorState message={error} onRetry={load} />}
        {loading && <LoadingState />}
        {!loading && companyId && (
          <>
            <p className="text-sm text-gray-500">
              Base: {String(summary.basis || "devengado")}
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <KpiCard label="Total ventas" value={String(summary.total_sales ?? "—")} />
              <KpiCard label="Cobrado" value={String(summary.total_collected ?? "—")} />
              <KpiCard label="Pendiente" value={String(summary.total_due ?? "—")} />
              <KpiCard label="Operaciones" value={String(summary.operations ?? "—")} />
              <KpiCard label="Ticket promedio" value={String(summary.avg_ticket ?? "—")} />
              <KpiCard label="Descuentos" value={String(summary.discounts ?? "—")} />
              <KpiCard label="Devoluciones" value={String(summary.returns_total ?? "—")} />
            </div>
            <div className="flex flex-wrap gap-3 text-sm">
              <button
                type="button"
                className="text-[#EF7522] hover:underline"
                onClick={() => onExport("/reports/export/sales.csv", "sales.csv")}
              >
                Exportar ventas CSV
              </button>
              <button
                type="button"
                className="text-[#EF7522] hover:underline"
                onClick={() =>
                  onExport("/reports/export/inventory.xlsx", "inventory.xlsx")
                }
              >
                Exportar inventario XLSX
              </button>
            </div>
          </>
        )}
      </div>
    </>
  );
}
