"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { LoadingState, ErrorState } from "@/components/ui/PageState";
import { Alert } from "@/components/ui/Alert";
import { useAuth } from "@/context/AuthContext";
import { fetchPurchaseOrders } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";

const STATUS_LABEL: Record<string, string> = {
  draft: "Borrador",
  approved: "Aprobada",
  sent: "Enviada",
  partially_received: "Parcial",
  received: "Recibida",
  cancelled: "Cancelada",
};

export default function PurchasingListPage() {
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
    fetchPurchaseOrders(params)
      .then((list) => {
        const arr = (list as Record<string, unknown>[]) || [];
        setRows(
          arr.map((o) => ({
            id: o.id,
            number: o.number,
            status: STATUS_LABEL[String(o.status)] || String(o.status),
            status_raw: o.status,
            total: o.total,
            currency: o.currency || "USD",
            supplier: o.supplier_name || "—",
            date: o.order_date || "—",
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
      <TopBar title="Compras · Órdenes" />
      <div className="sige-page">
        <div className="sige-page-header">
          <div>
            <h2 className="sige-page-title">Órdenes de compra</h2>
            <p className="sige-muted mt-0.5">
              Desde el borrador hasta la recepción y el vínculo con CxP.
            </p>
          </div>
        </div>

        {!companyId && (
          <Alert variant="warning">Selecciona una empresa para ver compras.</Alert>
        )}

        <div className="sige-toolbar">
          <Link href="/purchasing/invoices" className="sige-btn-ghost text-sm">Facturas de compra</Link>
          <Link href="/purchasing/invoices/new" className="sige-btn-primary text-sm">Registrar factura</Link>

          <div className="flex flex-wrap items-center gap-2">
            <span className="sige-section-title">Filtros</span>
            <select
              className="sige-input !w-auto !py-2 font-semibold"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
            >
              <option value="">Todos los estados</option>
              <option value="draft">Borrador</option>
              <option value="approved">Aprobada</option>
              <option value="sent">Enviada</option>
              <option value="partially_received">Parcial</option>
              <option value="received">Recibida</option>
              <option value="cancelled">Cancelada</option>
            </select>
          </div>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={load} className="sige-btn-ghost">
              Actualizar
            </button>
            <Link href="/purchasing/invoices/new" className="sige-btn-primary">
              Nueva orden
            </Link>
            <Link href="/purchasing/payables" className="sige-btn-ghost">
              Cuentas por pagar
            </Link>
          </div>
        </div>

        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState label="Cargando órdenes…" />
        ) : (
          <DataTable
            columns={[
              { key: "number", label: "Número" },
              { key: "supplier", label: "Proveedor" },
              { key: "date", label: "Fecha" },
              {
                key: "status",
                label: "Estado",
                render: (row) => {
                  const raw = String(row.status_raw || "");
                  const cls =
                    raw === "received"
                      ? "sige-badge-success"
                      : raw === "cancelled"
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
            empty={companyId ? "Sin órdenes de compra" : "Selecciona una empresa"}
            onRowClick={(row) => router.push(`/purchasing/${row.id}`)}
          />
        )}
      </div>
    </>
  );
}
