"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchPurchaseOrders } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";

export default function PurchasingPage() {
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
        setRows(
          (list as Record<string, unknown>[]).map((o) => ({
            id: o.id,
            number: o.number,
            status: o.status,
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
      <div className="p-6 space-y-4">
        {!companyId && (
          <Alert variant="warning">Selecciona una empresa para ver compras.</Alert>
        )}
        <div className="flex flex-wrap gap-3 items-center justify-between">
          <select
            className="sige-input !w-auto font-semibold"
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
          <div className="flex gap-2">
            <button type="button" onClick={load} className="sige-btn-ghost">
              Actualizar
            </button>
            <Link href="/purchasing/new" className="sige-btn-primary">
              Nueva orden
            </Link>
            <Link href="/purchasing/payables" className="sige-btn-ghost">
              Cuentas por pagar
            </Link>
          </div>
        </div>
        {error && <ErrorState message={error} onRetry={load} />}
        {loading ? (
          <LoadingState />
        ) : (
          <DataTable
            columns={[
              { key: "number", label: "Número" },
              { key: "supplier", label: "Proveedor" },
              { key: "date", label: "Fecha" },
              { key: "status", label: "Estado" },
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
