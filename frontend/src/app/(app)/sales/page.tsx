"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { TopBar } from "@/components/TopBar";
import { DataTable } from "@/components/DataTable";
import { Alert } from "@/components/ui/Alert";
import { ErrorState, LoadingState } from "@/components/ui/PageState";
import { useAuth } from "@/context/AuthContext";
import { fetchSales } from "@/lib/api";
import { getErrorMessage } from "@/lib/errors";

export default function SalesPage() {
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
        setRows(
          (list as Record<string, unknown>[]).map((s) => ({
            id: s.id,
            number: s.number,
            status: s.status,
            payment: s.payment_status,
            total: s.total,
            paid: s.amount_paid,
            due: s.amount_due,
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
      <TopBar title="Ventas" />
      <div className="p-6 space-y-4">
        {!companyId && (
          <Alert variant="warning">Selecciona una empresa para operar ventas.</Alert>
        )}
        {error && <ErrorState message={error} onRetry={load} />}

        <div className="flex flex-col sm:flex-row gap-3 sm:items-center sm:justify-between">
          <select
            className="border border-gray-200 rounded-lg px-3 py-2 text-sm"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            <option value="">Todos los estados</option>
            <option value="draft">Borrador</option>
            <option value="confirmed">Confirmada</option>
            <option value="voided">Anulada</option>
          </select>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={load}
              className="px-3 py-2 text-sm rounded-lg border border-gray-200 hover:bg-gray-50"
            >
              Actualizar
            </button>
            <Link
              href="/sales/new"
              className={`px-4 py-2 text-sm rounded-lg text-white ${
                companyId
                  ? "bg-[#EF7522] hover:bg-[#d9651a]"
                  : "bg-gray-300 pointer-events-none"
              }`}
            >
              Nueva venta
            </Link>
          </div>
        </div>

        {loading ? (
          <LoadingState />
        ) : (
          <DataTable
            columns={[
              { key: "number", label: "Número" },
              { key: "status", label: "Estado" },
              { key: "payment", label: "Pago" },
              { key: "total", label: "Total" },
              { key: "paid", label: "Cobrado" },
              { key: "due", label: "Pendiente" },
            ]}
            rows={rows}
            empty={companyId ? "Sin ventas. Crea la primera." : "Selecciona una empresa"}
            onRowClick={(row) => row.id && router.push(`/sales/${row.id}`)}
          />
        )}
      </div>
    </>
  );
}
