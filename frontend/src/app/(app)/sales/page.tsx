"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { Alert } from "@/components/ui/Alert";
import { useAuth } from "@/context/AuthContext";
import { fetchSales } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";

const STATUS_LABEL: Record<string, string> = {
  draft: "Borrador",
  confirmed: "Confirmada",
  voided: "Anulada",
  returned: "Devuelta",
  partial_return: "Dev. parcial",
};

export default function SalesListPage() {
  const { companyId } = useAuth();
  const router = useRouter();
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState("");

  const load = () => {
    if (!companyId) return;
    setLoading(true);
    setError(null);
    const params: Record<string, string> = {};
    if (status) params.status = status;
    fetchSales(params)
      .then((list) => {
        const arr = (list as Record<string, unknown>[]) || [];
        setRows(
          arr.map((s) => ({
            id: s.id,
            number: s.number,
            status: STATUS_LABEL[String(s.status)] || String(s.status),
            status_raw: s.status,
            total: s.total,
            currency: s.currency || "USD",
            customer: s.customer_name || s.customer || "—",
            date: s.confirmed_at
              ? String(s.confirmed_at).slice(0, 10)
              : String(s.sale_date || s.created_at || "—").slice(0, 10),
          }))
        );
      })
      .catch((e) => setError(getErrorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [companyId, status]);

  return (
    <>
      <TopBar title="Historial de ventas" />
      <div className="sige-page">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Ventas</h2>
            <p className="sige-muted mt-0.5">Consulta, filtra y abre el detalle de cada operación.</p>
          </div>
        </div>

        {!companyId && (
          <Alert variant="warning">Selecciona una empresa para ver ventas.</Alert>
        )}

        <div className="sige-toolbar">
          <div className="flex flex-wrap items-center gap-2">
            <span className="sige-section-title">Filtros</span>
            <select
              className="sige-input !w-auto !py-2 font-semibold"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
            >
              <option value="">Todos los estados</option>
              <option value="draft">Borrador</option>
              <option value="confirmed">Confirmada</option>
              <option value="voided">Anulada</option>
              <option value="returned">Devuelta</option>
            </select>
          </div>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={load} className="sige-btn-ghost">
              Actualizar
            </button>
            <Link href="/sales/new" className="sige-btn-primary">
              Nueva venta
            </Link>
            <Link href="/pos" className="sige-btn-dark">
              POS
            </Link>
          </div>
        </div>

        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState label="Cargando ventas…" />
        ) : (
          <DataTable
            columns={[
              { key: "number", label: "Número" },
              { key: "customer", label: "Cliente" },
              { key: "date", label: "Fecha" },
              {
                key: "status",
                label: "Estado",
                render: (row) => {
                  const raw = String(row.status_raw || "");
                  const cls =
                    raw === "confirmed"
                      ? "sige-badge-success"
                      : raw === "voided"
                        ? "sige-badge-danger"
                        : raw === "draft"
                          ? "sige-badge-neutral"
                          : "sige-badge-warning";
                  return <span className={cls}>{String(row.status)}</span>;
                },
              },
              { key: "total", label: "Total" },
              { key: "currency", label: "Moneda" },
            ]}
            rows={rows}
            empty={companyId ? "Sin ventas registradas" : "Selecciona una empresa"}
            onRowClick={(row) => router.push(`/sales/${row.id}`)}
          />
        )}
      </div>
    </>
  );
}
